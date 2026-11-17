"""vLLM Prometheus ``/metrics`` scraper and adaptive concurrency monitor.

Implements the publication-grade adaptive concurrency policy for Patchwork FYP 2026-2027:

* Scrapes core throughput counters, request concurrency gauges, KV-cache usage,
  preemptions, and automatic prefix cache hit metrics from vLLM's ``/metrics``.
* Discriminates prefill vs. generation phases: suppresses false backoff during
  high-throughput prompt prefill bursts with high prefix cache hit rates (~88-90%).
* Implements multi-factor AIMD dynamic concurrency control:
  - Immediate hard backoff on engine preemption (``delta_preemptions > 0``).
  - Sustained backoff on high KV cache pressure (``kv_cache_usage_perc > kv_high_threshold``).
  - Sustained backoff on capacity queueing (``num_requests_waiting > 0``).
  - Sustained backoff on generation stalls (``gen_tok_per_s < min_tok_per_s``).
  - Bounded dynamic ramp-up (AIMD) when the engine is healthy, within
    ``[min_concurrency, max_concurrency]``.
"""

from __future__ import annotations

import logging
import math
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

DEFAULT_METRICS_URL = "http://127.0.0.1:18020/metrics"
DEFAULT_CONCURRENCY_LADDER: tuple[int, ...] = (4, 2, 1)
DEFAULT_MIN_TOK_PER_S = 100.0
DEFAULT_KV_HIGH_THRESHOLD = 0.80
DEFAULT_KV_LOW_THRESHOLD = 0.60
DEFAULT_MIN_PREFIX_HIT_RATE = 0.70
DEFAULT_MIN_PREFIX_QUERIES = 512.0
DEFAULT_RAMP_UP_PATIENCE = 3
DEFAULT_PREFILL_MIN_PROMPT_TOK_PER_S = 100.0

_LOGGER = logging.getLogger("patchwork.vllm_monitor")

_METRIC_GENERATION_TOKENS = "vllm:generation_tokens_total"
_METRIC_RUNNING = "vllm:num_requests_running"
_METRIC_WAITING = "vllm:num_requests_waiting"
_METRIC_KV_CACHE = "vllm:kv_cache_usage_perc"
_METRIC_NUM_PREEMPTIONS = "vllm:num_preemptions_total"
_METRIC_PROMPT_TOKENS = "vllm:prompt_tokens_total"
_METRIC_PREFIX_QUERIES = "vllm:prefix_cache_queries_total"
_METRIC_PREFIX_HITS = "vllm:prefix_cache_hits_total"
_METRIC_WAITING_CAPACITY = 'vllm:num_requests_waiting_by_reason{reason="capacity"}'


class MetricsParseError(ValueError):
    """Raised when vLLM Prometheus metrics output is missing required fields."""


@dataclass(frozen=True, slots=True)
class VllmMetricsSample:
    """Point-in-time snapshot parsed from vLLM's ``/metrics`` endpoint."""

    timestamp_s: float
    generation_tokens_total: float
    num_requests_running: float
    num_requests_waiting: float
    kv_cache_usage_perc: float
    num_preemptions_total: float = 0.0
    prompt_tokens_total: float = 0.0
    prefix_cache_queries_total: float = 0.0
    prefix_cache_hits_total: float = 0.0
    num_requests_waiting_capacity: float = 0.0

    @property
    def num_requests_waiting_by_reason_capacity(self) -> float:
        return self.num_requests_waiting_capacity

    def to_dict(self) -> dict[str, float]:
        return {
            "timestamp_s": self.timestamp_s,
            "generation_tokens_total": self.generation_tokens_total,
            "num_requests_running": self.num_requests_running,
            "num_requests_waiting": self.num_requests_waiting,
            "kv_cache_usage_perc": self.kv_cache_usage_perc,
            "num_preemptions_total": self.num_preemptions_total,
            "prompt_tokens_total": self.prompt_tokens_total,
            "prefix_cache_queries_total": self.prefix_cache_queries_total,
            "prefix_cache_hits_total": self.prefix_cache_hits_total,
            "num_requests_waiting_capacity": self.num_requests_waiting_capacity,
        }


@dataclass(frozen=True, slots=True)
class ThroughputSample:
    """Recorded monitor observation with computed active generation throughput."""

    timestamp_s: float
    generation_tokens_total: float
    num_requests_running: float
    num_requests_waiting: float
    kv_cache_usage_perc: float
    dt_s: float | None
    delta_tokens: float | None
    tok_per_s: float | None
    concurrency_limit: int
    num_preemptions_total: float = 0.0
    prompt_tokens_total: float = 0.0
    prefix_cache_queries_total: float = 0.0
    prefix_cache_hits_total: float = 0.0
    num_requests_waiting_capacity: float = 0.0
    delta_prompt_tokens: float | None = None
    prompt_tok_per_s: float | None = None
    delta_preemptions: float | None = None
    delta_prefix_queries: float | None = None
    delta_prefix_hits: float | None = None
    prefix_hit_rate: float | None = None
    is_prefilling: bool = False
    is_generating: bool = False

    @property
    def gen_tok_per_s(self) -> float | None:
        return self.tok_per_s

    @property
    def delta_gen_tokens(self) -> float | None:
        return self.delta_tokens

    @property
    def num_requests_waiting_by_reason_capacity(self) -> float:
        return self.num_requests_waiting_capacity

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 6),
            "generation_tokens_total": self.generation_tokens_total,
            "num_requests_running": self.num_requests_running,
            "num_requests_waiting": self.num_requests_waiting,
            "kv_cache_usage_perc": round(self.kv_cache_usage_perc, 6),
            "dt_s": round(self.dt_s, 6) if self.dt_s is not None else None,
            "delta_tokens": self.delta_tokens,
            "tok_per_s": round(self.tok_per_s, 3) if self.tok_per_s is not None else None,
            "concurrency_limit": self.concurrency_limit,
            "num_preemptions_total": self.num_preemptions_total,
            "prompt_tokens_total": self.prompt_tokens_total,
            "prefix_cache_queries_total": self.prefix_cache_queries_total,
            "prefix_cache_hits_total": self.prefix_cache_hits_total,
            "num_requests_waiting_capacity": self.num_requests_waiting_capacity,
            "delta_prompt_tokens": self.delta_prompt_tokens,
            "prompt_tok_per_s": (
                round(self.prompt_tok_per_s, 3) if self.prompt_tok_per_s is not None else None
            ),
            "delta_preemptions": self.delta_preemptions,
            "delta_prefix_queries": self.delta_prefix_queries,
            "delta_prefix_hits": self.delta_prefix_hits,
            "prefix_hit_rate": (
                round(self.prefix_hit_rate, 4) if self.prefix_hit_rate is not None else None
            ),
            "is_prefilling": self.is_prefilling,
            "is_generating": self.is_generating,
        }


@dataclass(frozen=True, slots=True)
class BackoffEvent:
    """Logged step-down concurrency transition triggered by resource pressure or stall."""

    timestamp_s: float
    from_concurrency: int
    to_concurrency: int
    measured_tok_per_s: float
    threshold_tok_per_s: float
    num_requests_running: float
    num_requests_waiting: float
    kv_cache_usage_perc: float
    reason: str = "generation_stall"
    preemptions: float = 0.0
    prefix_hit_rate: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 6),
            "from_concurrency": self.from_concurrency,
            "to_concurrency": self.to_concurrency,
            "measured_tok_per_s": round(self.measured_tok_per_s, 3),
            "threshold_tok_per_s": self.threshold_tok_per_s,
            "num_requests_running": self.num_requests_running,
            "num_requests_waiting": self.num_requests_waiting,
            "kv_cache_usage_perc": round(self.kv_cache_usage_perc, 6),
            "reason": self.reason,
            "preemptions": self.preemptions,
            "prefix_hit_rate": (
                round(self.prefix_hit_rate, 4) if self.prefix_hit_rate is not None else None
            ),
        }


@dataclass(frozen=True, slots=True)
class RampUpEvent:
    """Logged step-up concurrency transition triggered by healthy engine state."""

    timestamp_s: float
    from_concurrency: int
    to_concurrency: int
    kv_cache_usage_perc: float
    prefix_hit_rate: float
    num_requests_running: float
    num_requests_waiting: float
    reason: str = "healthy_engine"

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 6),
            "from_concurrency": self.from_concurrency,
            "to_concurrency": self.to_concurrency,
            "kv_cache_usage_perc": round(self.kv_cache_usage_perc, 6),
            "prefix_hit_rate": round(self.prefix_hit_rate, 4),
            "num_requests_running": self.num_requests_running,
            "num_requests_waiting": self.num_requests_waiting,
            "reason": self.reason,
        }


def _find_label_block_end(line: str, open_idx: int) -> int | None:
    """Return index of matching ``}`` for a label block, honoring quoted strings."""
    in_quotes = False
    escaped = False
    for idx in range(open_idx + 1, len(line)):
        ch = line[idx]
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quotes:
            escaped = True
            continue
        if ch == '"':
            in_quotes = not in_quotes
            continue
        if ch == "}" and not in_quotes:
            return idx
    return None


def _parse_labels(raw: str) -> dict[str, str]:
    """Parse Prometheus label string like 'k1="v1",k2="v2"' into a dict."""
    labels: dict[str, str] = {}
    i = 0
    n = len(raw)
    while i < n:
        while i < n and raw[i] in (" ", "\t", ","):
            i += 1
        if i >= n:
            break
        eq_idx = raw.find("=", i)
        if eq_idx == -1:
            break
        key = raw[i:eq_idx].strip()
        i = eq_idx + 1
        while i < n and raw[i] in (" ", "\t"):
            i += 1
        if i < n and raw[i] == '"':
            i += 1
            val_chars: list[str] = []
            escaped = False
            while i < n:
                ch = raw[i]
                if escaped:
                    val_chars.append(ch)
                    escaped = False
                    i += 1
                elif ch == "\\":
                    escaped = True
                    i += 1
                elif ch == '"':
                    i += 1
                    break
                else:
                    val_chars.append(ch)
                    i += 1
            labels[key] = "".join(val_chars)
        else:
            val_end = i
            while val_end < n and raw[val_end] not in (",", " ", "\t"):
                val_end += 1
            labels[key] = raw[i:val_end].strip()
            i = val_end
    return labels


def _parse_metric_line(line: str) -> tuple[str, dict[str, str], float] | None:
    """Parse one non-comment Prometheus exposition line into ``(name, labels, value)``."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None

    brace_idx = stripped.find("{")
    labels: dict[str, str] = {}
    if brace_idx != -1:
        name = stripped[:brace_idx].strip()
        close_idx = _find_label_block_end(stripped, brace_idx)
        if close_idx is None:
            return None
        labels_str = stripped[brace_idx + 1 : close_idx].strip()
        if labels_str:
            labels = _parse_labels(labels_str)
        rest = stripped[close_idx + 1 :].strip()
    else:
        parts = stripped.split(None, 1)
        if len(parts) < 2:
            return None
        name, rest = parts[0].strip(), parts[1].strip()

    if not name or not rest:
        return None
    value_token = rest.split(None, 1)[0]
    try:
        value = float(value_token)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return name, labels, value


def parse_prometheus_metrics(text: str) -> dict[str, float]:
    """Parse Prometheus text exposition into aggregated ``{metric_name: sum_value}``."""
    totals: dict[str, float] = {}
    for line in text.splitlines():
        parsed = _parse_metric_line(line)
        if parsed is None:
            continue
        name, labels, value = parsed
        totals[name] = totals.get(name, 0.0) + value
        for k, v in labels.items():
            labeled_key = f'{name}{{{k}="{v}"}}'
            totals[labeled_key] = totals.get(labeled_key, 0.0) + value
    return totals


def parse_vllm_sample(text: str, *, timestamp_s: float) -> VllmMetricsSample:
    """Extract required vLLM gauges/counters from raw Prometheus ``/metrics`` text."""
    metrics = parse_prometheus_metrics(text)
    missing = [name for name in (_METRIC_GENERATION_TOKENS, _METRIC_RUNNING) if name not in metrics]
    if missing:
        raise MetricsParseError(
            f"missing required vLLM metrics in Prometheus payload: {', '.join(missing)}"
        )
    return VllmMetricsSample(
        timestamp_s=timestamp_s,
        generation_tokens_total=metrics[_METRIC_GENERATION_TOKENS],
        num_requests_running=metrics[_METRIC_RUNNING],
        num_requests_waiting=metrics.get(_METRIC_WAITING, 0.0),
        kv_cache_usage_perc=metrics.get(_METRIC_KV_CACHE, 0.0),
        num_preemptions_total=metrics.get(_METRIC_NUM_PREEMPTIONS, 0.0),
        prompt_tokens_total=metrics.get(_METRIC_PROMPT_TOKENS, 0.0),
        prefix_cache_queries_total=metrics.get(_METRIC_PREFIX_QUERIES, 0.0),
        prefix_cache_hits_total=metrics.get(_METRIC_PREFIX_HITS, 0.0),
        num_requests_waiting_capacity=metrics.get(_METRIC_WAITING_CAPACITY, 0.0),
    )


def fetch_vllm_metrics(
    metrics_url: str = DEFAULT_METRICS_URL,
    *,
    timeout_s: float = 5.0,
    clock: Callable[[], float] = time.monotonic,
) -> VllmMetricsSample:
    """Scrape ``metrics_url`` and parse a :class:`VllmMetricsSample`."""
    req = urllib.request.Request(metrics_url, headers={"Accept": "text/plain"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        payload = resp.read().decode("utf-8", errors="replace")
    return parse_vllm_sample(payload, timestamp_s=clock())


class AdaptiveConcurrencyLimiter:
    """Thread-safe concurrency gate whose active limit can step up or down dynamically."""

    def __init__(self, initial_limit: int = 4) -> None:
        if initial_limit < 1:
            raise ValueError(f"initial_limit must be >= 1, got {initial_limit}")
        self._cond = threading.Condition()
        self._limit = initial_limit
        self._in_flight = 0

    @property
    def limit(self) -> int:
        with self._cond:
            return self._limit

    @property
    def in_flight(self) -> int:
        with self._cond:
            return self._in_flight

    def set_limit(self, new_limit: int) -> None:
        if new_limit < 1:
            raise ValueError(f"new_limit must be >= 1, got {new_limit}")
        with self._cond:
            self._limit = new_limit
            self._cond.notify_all()

    def acquire(self, timeout_s: float | None = None) -> bool:
        deadline = None if timeout_s is None else time.monotonic() + timeout_s
        with self._cond:
            while self._in_flight >= self._limit:
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0.0:
                        return False
                    self._cond.wait(timeout=remaining)
                else:
                    self._cond.wait()
            self._in_flight += 1
            return True

    def release(self) -> None:
        with self._cond:
            if self._in_flight <= 0:
                raise RuntimeError("release called with zero in-flight slots")
            self._in_flight -= 1
            self._cond.notify_all()

    @contextmanager
    def slot(self) -> Any:
        self.acquire()
        try:
            yield
        finally:
            self.release()


class AdaptiveConcurrencyMonitor:
    """Tracks vLLM throughput samples and enforces AIMD dynamic concurrency control."""

    def __init__(
        self,
        *,
        ladder: Sequence[int] = DEFAULT_CONCURRENCY_LADDER,
        min_concurrency: int | None = None,
        max_concurrency: int | None = None,
        min_tok_per_s: float = DEFAULT_MIN_TOK_PER_S,
        patience: int = 1,
        kv_high_threshold: float = DEFAULT_KV_HIGH_THRESHOLD,
        kv_low_threshold: float = DEFAULT_KV_LOW_THRESHOLD,
        min_prefix_hit_rate: float = DEFAULT_MIN_PREFIX_HIT_RATE,
        min_prefix_queries: float = DEFAULT_MIN_PREFIX_QUERIES,
        ramp_up_patience: int = DEFAULT_RAMP_UP_PATIENCE,
        prefill_min_prompt_tok_per_s: float = DEFAULT_PREFILL_MIN_PROMPT_TOK_PER_S,
        limiter: AdaptiveConcurrencyLimiter | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        ladder_tuple = tuple(ladder)
        if not ladder_tuple:
            raise ValueError("concurrency ladder must be non-empty")
        for idx, val in enumerate(ladder_tuple):
            if val < 1:
                raise ValueError(f"concurrency levels must be >= 1, got {val}")
            if idx > 0 and val >= ladder_tuple[idx - 1]:
                raise ValueError(f"concurrency ladder must be strictly decreasing: {ladder_tuple}")

        resolved_min = min_concurrency if min_concurrency is not None else ladder_tuple[-1]
        resolved_max = max_concurrency if max_concurrency is not None else ladder_tuple[0]
        if resolved_min < 1:
            raise ValueError(f"min_concurrency must be >= 1, got {resolved_min}")
        if resolved_max < resolved_min:
            raise ValueError(
                f"max_concurrency ({resolved_max}) cannot be less than "
                f"min_concurrency ({resolved_min})"
            )

        bounded_ladder = tuple(c for c in ladder_tuple if resolved_min <= c <= resolved_max)
        if not bounded_ladder:
            bounded_ladder = (
                (resolved_max, resolved_min) if resolved_max > resolved_min else (resolved_max,)
            )

        if min_tok_per_s <= 0.0:
            raise ValueError(f"min_tok_per_s must be positive, got {min_tok_per_s}")
        if patience < 1:
            raise ValueError(f"patience must be >= 1, got {patience}")
        if not (0.0 < kv_high_threshold <= 1.0):
            raise ValueError(f"kv_high_threshold must be in (0, 1], got {kv_high_threshold}")
        if not (0.0 < kv_low_threshold < kv_high_threshold):
            raise ValueError(
                f"kv_low_threshold must be in (0, kv_high_threshold), got {kv_low_threshold}"
            )
        if not (0.0 <= min_prefix_hit_rate <= 1.0):
            raise ValueError(f"min_prefix_hit_rate must be in [0, 1], got {min_prefix_hit_rate}")
        if min_prefix_queries < 0.0:
            raise ValueError(f"min_prefix_queries must be >= 0, got {min_prefix_queries}")
        if ramp_up_patience < 1:
            raise ValueError(f"ramp_up_patience must be >= 1, got {ramp_up_patience}")
        if prefill_min_prompt_tok_per_s <= 0.0:
            raise ValueError(
                f"prefill_min_prompt_tok_per_s must be positive, got {prefill_min_prompt_tok_per_s}"
            )

        self._ladder = bounded_ladder
        self._ladder_idx = 0
        self._min_concurrency = resolved_min
        self._max_concurrency = resolved_max
        self.min_tok_per_s = min_tok_per_s
        self.patience = patience
        self.kv_high_threshold = kv_high_threshold
        self.kv_low_threshold = kv_low_threshold
        self.min_prefix_hit_rate = min_prefix_hit_rate
        self.min_prefix_queries = min_prefix_queries
        self.ramp_up_patience = ramp_up_patience
        self.prefill_min_prompt_tok_per_s = prefill_min_prompt_tok_per_s
        self._limiter = limiter
        if self._limiter is not None:
            self._limiter.set_limit(self._ladder[0])
        self._logger = logger or _LOGGER

        self._lock = threading.Lock()
        self._prev_active: VllmMetricsSample | None = None
        self._backoff_streak = 0
        self._healthy_streak = 0
        self._samples: list[ThroughputSample] = []
        self._backoff_events: list[BackoffEvent] = []
        self._ramp_up_events: list[RampUpEvent] = []

    @property
    def current_concurrency(self) -> int:
        with self._lock:
            return self._ladder[self._ladder_idx]

    @property
    def min_concurrency(self) -> int:
        return self._min_concurrency

    @property
    def max_concurrency(self) -> int:
        return self._max_concurrency

    @property
    def ladder(self) -> tuple[int, ...]:
        return self._ladder

    @property
    def samples(self) -> list[ThroughputSample]:
        with self._lock:
            return list(self._samples)

    @property
    def backoff_events(self) -> list[BackoffEvent]:
        with self._lock:
            return list(self._backoff_events)

    @property
    def ramp_up_events(self) -> list[RampUpEvent]:
        with self._lock:
            return list(self._ramp_up_events)

    @property
    def _low_streak(self) -> int:
        return self._backoff_streak

    @_low_streak.setter
    def _low_streak(self, value: int) -> None:
        self._backoff_streak = value

    def record_sample(self, sample: VllmMetricsSample) -> ThroughputSample:
        """Ingest one metrics sample, update AIMD throughput state, and step limits."""
        with self._lock:
            dt_s: float | None = None
            delta_tokens: float | None = None
            tok_per_s: float | None = None
            delta_prompt_tokens: float | None = None
            prompt_tok_per_s: float | None = None
            delta_preemptions: float | None = None
            delta_prefix_queries: float | None = None
            delta_prefix_hits: float | None = None
            prefix_hit_rate: float | None = None
            is_prefilling = False
            is_generating = False

            if sample.num_requests_running <= 0.0:
                self._prev_active = None
                self._backoff_streak = 0

                if sample.prefix_cache_queries_total > 0.0:
                    prefix_hit_rate = (
                        sample.prefix_cache_hits_total / sample.prefix_cache_queries_total
                    )
                else:
                    prefix_hit_rate = 1.0

                is_healthy = (
                    sample.kv_cache_usage_perc < self.kv_low_threshold
                    and sample.num_requests_waiting == 0.0
                    and sample.num_requests_waiting_capacity == 0.0
                    and prefix_hit_rate >= self.min_prefix_hit_rate
                )
                if is_healthy:
                    self._healthy_streak += 1
                    if self._healthy_streak >= self.ramp_up_patience and self._ladder_idx > 0:
                        old_c = self._ladder[self._ladder_idx]
                        self._ladder_idx -= 1
                        new_c = self._ladder[self._ladder_idx]
                        self._healthy_streak = 0
                        event = RampUpEvent(
                            timestamp_s=sample.timestamp_s,
                            from_concurrency=old_c,
                            to_concurrency=new_c,
                            kv_cache_usage_perc=sample.kv_cache_usage_perc,
                            prefix_hit_rate=prefix_hit_rate,
                            num_requests_running=sample.num_requests_running,
                            num_requests_waiting=sample.num_requests_waiting,
                            reason="idle_recovery",
                        )
                        self._ramp_up_events.append(event)
                        if self._limiter is not None:
                            self._limiter.set_limit(new_c)
                        self._logger.info(
                            "vLLM idle and healthy; stepping concurrency UP %d -> %d "
                            "(kv=%.3f prefix_hit=%.2f)",
                            old_c,
                            new_c,
                            sample.kv_cache_usage_perc,
                            prefix_hit_rate,
                        )
                else:
                    self._healthy_streak = 0
            else:
                if self._prev_active is not None:
                    dt = sample.timestamp_s - self._prev_active.timestamp_s
                    if dt > 0.0:
                        dt_s = dt

                        d_gen = max(
                            0.0,
                            sample.generation_tokens_total
                            - self._prev_active.generation_tokens_total,
                        )
                        delta_tokens = d_gen
                        tok_per_s = d_gen / dt

                        d_prompt = max(
                            0.0,
                            sample.prompt_tokens_total - self._prev_active.prompt_tokens_total,
                        )
                        delta_prompt_tokens = d_prompt
                        prompt_tok_per_s = d_prompt / dt

                        d_preempt = max(
                            0.0,
                            sample.num_preemptions_total - self._prev_active.num_preemptions_total,
                        )
                        delta_preemptions = d_preempt

                        d_queries = max(
                            0.0,
                            sample.prefix_cache_queries_total
                            - self._prev_active.prefix_cache_queries_total,
                        )
                        d_hits = max(
                            0.0,
                            sample.prefix_cache_hits_total
                            - self._prev_active.prefix_cache_hits_total,
                        )
                        delta_prefix_queries = d_queries
                        delta_prefix_hits = d_hits

                        if d_queries > 0.0:
                            prefix_hit_rate = min(1.0, max(0.0, d_hits / d_queries))
                        elif sample.prefix_cache_queries_total > 0.0:
                            prefix_hit_rate = min(
                                1.0,
                                max(
                                    0.0,
                                    sample.prefix_cache_hits_total
                                    / sample.prefix_cache_queries_total,
                                ),
                            )
                        else:
                            prefix_hit_rate = 1.0

                        is_prefilling = (
                            d_prompt > 0.0 and prompt_tok_per_s > self.prefill_min_prompt_tok_per_s
                        )
                        is_generating = sample.num_requests_running > 0.0 and not is_prefilling

                        # 1. Hard trigger: Preemption
                        if d_preempt > 0.0:
                            self._backoff_streak = 0
                            self._healthy_streak = 0
                            if self._ladder_idx + 1 < len(self._ladder):
                                old_c = self._ladder[self._ladder_idx]
                                self._ladder_idx += 1
                                new_c = self._ladder[self._ladder_idx]
                                backoff_event = BackoffEvent(
                                    timestamp_s=sample.timestamp_s,
                                    from_concurrency=old_c,
                                    to_concurrency=new_c,
                                    measured_tok_per_s=tok_per_s if tok_per_s is not None else 0.0,
                                    threshold_tok_per_s=self.min_tok_per_s,
                                    num_requests_running=sample.num_requests_running,
                                    num_requests_waiting=sample.num_requests_waiting,
                                    kv_cache_usage_perc=sample.kv_cache_usage_perc,
                                    reason="preemption",
                                    preemptions=d_preempt,
                                    prefix_hit_rate=prefix_hit_rate,
                                )
                                self._backoff_events.append(backoff_event)
                                if self._limiter is not None:
                                    self._limiter.set_limit(new_c)
                                self._logger.warning(
                                    "vLLM preemption detected (%.0f preemptions): "
                                    "stepping concurrency %d -> %d "
                                    "(running=%.0f waiting=%.0f kv=%.3f)",
                                    d_preempt,
                                    old_c,
                                    new_c,
                                    sample.num_requests_running,
                                    sample.num_requests_waiting,
                                    sample.kv_cache_usage_perc,
                                )
                        else:
                            # 2. Sustained triggers
                            backoff_reason: str | None = None
                            # Capacity-queue waiting at low KV usage during live APC runs
                            # is usually transient 1-step chunked-prefill queueing, not
                            # saturation: only treat it as capacity_queueing once KV usage
                            # reaches the low threshold (or when APC is not active).
                            kv_pressure_or_no_apc = (
                                sample.kv_cache_usage_perc >= self.kv_low_threshold
                                or sample.prefix_cache_queries_total == 0.0
                            )
                            if sample.kv_cache_usage_perc > self.kv_high_threshold:
                                backoff_reason = "high_kv_cache"
                            elif (
                                sample.num_requests_waiting_capacity > 0.0 and kv_pressure_or_no_apc
                            ):
                                backoff_reason = "capacity_queueing"
                            elif (
                                d_queries >= self.min_prefix_queries
                                and prefix_hit_rate is not None
                                and prefix_hit_rate < self.min_prefix_hit_rate
                                and sample.kv_cache_usage_perc >= self.kv_low_threshold
                            ):
                                backoff_reason = "prefix_cache_thrashing"
                            # Generation stall: non-streaming /v1/chat/completions clients
                            # (mini-swe-agent) only increment vllm:generation_tokens_total
                            # when a request completes, so mid-flight 2s scrapes read
                            # 0.0 tok/s even when the engine is healthy. Suppress the
                            # trigger the same way as capacity queueing: live APC with
                            # low KV usage means the "stall" is a non-streaming artifact,
                            # not saturation.
                            elif (
                                is_generating
                                and tok_per_s < self.min_tok_per_s
                                and kv_pressure_or_no_apc
                                and (sample.num_requests_running >= 2.0 or self._ladder_idx == 0)
                            ):
                                backoff_reason = "generation_stall"
                            elif sample.num_requests_waiting > 0.0 and kv_pressure_or_no_apc:
                                backoff_reason = "capacity_queueing"

                            if backoff_reason is not None:
                                self._backoff_streak += 1
                                self._healthy_streak = 0
                                if (
                                    self._backoff_streak >= self.patience
                                    and self._ladder_idx + 1 < len(self._ladder)
                                ):
                                    old_c = self._ladder[self._ladder_idx]
                                    self._ladder_idx += 1
                                    new_c = self._ladder[self._ladder_idx]
                                    self._backoff_streak = 0
                                    backoff_event = BackoffEvent(
                                        timestamp_s=sample.timestamp_s,
                                        from_concurrency=old_c,
                                        to_concurrency=new_c,
                                        measured_tok_per_s=(
                                            tok_per_s if tok_per_s is not None else 0.0
                                        ),
                                        threshold_tok_per_s=self.min_tok_per_s,
                                        num_requests_running=sample.num_requests_running,
                                        num_requests_waiting=sample.num_requests_waiting,
                                        kv_cache_usage_perc=sample.kv_cache_usage_perc,
                                        reason=backoff_reason,
                                        preemptions=0.0,
                                        prefix_hit_rate=prefix_hit_rate,
                                    )
                                    self._backoff_events.append(backoff_event)
                                    if self._limiter is not None:
                                        self._limiter.set_limit(new_c)
                                    self._logger.warning(
                                        "vLLM throughput %.2f tok/s < %.1f tok/s; "
                                        "stepping concurrency %d -> %d "
                                        "(running=%.0f waiting=%.0f kv=%.3f reason=%s)",
                                        tok_per_s,
                                        self.min_tok_per_s,
                                        old_c,
                                        new_c,
                                        sample.num_requests_running,
                                        sample.num_requests_waiting,
                                        sample.kv_cache_usage_perc,
                                        backoff_reason,
                                    )
                            else:
                                self._backoff_streak = 0

                                # 3. Ramp-up trigger
                                is_healthy = (
                                    sample.kv_cache_usage_perc < self.kv_low_threshold
                                    and sample.num_requests_waiting == 0.0
                                    and sample.num_requests_waiting_capacity == 0.0
                                    and (delta_preemptions is None or delta_preemptions == 0.0)
                                    and (
                                        prefix_hit_rate is not None
                                        and prefix_hit_rate >= self.min_prefix_hit_rate
                                    )
                                )
                                if is_healthy:
                                    self._healthy_streak += 1
                                    if (
                                        self._healthy_streak >= self.ramp_up_patience
                                        and self._ladder_idx > 0
                                    ):
                                        old_c = self._ladder[self._ladder_idx]
                                        self._ladder_idx -= 1
                                        new_c = self._ladder[self._ladder_idx]
                                        self._healthy_streak = 0
                                        ramp_event = RampUpEvent(
                                            timestamp_s=sample.timestamp_s,
                                            from_concurrency=old_c,
                                            to_concurrency=new_c,
                                            kv_cache_usage_perc=sample.kv_cache_usage_perc,
                                            prefix_hit_rate=(
                                                prefix_hit_rate
                                                if prefix_hit_rate is not None
                                                else 1.0
                                            ),
                                            num_requests_running=sample.num_requests_running,
                                            num_requests_waiting=sample.num_requests_waiting,
                                            reason="healthy_engine",
                                        )
                                        self._ramp_up_events.append(ramp_event)
                                        if self._limiter is not None:
                                            self._limiter.set_limit(new_c)
                                        self._logger.info(
                                            "vLLM healthy for %d samples; "
                                            "stepping concurrency UP %d -> %d "
                                            "(kv=%.3f prefix_hit=%.2f running=%.0f)",
                                            self.ramp_up_patience,
                                            old_c,
                                            new_c,
                                            sample.kv_cache_usage_perc,
                                            prefix_hit_rate or 1.0,
                                            sample.num_requests_running,
                                        )
                                else:
                                    self._healthy_streak = 0
                else:
                    if sample.prefix_cache_queries_total > 0.0:
                        prefix_hit_rate = (
                            sample.prefix_cache_hits_total / sample.prefix_cache_queries_total
                        )
                    else:
                        prefix_hit_rate = 1.0
                self._prev_active = sample

            recorded = ThroughputSample(
                timestamp_s=sample.timestamp_s,
                generation_tokens_total=sample.generation_tokens_total,
                num_requests_running=sample.num_requests_running,
                num_requests_waiting=sample.num_requests_waiting,
                kv_cache_usage_perc=sample.kv_cache_usage_perc,
                dt_s=dt_s,
                delta_tokens=delta_tokens,
                tok_per_s=tok_per_s,
                concurrency_limit=self._ladder[self._ladder_idx],
                num_preemptions_total=sample.num_preemptions_total,
                prompt_tokens_total=sample.prompt_tokens_total,
                prefix_cache_queries_total=sample.prefix_cache_queries_total,
                prefix_cache_hits_total=sample.prefix_cache_hits_total,
                num_requests_waiting_capacity=sample.num_requests_waiting_capacity,
                delta_prompt_tokens=delta_prompt_tokens,
                prompt_tok_per_s=prompt_tok_per_s,
                delta_preemptions=delta_preemptions,
                delta_prefix_queries=delta_prefix_queries,
                delta_prefix_hits=delta_prefix_hits,
                prefix_hit_rate=prefix_hit_rate,
                is_prefilling=is_prefilling,
                is_generating=is_generating,
            )
            self._samples.append(recorded)
            return recorded

    def summary_dict(self, *, include_samples: bool = True) -> dict[str, Any]:
        """Serialize monitor telemetry, backoff events, and ramp-up events for JSON reporting."""
        with self._lock:
            active = [s.tok_per_s for s in self._samples if s.tok_per_s is not None]
            summary: dict[str, Any] = {
                "initial_concurrency": self._ladder[0],
                "final_concurrency": self._ladder[self._ladder_idx],
                "min_concurrency": self._min_concurrency,
                "max_concurrency": self._max_concurrency,
                "ladder": list(self._ladder),
                "min_tok_per_s_threshold": self.min_tok_per_s,
                "patience": self.patience,
                "kv_high_threshold": self.kv_high_threshold,
                "kv_low_threshold": self.kv_low_threshold,
                "min_prefix_hit_rate": self.min_prefix_hit_rate,
                "ramp_up_patience": self.ramp_up_patience,
                "sample_count": len(self._samples),
                "active_sample_count": len(active),
                "mean_active_tok_per_s": round(sum(active) / len(active), 3) if active else None,
                "min_active_tok_per_s": round(min(active), 3) if active else None,
                "max_active_tok_per_s": round(max(active), 3) if active else None,
                "peak_kv_cache_usage_perc": (
                    round(max(s.kv_cache_usage_perc for s in self._samples), 6)
                    if self._samples
                    else None
                ),
                "backoff_events": [e.to_dict() for e in self._backoff_events],
                "ramp_up_events": [e.to_dict() for e in self._ramp_up_events],
            }
            if include_samples:
                summary["samples"] = [s.to_dict() for s in self._samples]
            return summary


class VllmMonitorWorker:
    """Background daemon polling ``/metrics`` into an :class:`AdaptiveConcurrencyMonitor`."""

    def __init__(
        self,
        monitor: AdaptiveConcurrencyMonitor,
        *,
        metrics_url: str = DEFAULT_METRICS_URL,
        interval_s: float = 2.0,
        timeout_s: float = 5.0,
        fetcher: Callable[[], VllmMetricsSample] | None = None,
    ) -> None:
        if interval_s <= 0.0:
            raise ValueError(f"interval_s must be positive, got {interval_s}")
        self.monitor = monitor
        self.metrics_url = metrics_url
        self.interval_s = interval_s
        self.timeout_s = timeout_s
        self._fetcher = fetcher or (
            lambda: fetch_vllm_metrics(self.metrics_url, timeout_s=self.timeout_s)
        )
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.scrape_errors: list[str] = []

    def poll_once(self) -> ThroughputSample | None:
        try:
            sample = self._fetcher()
        except (urllib.error.URLError, TimeoutError, OSError, MetricsParseError) as exc:
            self.scrape_errors.append(str(exc))
            _LOGGER.warning("vLLM metrics scrape failed: %s", exc)
            return None
        return self.monitor.record_sample(sample)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            self.poll_once()
            self._stop_event.wait(self.interval_s)

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="vllm-metrics-monitor", daemon=True)
        self._thread.start()

    def stop(self, timeout_s: float = 5.0) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)
            self._thread = None
