"""Unit tests for the vLLM Prometheus throughput monitor and calibrated adaptive policy."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

import pytest
from benchmarks.vllm_monitor import (
    AdaptiveConcurrencyLimiter,
    AdaptiveConcurrencyMonitor,
    MetricsParseError,
    VllmMetricsSample,
    VllmMonitorWorker,
    parse_prometheus_metrics,
    parse_vllm_sample,
)

_SAMPLE_PROMETHEUS = """\
# HELP vllm:num_requests_running Number of requests in model execution batches.
# TYPE vllm:num_requests_running gauge
vllm:num_requests_running{engine="0",model_name="qwen3.8-27b"} 2.0
# HELP vllm:num_requests_waiting Number of requests waiting to be processed.
# TYPE vllm:num_requests_waiting gauge
vllm:num_requests_waiting{engine="0",model_name="qwen3.8-27b"} 1.0
# HELP vllm:kv_cache_usage_perc KV-cache usage. 1 means 100 percent usage.
# TYPE vllm:kv_cache_usage_perc gauge
vllm:kv_cache_usage_perc{engine="0",model_name="qwen3.8-27b"} 0.375
# HELP vllm:generation_tokens_total Number of generation tokens processed.
# TYPE vllm:generation_tokens_total counter
vllm:generation_tokens_total{engine="0",model_name="qwen3.8-27b"} 420.0
vllm:prompt_tokens_total{engine="0",model_name="qwen3.8-27b"} 1200.0
vllm:nan_metric{engine="0"} NaN
"""

_SAMPLE_PROMETHEUS_FULL = """\
vllm:num_requests_running{engine="0",model_name="qwen3.8-27b"} 3.0
vllm:num_requests_waiting{engine="0",model_name="qwen3.8-27b"} 2.0
vllm:num_requests_waiting_by_reason{engine="0",model_name="qwen3.8-27b",reason="capacity"} 2.0
vllm:kv_cache_usage_perc{engine="0",model_name="qwen3.8-27b"} 0.725
vllm:generation_tokens_total{engine="0",model_name="qwen3.8-27b"} 8500.0
vllm:prompt_tokens_total{engine="0",model_name="qwen3.8-27b"} 45000.0
vllm:prefix_cache_queries_total{engine="0",model_name="qwen3.8-27b"} 40000.0
vllm:prefix_cache_hits_total{engine="0",model_name="qwen3.8-27b"} 35200.0
vllm:num_preemptions_total{engine="0",model_name="qwen3.8-27b"} 4.0
"""


def test_parse_prometheus_metrics_handles_labels_and_comments() -> None:
    metrics = parse_prometheus_metrics(_SAMPLE_PROMETHEUS)
    assert metrics["vllm:num_requests_running"] == 2.0
    assert metrics["vllm:num_requests_waiting"] == 1.0
    assert metrics["vllm:kv_cache_usage_perc"] == 0.375
    assert metrics["vllm:generation_tokens_total"] == 420.0
    assert metrics["vllm:prompt_tokens_total"] == 1200.0
    assert "vllm:nan_metric" not in metrics

    # Braces and escaped quotes inside label values do not break parsing.
    tricky = 'vllm:generation_tokens_total{tag="a}b\\"c",engine="0"} 12.5 1700000000\n'
    assert parse_prometheus_metrics(tricky)["vllm:generation_tokens_total"] == 12.5

    # Multiple label sets for the same metric sum cleanly.
    multi = 'vllm:num_requests_running{engine="0"} 2.0\nvllm:num_requests_running{engine="1"} 1.0\n'
    assert parse_prometheus_metrics(multi)["vllm:num_requests_running"] == 3.0


def test_parse_vllm_sample_requires_core_metrics() -> None:
    sample = parse_vllm_sample(_SAMPLE_PROMETHEUS, timestamp_s=10.5)
    assert sample == VllmMetricsSample(
        timestamp_s=10.5,
        generation_tokens_total=420.0,
        num_requests_running=2.0,
        num_requests_waiting=1.0,
        kv_cache_usage_perc=0.375,
        num_preemptions_total=0.0,
        prompt_tokens_total=1200.0,
        prefix_cache_queries_total=0.0,
        prefix_cache_hits_total=0.0,
        num_requests_waiting_capacity=0.0,
    )

    full = parse_vllm_sample(_SAMPLE_PROMETHEUS_FULL, timestamp_s=20.0)
    assert full.num_requests_running == 3.0
    assert full.num_requests_waiting == 2.0
    assert full.num_requests_waiting_capacity == 2.0
    assert full.num_requests_waiting_by_reason_capacity == 2.0
    assert full.kv_cache_usage_perc == 0.725
    assert full.generation_tokens_total == 8500.0
    assert full.prompt_tokens_total == 45000.0
    assert full.prefix_cache_queries_total == 40000.0
    assert full.prefix_cache_hits_total == 35200.0
    assert full.num_preemptions_total == 4.0

    with pytest.raises(MetricsParseError, match="vllm:num_requests_running"):
        parse_vllm_sample("vllm:generation_tokens_total 10.0\n", timestamp_s=1.0)

    with pytest.raises(MetricsParseError, match="vllm:generation_tokens_total"):
        parse_vllm_sample("vllm:num_requests_running 1.0\n", timestamp_s=1.0)


def test_concurrency_step_down_c4_to_c2_to_c1_with_exact_boundary() -> None:
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        patience=1,
        limiter=limiter,
    )
    assert monitor.current_concurrency == 4
    assert limiter.limit == 4

    # Idle sample: tok_per_s stays None, no backoff.
    s0 = monitor.record_sample(VllmMetricsSample(0.0, 0.0, 0.0, 0.0, 0.0))
    assert s0.tok_per_s is None
    assert s0.concurrency_limit == 4

    # First active sample starts the burst baseline (prevents idle-time dilution).
    s1 = monitor.record_sample(VllmMetricsSample(10.0, 0.0, 4.0, 0.0, 0.25))
    assert s1.tok_per_s is None
    assert s1.concurrency_limit == 4

    # Exact boundary: 100.0 tok/s is NOT < 100.0 -> remains at C=4.
    s2 = monitor.record_sample(VllmMetricsSample(12.0, 200.0, 4.0, 0.0, 0.30))
    assert s2.tok_per_s == pytest.approx(100.0)
    assert s2.concurrency_limit == 4
    assert limiter.limit == 4
    assert monitor.backoff_events == []

    # Just below threshold: 99.9 tok/s < 100.0 -> steps down C=4 -> C=2.
    s3 = monitor.record_sample(VllmMetricsSample(22.0, 1199.0, 4.0, 1.0, 0.55))
    assert s3.tok_per_s == pytest.approx(99.9)
    assert s3.concurrency_limit == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].from_concurrency == 4
    assert monitor.backoff_events[0].to_concurrency == 2

    # Second drop below 100.0 -> steps down C=2 -> C=1.
    s4 = monitor.record_sample(VllmMetricsSample(24.0, 1359.0, 2.0, 0.0, 0.40))
    assert s4.tok_per_s == pytest.approx(80.0)
    assert s4.concurrency_limit == 1
    assert limiter.limit == 1
    assert len(monitor.backoff_events) == 2
    assert monitor.backoff_events[1].from_concurrency == 2
    assert monitor.backoff_events[1].to_concurrency == 1

    # Already at floor C=1: further low throughput keeps C=1 with no extra event.
    s5 = monitor.record_sample(VllmMetricsSample(26.0, 1459.0, 1.0, 0.0, 0.30))
    assert s5.tok_per_s == pytest.approx(50.0)
    assert s5.concurrency_limit == 1
    assert len(monitor.backoff_events) == 2

    summary = monitor.summary_dict()
    assert summary["initial_concurrency"] == 4
    assert summary["final_concurrency"] == 1
    assert summary["sample_count"] == 6
    assert summary["active_sample_count"] == 4
    assert summary["peak_kv_cache_usage_perc"] == pytest.approx(0.55)


def test_patience_requires_consecutive_low_samples_and_resets_when_idle() -> None:
    monitor = AdaptiveConcurrencyMonitor(ladder=(4, 2, 1), min_tok_per_s=100.0, patience=2)
    monitor.record_sample(VllmMetricsSample(0.0, 0.0, 2.0, 0.0, 0.1))
    # One low sample does not trip patience=2.
    s1 = monitor.record_sample(VllmMetricsSample(1.0, 50.0, 2.0, 0.0, 0.2))
    assert s1.tok_per_s == pytest.approx(50.0)
    assert s1.concurrency_limit == 4

    # Recovery resets streak.
    s2 = monitor.record_sample(VllmMetricsSample(2.0, 170.0, 2.0, 0.0, 0.2))
    assert s2.tok_per_s == pytest.approx(120.0)
    assert s2.concurrency_limit == 4

    # Idle resets active baseline & streak.
    monitor.record_sample(VllmMetricsSample(3.0, 170.0, 0.0, 0.0, 0.0))
    monitor.record_sample(VllmMetricsSample(10.0, 170.0, 4.0, 0.0, 0.2))
    # Two consecutive low active samples trigger 4 -> 2.
    monitor.record_sample(VllmMetricsSample(11.0, 250.0, 4.0, 0.0, 0.2))
    assert monitor.current_concurrency == 4
    monitor.record_sample(VllmMetricsSample(12.0, 320.0, 4.0, 0.0, 0.3))
    assert monitor.current_concurrency == 2


def test_monitor_worker_logs_and_survives_scrape_error(caplog: pytest.LogCaptureFixture) -> None:
    samples = iter(
        [
            VllmMetricsSample(0.0, 0.0, 4.0, 0.0, 0.1),
            VllmMetricsSample(2.0, 160.0, 4.0, 0.0, 0.3),
        ]
    )

    def _fake_fetch() -> VllmMetricsSample:
        try:
            return next(samples)
        except StopIteration as exc:
            raise MetricsParseError("transient missing gauge") from exc

    monitor = AdaptiveConcurrencyMonitor(patience=1)
    worker = VllmMonitorWorker(monitor, interval_s=0.1, fetcher=_fake_fetch)

    with caplog.at_level(logging.WARNING, logger="patchwork.vllm_monitor"):
        assert worker.poll_once() is not None
        res = worker.poll_once()
        assert res is not None
        assert res.tok_per_s == pytest.approx(80.0)
        assert monitor.current_concurrency == 2
        assert worker.poll_once() is None

    assert len(worker.scrape_errors) == 1
    assert "stepping concurrency 4 -> 2" in caplog.text


def test_runtime_wheel_deps_untouched() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    deps_block = text.split("[project.optional-dependencies]", 1)[0]
    for forbidden in ("litellm", "openai", "mini-swe-agent", "minisweagent", "vllm"):
        assert forbidden not in deps_block


def test_adaptive_limiter_acquire_timeout_and_slot_release() -> None:
    limiter = AdaptiveConcurrencyLimiter(initial_limit=1)
    assert limiter.acquire(timeout_s=0.1) is True
    assert limiter.in_flight == 1
    # Exhausted: second acquire times out cleanly instead of hanging.
    assert limiter.acquire(timeout_s=0.02) is False
    limiter.release()
    assert limiter.in_flight == 0

    with limiter.slot():
        assert limiter.in_flight == 1
    assert limiter.in_flight == 0

    with pytest.raises(RuntimeError, match="zero in-flight"):
        limiter.release()
    with pytest.raises(ValueError, match="strictly decreasing"):
        AdaptiveConcurrencyMonitor(ladder=(2, 4, 1))


# --- Calibrated Multi-Factor Verification Tests ---


def test_preemption_triggers_immediate_backoff_regardless_of_patience() -> None:
    """Preemption indicates KV thrashing and must trigger immediate backoff without waiting."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        patience=5,  # Deliberately large patience to prove immediate trigger
        limiter=limiter,
    )
    # Baseline
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=0.0,
            generation_tokens_total=0.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.40,
            num_preemptions_total=0.0,
        )
    )
    assert monitor.current_concurrency == 4

    # Sample at t=2s: high throughput (250 tok/s), but delta_preemptions = 1.0!
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=500.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.85,
            num_preemptions_total=1.0,
        )
    )
    assert s1.delta_preemptions == 1.0
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "preemption"
    assert monitor.backoff_events[0].preemptions == 1.0
    assert monitor.backoff_events[0].from_concurrency == 4
    assert monitor.backoff_events[0].to_concurrency == 2

    # Sample at t=4s: another preemption triggers step down to floor C=1
    s2 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=4.0,
            generation_tokens_total=1000.0,
            num_requests_running=2.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.88,
            num_preemptions_total=2.0,
        )
    )
    assert s2.delta_preemptions == 1.0
    assert monitor.current_concurrency == 1
    assert limiter.limit == 1
    assert len(monitor.backoff_events) == 2
    assert monitor.backoff_events[1].reason == "preemption"


def test_high_kv_cache_triggers_backoff_after_patience() -> None:
    """Sustained KV cache usage above kv_high_threshold triggers backoff even with high tok/s."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_high_threshold=0.80,
        patience=2,
        limiter=limiter,
    )
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=0.0,
            generation_tokens_total=0.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.50,
        )
    )

    # Sample 1: kv_cache = 0.85 (>0.80), but patience=2 -> remains at 4
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=300.0,  # 150 tok/s > 100.0
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.85,
        )
    )
    assert s1.tok_per_s == pytest.approx(150.0)
    assert monitor.current_concurrency == 4
    assert monitor.backoff_events == []

    # Sample 2: sustained high KV cache -> steps down C=4 -> C=2
    s2 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=4.0,
            generation_tokens_total=600.0,  # 150 tok/s
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.86,
        )
    )
    assert s2.concurrency_limit == 2
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "high_kv_cache"


def test_prefill_burst_does_not_trigger_false_backoff() -> None:
    """Prefill bursts with low generation throughput must NOT trigger false backoff."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        patience=1,  # Strict patience=1: would fail immediately under naive policy!
        limiter=limiter,
    )
    # Baseline
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=0.0,
            generation_tokens_total=100.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.20,
            prompt_tokens_total=1000.0,
            prefix_cache_queries_total=1000.0,
            prefix_cache_hits_total=900.0,
        )
    )

    # Prefill phase: 1600 prompt tokens in 2s (800 prompt tok/s > 100 tok/s).
    # Generation tokens only incremented by 20 (10 gen tok/s << 100 tok/s).
    # Prefix hit rate = 1440/1600 = 90%.
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=120.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.28,
            prompt_tokens_total=2600.0,
            prefix_cache_queries_total=2600.0,
            prefix_cache_hits_total=2340.0,
        )
    )
    assert s1.is_prefilling is True
    assert s1.is_generating is False
    assert s1.prompt_tok_per_s == pytest.approx(800.0)
    assert s1.tok_per_s == pytest.approx(10.0)
    assert s1.prefix_hit_rate == pytest.approx(0.90)

    # Crucial assertion: Concurrency must remain 4 and zero backoff events!
    assert monitor.current_concurrency == 4
    assert limiter.limit == 4
    assert monitor.backoff_events == []

    # Second prefill sample: still in prefill, no false backoff
    s2 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=4.0,
            generation_tokens_total=140.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.33,
            prompt_tokens_total=4200.0,
            prefix_cache_queries_total=4200.0,
            prefix_cache_hits_total=3780.0,
        )
    )
    assert s2.is_prefilling is True
    assert monitor.current_concurrency == 4
    assert monitor.backoff_events == []


def test_healthy_cache_and_high_prefix_hit_rate_triggers_ramp_up() -> None:
    """Healthy cache + zero wait + high prefix hit rate triggers dynamic ramp-up (AIMD)."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_low_threshold=0.60,
        min_prefix_hit_rate=0.70,
        ramp_up_patience=3,
        patience=1,
        limiter=limiter,
    )
    # Step down to 1 first via genuine generation stall
    monitor.record_sample(VllmMetricsSample(0.0, 0.0, 4.0, 0.0, 0.20))
    monitor.record_sample(VllmMetricsSample(2.0, 50.0, 4.0, 0.0, 0.20))  # 4 -> 2
    monitor.record_sample(VllmMetricsSample(4.0, 70.0, 2.0, 0.0, 0.20))  # 2 -> 1
    assert monitor.current_concurrency == 1
    assert limiter.limit == 1
    assert len(monitor.backoff_events) == 2

    # Now the engine becomes healthy:
    # kv=0.25 < 0.60, waiting=0, preemptions=0, prefix_hit_rate=85% >= 70%.
    t = 6.0
    queries = 1000.0
    hits = 850.0
    gen = 300.0

    # Sample 1: Healthy streak = 1
    t += 2.0
    gen += 300.0
    queries += 1000.0
    hits += 850.0
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=t,
            generation_tokens_total=gen,
            num_requests_running=1.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.25,
            prefix_cache_queries_total=queries,
            prefix_cache_hits_total=hits,
        )
    )
    assert monitor.current_concurrency == 1

    # Sample 2: Healthy streak = 2
    t += 2.0
    gen += 300.0
    queries += 1000.0
    hits += 850.0
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=t,
            generation_tokens_total=gen,
            num_requests_running=1.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.25,
            prefix_cache_queries_total=queries,
            prefix_cache_hits_total=hits,
        )
    )
    assert monitor.current_concurrency == 1

    # Sample 3: Healthy streak = 3 == ramp_up_patience -> ramps up C=1 -> C=2!
    t += 2.0
    gen += 300.0
    queries += 1000.0
    hits += 850.0
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=t,
            generation_tokens_total=gen,
            num_requests_running=1.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.25,
            prefix_cache_queries_total=queries,
            prefix_cache_hits_total=hits,
        )
    )
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.ramp_up_events) == 1
    assert monitor.ramp_up_events[0].from_concurrency == 1
    assert monitor.ramp_up_events[0].to_concurrency == 2
    assert monitor.ramp_up_events[0].prefix_hit_rate == pytest.approx(0.85)

    # 3 more healthy samples -> ramps up C=2 -> C=4!
    for _ in range(3):
        t += 2.0
        gen += 300.0
        queries += 1000.0
        hits += 850.0
        monitor.record_sample(
            VllmMetricsSample(
                timestamp_s=t,
                generation_tokens_total=gen,
                num_requests_running=2.0,
                num_requests_waiting=0.0,
                kv_cache_usage_perc=0.30,
                prefix_cache_queries_total=queries,
                prefix_cache_hits_total=hits,
            )
        )
    assert monitor.current_concurrency == 4
    assert limiter.limit == 4
    assert len(monitor.ramp_up_events) == 2
    assert monitor.ramp_up_events[1].from_concurrency == 2
    assert monitor.ramp_up_events[1].to_concurrency == 4

    # Already at max_concurrency 4: does not exceed 4
    t += 2.0
    gen += 300.0
    queries += 1000.0
    hits += 850.0
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=t,
            generation_tokens_total=gen,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.30,
            prefix_cache_queries_total=queries,
            prefix_cache_hits_total=hits,
        )
    )
    assert monitor.current_concurrency == 4
    assert len(monitor.ramp_up_events) == 2


def test_concurrency_bounds_strictly_respected() -> None:
    """Monitor strictly respects min_concurrency and max_concurrency bounds."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_concurrency=2,
        max_concurrency=4,
        patience=1,
        limiter=limiter,
    )
    assert monitor.min_concurrency == 2
    assert monitor.max_concurrency == 4
    assert monitor.ladder == (4, 2)
    assert monitor.current_concurrency == 4

    # Backoff once: 4 -> 2
    monitor.record_sample(VllmMetricsSample(0.0, 0.0, 4.0, 0.0, 0.1))
    monitor.record_sample(VllmMetricsSample(2.0, 50.0, 4.0, 0.0, 0.1))
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2

    # Second backoff attempt cannot drop below min_concurrency 2
    monitor.record_sample(VllmMetricsSample(4.0, 70.0, 2.0, 0.0, 0.1))
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2

    # Bounds validation errors
    with pytest.raises(ValueError, match="cannot be less than min_concurrency"):
        AdaptiveConcurrencyMonitor(min_concurrency=4, max_concurrency=2)


def test_capacity_queueing_triggers_backoff() -> None:
    """Capacity queueing (waiting > 0 or waiting_capacity > 0) triggers backoff."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        patience=1,
        limiter=limiter,
    )
    monitor.record_sample(VllmMetricsSample(0.0, 0.0, 4.0, 0.0, 0.30))

    # Good throughput (200 tok/s), but capacity wait > 0
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=400.0,
            num_requests_running=4.0,
            num_requests_waiting=1.0,
            num_requests_waiting_capacity=1.0,
            kv_cache_usage_perc=0.45,
        )
    )
    assert s1.concurrency_limit == 2
    assert monitor.current_concurrency == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "capacity_queueing"


def test_transient_low_kv_waiting_with_apc_does_not_false_backoff() -> None:
    """1-step chunked-prefill waiting at low KV usage under live APC does not false-backoff.

    When APC is active (prefix_cache_queries_total > 0) and KV usage is below
    kv_low_threshold, capacity-queue waiting is treated as transient and must not
    trigger capacity_queueing backoff. Once KV usage reaches the threshold, the
    same waiting profile triggers backoff cleanly.
    """
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_low_threshold=0.60,
        patience=1,
        limiter=limiter,
    )
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=0.0,
            generation_tokens_total=0.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.19,
            prefix_cache_queries_total=1000.0,
            prefix_cache_hits_total=900.0,
        )
    )

    # Low KV (0.19 < 0.60) with live APC: transient waiting must not back off.
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=300.0,
            num_requests_running=4.0,
            num_requests_waiting=1.0,
            num_requests_waiting_capacity=1.0,
            kv_cache_usage_perc=0.19,
            prefix_cache_queries_total=2000.0,
            prefix_cache_hits_total=1700.0,
        )
    )
    assert s1.concurrency_limit == 4
    assert monitor.current_concurrency == 4
    assert limiter.limit == 4
    assert len(monitor.backoff_events) == 0

    # Same waiting profile at KV 0.65 (>= 0.60) triggers capacity_queueing cleanly.
    s2 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=4.0,
            generation_tokens_total=600.0,
            num_requests_running=4.0,
            num_requests_waiting=1.0,
            num_requests_waiting_capacity=1.0,
            kv_cache_usage_perc=0.65,
            prefix_cache_queries_total=3000.0,
            prefix_cache_hits_total=2500.0,
        )
    )
    assert s2.concurrency_limit == 2
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "capacity_queueing"


def test_non_streaming_mid_flight_stall_suppressed_with_live_apc_low_kv() -> None:
    """Mid-flight 0.0 tok/s non-streaming samples must not false-trigger generation_stall.

    mini-swe-agent sends non-streaming /v1/chat/completions requests, so
    vllm:generation_tokens_total only increments when a request completes; a
    2-second mid-turn scrape reads 0.0 tok/s even when the engine is healthy.
    With live APC (prefix_cache_queries_total > 0) and low KV usage, the
    generation_stall trigger must be suppressed. The same 0.0 tok/s sample at
    high KV (or with APC absent) still triggers generation_stall backoff.
    """
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_low_threshold=0.60,
        patience=1,
        limiter=limiter,
    )
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=0.0,
            generation_tokens_total=0.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.19,
            prefix_cache_queries_total=1000.0,
            prefix_cache_hits_total=900.0,
        )
    )

    # Low KV (0.19 < 0.60) + live APC: mid-flight 0.0 tok/s must not back off.
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=0.0,  # non-streaming request still in flight
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.19,
            prefix_cache_queries_total=2000.0,
            prefix_cache_hits_total=1900.0,  # 95% hit rate, no thrashing
        )
    )
    assert s1.tok_per_s == pytest.approx(0.0)
    assert s1.is_generating is True
    assert monitor.current_concurrency == 4
    assert limiter.limit == 4
    assert len(monitor.backoff_events) == 0

    # Same 0.0 tok/s sample at KV 0.65 (>= 0.60) triggers generation_stall.
    s2 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=4.0,
            generation_tokens_total=0.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.65,
            prefix_cache_queries_total=3000.0,
            prefix_cache_hits_total=2850.0,  # 95% hit rate, no thrashing
        )
    )
    assert s2.tok_per_s == pytest.approx(0.0)
    assert s2.concurrency_limit == 2
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "generation_stall"


def test_generation_still_stalls_without_apc_at_low_kv() -> None:
    """Without APC (prefix_cache_queries_total == 0.0), 0.0 tok/s is a real stall."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_low_threshold=0.60,
        patience=1,
        limiter=limiter,
    )
    monitor.record_sample(VllmMetricsSample(0.0, 0.0, 4.0, 0.0, 0.19))
    s1 = monitor.record_sample(VllmMetricsSample(2.0, 0.0, 4.0, 0.0, 0.19))
    assert s1.tok_per_s == pytest.approx(0.0)
    assert s1.concurrency_limit == 2
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "generation_stall"


def test_adaptive_limiter_notifies_waiting_threads_on_limit_increase() -> None:
    """AdaptiveConcurrencyLimiter.set_limit unblocks waiting threads when limit increases."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=1)
    assert limiter.acquire(timeout_s=0.1) is True
    assert limiter.in_flight == 1

    unblocked = threading.Event()

    def _waiter() -> None:
        if limiter.acquire(timeout_s=2.0):
            unblocked.set()
            limiter.release()

    t = threading.Thread(target=_waiter, daemon=True)
    t.start()

    # Waiter thread should be blocked waiting for capacity
    time.sleep(0.05)
    assert not unblocked.is_set()

    # Increasing limit from 1 to 2 should immediately notify and wake the waiter
    limiter.set_limit(2)
    assert unblocked.wait(timeout=1.0) is True
    t.join(timeout=1.0)

    limiter.release()
    assert limiter.in_flight == 0


def test_prefix_cache_thrashing_triggers_backoff_under_kv_pressure() -> None:
    """Prefix hit collapse under KV pressure triggers prefix_cache_thrashing backoff."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_low_threshold=0.60,
        kv_high_threshold=0.80,
        min_prefix_hit_rate=0.70,
        min_prefix_queries=512.0,
        patience=1,
        limiter=limiter,
    )
    monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=0.0,
            generation_tokens_total=0.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.40,
            prefix_cache_queries_total=1000.0,
            prefix_cache_hits_total=900.0,
        )
    )

    # 1024 prefix queries in 2s with only 400 hits (39% < 70%) at KV=0.65 (>= 0.60).
    # Generation throughput stays high (150 tok/s) to isolate prefix_cache_thrashing.
    s1 = monitor.record_sample(
        VllmMetricsSample(
            timestamp_s=2.0,
            generation_tokens_total=300.0,
            num_requests_running=4.0,
            num_requests_waiting=0.0,
            kv_cache_usage_perc=0.65,
            prefix_cache_queries_total=2024.0,
            prefix_cache_hits_total=1300.0,
        )
    )
    assert s1.prefix_hit_rate == pytest.approx(400.0 / 1024.0)
    assert s1.concurrency_limit == 2
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2
    assert len(monitor.backoff_events) == 1
    assert monitor.backoff_events[0].reason == "prefix_cache_thrashing"

    with pytest.raises(ValueError, match="min_prefix_queries must be >= 0"):
        AdaptiveConcurrencyMonitor(min_prefix_queries=-1.0)


def test_single_stream_sub_100_tok_per_s_ramps_back_up_when_healthy() -> None:
    """Single active stream at 85 tok/s (<100) ramps C=1 -> C=2 -> C=4 when healthy."""
    limiter = AdaptiveConcurrencyLimiter(initial_limit=4)
    monitor = AdaptiveConcurrencyMonitor(
        ladder=(4, 2, 1),
        min_tok_per_s=100.0,
        kv_low_threshold=0.60,
        min_prefix_hit_rate=0.70,
        ramp_up_patience=3,
        patience=1,
        limiter=limiter,
    )
    # Drive C=4 -> C=2 -> C=1 via multi-stream stalls
    monitor.record_sample(VllmMetricsSample(0.0, 0.0, 4.0, 0.0, 0.20))
    monitor.record_sample(VllmMetricsSample(2.0, 50.0, 4.0, 0.0, 0.20))
    monitor.record_sample(VllmMetricsSample(4.0, 70.0, 2.0, 0.0, 0.20))
    assert monitor.current_concurrency == 1

    # Single active stream generating at 85 tok/s (< 100), healthy KV=0.20, hit=88%.
    t = 4.0
    gen = 70.0
    queries = 1000.0
    hits = 880.0
    for _ in range(3):
        t += 2.0
        gen += 170.0  # 85 tok/s
        queries += 1000.0
        hits += 880.0
        monitor.record_sample(
            VllmMetricsSample(
                timestamp_s=t,
                generation_tokens_total=gen,
                num_requests_running=1.0,
                num_requests_waiting=0.0,
                kv_cache_usage_perc=0.20,
                prefix_cache_queries_total=queries,
                prefix_cache_hits_total=hits,
            )
        )
    assert monitor.current_concurrency == 2
    assert limiter.limit == 2

    # Three more single-stream 85 tok/s samples continue ramp-up C=2 -> C=4.
    for _ in range(3):
        t += 2.0
        gen += 170.0
        queries += 1000.0
        hits += 880.0
        monitor.record_sample(
            VllmMetricsSample(
                timestamp_s=t,
                generation_tokens_total=gen,
                num_requests_running=1.0,
                num_requests_waiting=0.0,
                kv_cache_usage_perc=0.20,
                prefix_cache_queries_total=queries,
                prefix_cache_hits_total=hits,
            )
        )
    assert monitor.current_concurrency == 4
    assert limiter.limit == 4
    assert len(monitor.ramp_up_events) == 2
