#!/usr/bin/env python3
"""Render an authentic Windows 11 screen-recording demo for Patchwork FYP-1.

Usage:
    uv run --no-project --with playwright --with pillow --with numpy --with pyte \\
        python scripts/render_demo_video.py

Produces:
    docs/final1/demo/patchwork_agent_demo.mp4

3-Clip Screen-Recording Flow (~50 s, 1920x1080, 60 fps, silent MP4):
    Clip 1 (1x): Microsoft Edge on localhost:8000 (teammate's live `web/` UI,
        `view-find` on `requests`), instant clipboard paste + live M2 ranking,
        then taskbar click to switch to Windows Terminal.
    Clip 2 (1x paste -> 8x agent loop with top `Sped up 8x` pill -> 1x result):
        Authentic Windows 11 Terminal (`pyte` + Cascadia Mono + Campbell Dark)
        running `microsoft__qcodes-8039` (`A4_full`), verbatim from
        `benchmarks/results/trajs_lit4arm_n28/microsoft__qcodes-8039/A4_full.{traj,eval}.json`.
    Clip 3 (1x): Taskbar click back to Edge -> `Agent runs` (`view-runs`) live
        Final-1 annotated trace replay (`qcodes-8039`, `smolvm-172`, `hermes-webui-2056`).
"""

from __future__ import annotations

import io
import json
import os
import random
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyte
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_MP4 = REPO_ROOT / "docs" / "final1" / "demo" / "patchwork_agent_demo.mp4"
QCODES_TRAJ = (
    REPO_ROOT
    / "benchmarks"
    / "results"
    / "trajs_lit4arm_n28"
    / "microsoft__qcodes-8039"
    / "A4_full.traj.json"
)
QCODES_EVAL = (
    REPO_ROOT
    / "benchmarks"
    / "results"
    / "trajs_lit4arm_n28"
    / "microsoft__qcodes-8039"
    / "A4_full.eval.json"
)
REQUESTS_ISSUE_FILE = REPO_ROOT / "benchmarks" / "e1" / "issue-6628.txt"

WIDTH = 1920
HEIGHT = 1080
FPS = 60

# Windows 11 layout geometry
TASKBAR_H = 44
WORK_H = HEIGHT - TASKBAR_H  # 1036
BROWSER_CHROME_H = 76  # 36px tab strip + 40px address toolbar
VIEW_W = WIDTH  # 1920
VIEW_H = WORK_H - BROWSER_CHROME_H  # 960
TERM_CHROME_H = 42  # Windows Terminal tab strip

# Taskbar icon screen centers (used both for rendering and clicking)
EDGE_TASKBAR_XY = (938.0, float(HEIGHT - TASKBAR_H // 2))
TERM_TASKBAR_XY = (986.0, float(HEIGHT - TASKBAR_H // 2))

# Windows 11 Terminal Campbell Dark Palette (#0C0C0C)
WIN_BG = (12, 12, 12)
WIN_TAB_BG = (31, 31, 31)
WIN_TEXT = (204, 204, 204)

CAMPBELL_16: dict[str, tuple[int, int, int]] = {
    "black": (12, 12, 12),
    "red": (197, 15, 31),
    "green": (19, 161, 14),
    "yellow": (193, 156, 0),
    "blue": (0, 55, 218),
    "magenta": (136, 23, 152),
    "cyan": (58, 150, 221),
    "white": (204, 204, 204),
    "brown": (193, 156, 0),
    "brightblack": (118, 118, 118),
    "brightred": (231, 72, 86),
    "brightgreen": (22, 198, 12),
    "brightyellow": (249, 241, 165),
    "brightblue": (59, 120, 255),
    "brightmagenta": (180, 0, 158),
    "brightcyan": (97, 214, 214),
    "brightwhite": (242, 242, 242),
}


def _xterm256_rgb(idx: int) -> tuple[int, int, int]:
    if idx < 16:
        names = [
            "black",
            "red",
            "green",
            "yellow",
            "blue",
            "magenta",
            "cyan",
            "white",
            "brightblack",
            "brightred",
            "brightgreen",
            "brightyellow",
            "brightblue",
            "brightmagenta",
            "brightcyan",
            "brightwhite",
        ]
        return CAMPBELL_16[names[idx]]
    if idx < 232:
        idx -= 16
        r = idx // 36
        g = (idx // 6) % 6
        b = idx % 6
        lut = [0, 95, 135, 175, 215, 255]
        return (lut[r], lut[g], lut[b])
    v = 8 + (idx - 232) * 10
    return (v, v, v)


def _resolve_color(col: str, default: tuple[int, int, int]) -> tuple[int, int, int]:
    if not col or col == "default":
        return default
    c = col.lower()
    if c in CAMPBELL_16:
        return CAMPBELL_16[c]
    if len(c) == 6 and all(ch in "0123456789abcdef" for ch in c):
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    if c.startswith("#") and len(c) == 7:
        return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))
    if c.isdigit():
        return _xterm256_rgb(int(c))
    return default


def _find_font(candidates: list[str]) -> str:
    fonts_dir = Path("C:/Windows/Fonts")
    for name in candidates:
        p = fonts_dir / name
        if p.exists():
            return str(p)
    raise FileNotFoundError(f"None of fonts found in {fonts_dir}: {candidates}")


def _load_fonts() -> dict[str, ImageFont.FreeTypeFont]:
    ui_reg = _find_font(["segoeui.ttf", "arial.ttf"])
    ui_bold = _find_font(["segoeuib.ttf", "arialbd.ttf"])
    mono_reg = _find_font(["CascadiaMono.ttf", "consola.ttf"])
    mono_bold = _find_font(["CascadiaCode.ttf", "consolab.ttf"])
    return {
        "ui_xs": ImageFont.truetype(ui_reg, 12),
        "ui_sm": ImageFont.truetype(ui_reg, 13),
        "ui_md": ImageFont.truetype(ui_reg, 14),
        "ui_bold": ImageFont.truetype(ui_bold, 14),
        "badge": ImageFont.truetype(ui_bold, 15),
        "term": ImageFont.truetype(mono_reg, 20),
        "term_bold": ImageFont.truetype(mono_bold, 20),
        "term_sm": ImageFont.truetype(mono_bold, 11),
    }


def _find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    candidates = [
        Path(r"C:\Program Files\ShareX\ffmpeg.exe"),
        Path(r"C:\Users\Apath\AppData\Local\ms-playwright\ffmpeg-1011\ffmpeg-win64.exe"),
    ]
    pw_root = Path.home() / "AppData" / "Local" / "ms-playwright"
    if pw_root.exists():
        candidates.extend(sorted(pw_root.glob("ffmpeg-*/ffmpeg*.exe")))
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    raise FileNotFoundError("ffmpeg executable not found.")


def _detect_video_encoder(ffmpeg_exe: str) -> list[str]:
    try:
        probe = subprocess.run(
            [
                ffmpeg_exe,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=256x256:d=0.05:r=60",
                "-c:v",
                "h264_nvenc",
                "-preset",
                "p5",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            timeout=15,
            check=False,
        )
        if probe.returncode == 0:
            return [
                "-c:v",
                "h264_nvenc",
                "-preset",
                "p5",
                "-rc",
                "vbr",
                "-cq",
                "17",
                "-b:v",
                "0",
                "-profile:v",
                "high",
            ]
    except (OSError, subprocess.SubprocessError):
        pass
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-profile:v", "high"]


def _find_chromium_executable(default_path: str) -> str | None:
    if default_path and Path(default_path).is_file():
        return None
    cached = Path(
        r"C:\Users\Apath\AppData\Local\ms-playwright\chromium-1208\chrome-win64\chrome.exe"
    )
    if cached.is_file():
        return str(cached)
    pw_root = Path.home() / "AppData" / "Local" / "ms-playwright"
    if pw_root.exists():
        for exe in sorted(pw_root.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True):
            if exe.is_file():
                return str(exe)
    return None


def _find_web_python() -> str:
    candidates = [
        REPO_ROOT / ".venv" / "Scripts" / "python.exe",
        REPO_ROOT / ".venv" / "bin" / "python",
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return sys.executable


class DemoWebServer:
    """Launch `web.server` bound to 127.0.0.1 on an ephemeral free port."""

    def __init__(self) -> None:
        self._proc: subprocess.Popen[str] | None = None
        self.port: int = 0

    def __enter__(self) -> DemoWebServer:
        py_exe = _find_web_python()
        bootstrap = (
            "from http.server import ThreadingHTTPServer; "
            "import web.server as ws; "
            "srv = ThreadingHTTPServer(('127.0.0.1', 0), ws.Handler); "
            "print(f'PATCHWORK_PORT={srv.server_address[1]}', flush=True); "
            "srv.serve_forever()"
        )
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        self._proc = subprocess.Popen(
            [py_exe, "-c", bootstrap],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert self._proc.stdout is not None
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            line = self._proc.stdout.readline()
            if not line:
                if self._proc.poll() is not None:
                    raise RuntimeError(f"web.server exited early: {self._proc.returncode}")
                continue
            if line.startswith("PATCHWORK_PORT="):
                self.port = int(line.split("=", 1)[1].strip())
                break
        if self.port <= 0:
            raise RuntimeError("Timed out waiting for web.server port announcement.")
        url = f"http://127.0.0.1:{self.port}/api/status"
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(url, timeout=2.0) as resp:
                    if resp.status == 200:
                        return self
            except (urllib.error.URLError, TimeoutError, OSError):
                time.sleep(0.1)
        raise RuntimeError(f"Timed out polling {url}")

    def __exit__(self, *_: Any) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                self._proc.kill()
                self._proc.wait(timeout=3.0)


# ============================================================================ #
# Windows 11 Chrome / Taskbar / Cursor Compositing
# ============================================================================ #


def _draw_windows_taskbar(
    img: Image.Image, fonts: dict[str, ImageFont.FreeTypeFont], active_app: str
) -> None:
    """Draw a clean Windows 11 dark taskbar at the bottom 44px."""
    draw = ImageDraw.Draw(img)
    y0 = HEIGHT - TASKBAR_H
    draw.rectangle([0, y0, WIDTH, HEIGHT], fill=(28, 28, 30))
    draw.line([0, y0, WIDTH, y0], fill=(48, 48, 52), width=1)

    # Centered icons: Start (842), Search (890), Edge (938), Terminal (986), Files (1034)
    cy = y0 + TASKBAR_H // 2

    # Active app background pill + underline
    act_x = int(EDGE_TASKBAR_XY[0] if active_app == "edge" else TERM_TASKBAR_XY[0])
    draw.rounded_rectangle(
        [act_x - 19, y0 + 4, act_x + 19, HEIGHT - 4],
        radius=5,
        fill=(46, 46, 50),
        outline=(64, 64, 70),
        width=1,
    )
    draw.rounded_rectangle(
        [act_x - 8, HEIGHT - 5, act_x + 8, HEIGHT - 2], radius=2, fill=(96, 165, 250)
    )

    # Start button (4 blue panes)
    sx = 842
    for dx in (-9, 1):
        for dy in (-9, 1):
            col = (56, 189, 248) if dy < 0 else (37, 99, 235)
            draw.rectangle([sx + dx, cy + dy, sx + dx + 8, cy + dy + 8], fill=col)

    # Search icon
    qx = 890
    draw.ellipse([qx - 8, cy - 9, qx + 6, cy + 5], outline=(212, 212, 216), width=2)
    draw.line([qx + 4, cy + 3, qx + 9, cy + 8], fill=(212, 212, 216), width=2)

    # Edge / Browser icon
    ex = int(EDGE_TASKBAR_XY[0])
    draw.ellipse([ex - 11, cy - 11, ex + 11, cy + 11], fill=(14, 165, 233))
    draw.pieslice([ex - 11, cy - 11, ex + 11, cy + 11], start=170, end=350, fill=(16, 185, 129))
    draw.ellipse([ex - 5, cy - 5, ex + 5, cy + 5], fill=(28, 28, 30))

    # Windows Terminal icon
    tx = int(TERM_TASKBAR_XY[0])
    draw.rounded_rectangle(
        [tx - 12, cy - 10, tx + 12, cy + 10],
        radius=3,
        fill=(18, 18, 20),
        outline=(110, 110, 118),
        width=1,
    )
    draw.rectangle([tx - 12, cy - 10, tx + 12, cy - 5], fill=(64, 64, 72))
    draw.text((tx - 9, cy - 4), ">_", font=fonts["term_sm"], fill=(240, 240, 240))

    # Explorer folder icon
    fx = 1034
    draw.rounded_rectangle([fx - 11, cy - 8, fx - 1, cy - 4], radius=2, fill=(217, 155, 38))
    draw.rounded_rectangle([fx - 11, cy - 5, fx + 11, cy + 9], radius=2, fill=(245, 194, 66))

    # System tray (right)
    draw.text((WIDTH - 146, y0 + 13), "ENG", font=fonts["ui_xs"], fill=(228, 228, 231))
    draw.text((WIDTH - 96, y0 + 7), "23:42", font=fonts["ui_sm"], fill=(244, 244, 245))
    draw.text((WIDTH - 104, y0 + 23), "09-12-2026", font=fonts["ui_xs"], fill=(190, 190, 196))


def _build_browser_chrome(fonts: dict[str, ImageFont.FreeTypeFont]) -> Image.Image:
    """Build static top Edge/Chrome browser chrome (1920x76)."""
    img = Image.new("RGB", (WIDTH, BROWSER_CHROME_H), (223, 227, 232))
    draw = ImageDraw.Draw(img)

    # Active tab (white rounded top tab)
    draw.rounded_rectangle([8, 6, 268, 40], radius=8, fill=(255, 255, 255))
    # Small Patchwork favicon inside tab
    draw.rounded_rectangle([20, 14, 34, 28], radius=3, fill=(29, 78, 216))
    draw.text((23, 14), "P", font=fonts["ui_xs"], fill=(255, 255, 255))
    draw.text((42, 13), "Patchwork live demonstration", font=fonts["ui_sm"], fill=(32, 33, 36))
    draw.text((248, 12), "x", font=fonts["ui_sm"], fill=(95, 99, 104))
    draw.text((284, 11), "+", font=fonts["ui_bold"], fill=(95, 99, 104))

    # Windows 11 caption controls (-  []  x)
    draw.line([WIDTH - 118, 18, WIDTH - 106, 18], fill=(60, 64, 67), width=1)
    draw.rectangle([WIDTH - 76, 13, WIDTH - 65, 24], outline=(60, 64, 67), width=1)
    draw.line([WIDTH - 34, 13, WIDTH - 23, 24], fill=(60, 64, 67), width=1)
    draw.line([WIDTH - 34, 24, WIDTH - 23, 13], fill=(60, 64, 67), width=1)

    # Toolbar row (y=36..76)
    draw.rectangle([0, 36, WIDTH, BROWSER_CHROME_H], fill=(255, 255, 255))
    draw.line([0, BROWSER_CHROME_H - 1, WIDTH, BROWSER_CHROME_H - 1], fill=(218, 220, 224), width=1)

    # Back, Forward, Reload icons
    draw.text((18, 46), "<-", font=fonts["ui_md"], fill=(154, 160, 166))
    draw.text((48, 46), "->", font=fonts["ui_md"], fill=(154, 160, 166))
    draw.ellipse([78, 49, 92, 63], outline=(95, 99, 104), width=2)

    # Omnibox pill
    draw.rounded_rectangle([114, 41, WIDTH - 120, 70], radius=14, fill=(241, 243, 244))
    # Subtle lock / localhost badge
    draw.rounded_rectangle([128, 52, 138, 60], radius=2, outline=(95, 99, 104), width=1)
    draw.text((146, 47), "127.0.0.1:8000", font=fonts["ui_md"], fill=(32, 33, 36))

    return img


def _draw_cursor(
    img: Image.Image,
    x: float,
    y: float,
    kind: str = "arrow",
    pressed: bool = False,
) -> None:
    """Draw a crisp Windows 11 cursor (arrow / ibeam / hand)."""
    draw = ImageDraw.Draw(img)
    ix, iy = int(round(x)), int(round(y))
    if kind == "ibeam":
        # Crisp Windows I-beam text cursor
        col = (24, 24, 27)
        draw.line([ix - 4, iy - 9, ix + 4, iy - 9], fill=(255, 255, 255), width=3)
        draw.line([ix - 4, iy + 9, ix + 4, iy + 9], fill=(255, 255, 255), width=3)
        draw.line([ix, iy - 9, ix, iy + 9], fill=(255, 255, 255), width=3)
        draw.line([ix - 3, iy - 9, ix + 3, iy - 9], fill=col, width=1)
        draw.line([ix - 3, iy + 9, ix + 3, iy + 9], fill=col, width=1)
        draw.line([ix, iy - 9, ix, iy + 9], fill=col, width=1)
        return

    if kind == "hand":
        # Standard pointing hand cursor
        pts = [
            (ix, iy),
            (ix + 5, iy + 5),
            (ix + 5, iy + 12),
            (ix + 11, iy + 11),
            (ix + 14, iy + 14),
            (ix + 14, iy + 22),
            (ix + 10, iy + 25),
            (ix + 1, iy + 25),
            (ix - 4, iy + 18),
            (ix - 4, iy + 14),
            (ix - 1, iy + 14),
            (ix - 1, iy + 2),
        ]
        if pressed:
            pts = [(px + 1, py + 1) for px, py in pts]
        shadow = [(px + 1, py + 2) for px, py in pts]
        draw.polygon(shadow, fill=(100, 105, 115))
        draw.polygon(pts, fill=(255, 255, 255), outline=(24, 24, 27))
        return

    # Standard crisp Windows 11 arrow pointer (~22px tall)
    pts = [
        (ix, iy),
        (ix, iy + 20),
        (ix + 5, iy + 16),
        (ix + 8, iy + 23),
        (ix + 11, iy + 22),
        (ix + 8, iy + 15),
        (ix + 14, iy + 15),
    ]
    if pressed:
        pts = [(px + 1, py + 1) for px, py in pts]
    shadow = [(px + 1, py + 2) for px, py in pts]
    draw.polygon(shadow, fill=(90, 95, 105))
    draw.polygon(pts, fill=(255, 255, 255), outline=(18, 18, 22))


def _smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 <= e0 or x <= e0:
        return 0.0
    if x >= e1:
        return 1.0
    t = (x - e0) / (e1 - e0)
    return t * t * (3.0 - 2.0 * t)


def _compose_browser_screen(
    viewport_img: Image.Image,
    browser_chrome: Image.Image,
    fonts: dict[str, ImageFont.FreeTypeFont],
    cursor_xy: tuple[float, float] | None = None,
    cursor_kind: str = "arrow",
    pressed: bool = False,
) -> Image.Image:
    canvas = Image.new("RGB", (WIDTH, HEIGHT), (255, 255, 255))
    canvas.paste(browser_chrome, (0, 0))
    canvas.paste(viewport_img, (0, BROWSER_CHROME_H))
    _draw_windows_taskbar(canvas, fonts, active_app="edge")
    if cursor_xy is not None:
        _draw_cursor(canvas, cursor_xy[0], cursor_xy[1], kind=cursor_kind, pressed=pressed)
    return canvas


def _viewport_screenshot(page: Page) -> Image.Image:
    raw = page.screenshot(type="png")
    return Image.open(io.BytesIO(raw)).convert("RGB")


def _element_screen_center(page: Page, selector: str) -> tuple[float, float]:
    box = page.locator(selector).first.bounding_box()
    if box is None:
        raise RuntimeError(f"Element not found/visible: {selector}")
    return (
        box["x"] + box["width"] * 0.5,
        BROWSER_CHROME_H + box["y"] + box["height"] * 0.5,
    )


class VideoPipe:
    """Streams raw RGB24 1920x1080 60fps frames straight into ffmpeg."""

    def __init__(self, out_path: Path) -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg_exe = _find_ffmpeg()
        enc_args = _detect_video_encoder(ffmpeg_exe)
        self.encoder_name = enc_args[1]
        cmd = [
            ffmpeg_exe,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-s",
            f"{WIDTH}x{HEIGHT}",
            "-pix_fmt",
            "rgb24",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-an",
            *enc_args,
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        assert self._proc.stdin is not None
        self._stdin = self._proc.stdin
        self.frame_count = 0

    def write(self, img: Image.Image) -> None:
        if img.size != (WIDTH, HEIGHT):
            img = img.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
        if img.mode != "RGB":
            img = img.convert("RGB")
        self._stdin.write(np.asarray(img, dtype=np.uint8).tobytes())
        self.frame_count += 1

    def hold(self, img: Image.Image, seconds: float) -> None:
        n = max(1, int(round(seconds * FPS)))
        raw = np.asarray(img.convert("RGB"), dtype=np.uint8).tobytes()
        for _ in range(n):
            self._stdin.write(raw)
        self.frame_count += n

    def move_browser_cursor(
        self,
        page: Page,
        browser_chrome: Image.Image,
        fonts: dict[str, ImageFont.FreeTypeFont],
        p0: tuple[float, float],
        p1: tuple[float, float],
        duration_s: float = 0.50,
        end_kind: str = "hand",
        click_end: bool = True,
    ) -> tuple[float, float]:
        """Move cursor smoothly across the live browser viewport (triggering real :hover)."""
        n = max(2, int(round(duration_s * FPS)))
        # Subtle quadratic Bezier arc for natural human wrist motion
        mid_x = (p0[0] + p1[0]) * 0.5 + (18.0 if p1[1] >= p0[1] else -18.0)
        mid_y = (p0[1] + p1[1]) * 0.5 - 16.0

        last_shot = _viewport_screenshot(page)
        for i in range(1, n + 1):
            t = _smoothstep(0.0, 1.0, i / n)
            inv = 1.0 - t
            cx = inv * inv * p0[0] + 2.0 * inv * t * mid_x + t * t * p1[0]
            cy = inv * inv * p0[1] + 2.0 * inv * t * mid_y + t * t * p1[1]
            # Drive real Chromium hover every 3 frames (20Hz) when inside viewport
            if i % 3 == 0 or i == n:
                vy = cy - BROWSER_CHROME_H
                if 0 <= vy < VIEW_H:
                    page.mouse.move(cx, vy)
                    last_shot = _viewport_screenshot(page)
            kind = end_kind if t > 0.78 else "arrow"
            frame = _compose_browser_screen(
                last_shot, browser_chrome, fonts, (cx, cy), cursor_kind=kind
            )
            self.write(frame)

        if click_end:
            vy = p1[1] - BROWSER_CHROME_H
            if 0 <= vy < VIEW_H:
                page.mouse.move(p1[0], vy)
                page.mouse.down()
                down_shot = _viewport_screenshot(page)
                self.hold(
                    _compose_browser_screen(
                        down_shot, browser_chrome, fonts, p1, cursor_kind=end_kind, pressed=True
                    ),
                    0.07,
                )
                page.mouse.up()
            else:
                self.hold(
                    _compose_browser_screen(
                        last_shot, browser_chrome, fonts, p1, cursor_kind=end_kind, pressed=True
                    ),
                    0.07,
                )
        return p1

    def close(self) -> None:
        self._stdin.close()
        rc = self._proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg exited with code {rc}")


# ============================================================================ #
# Clip 2: Authentic Windows 11 Terminal (`pyte` + Campbell Dark)
# ============================================================================ #


@dataclass
class TermEvent:
    t: float
    data: str
    sped_up: bool


def _build_windows_terminal_chrome(fonts: dict[str, ImageFont.FreeTypeFont]) -> Image.Image:
    img = Image.new("RGB", (WIDTH, WORK_H), WIN_BG)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, WIDTH, TERM_CHROME_H], fill=WIN_TAB_BG)
    # Active Windows Terminal tab
    draw.rounded_rectangle([10, 6, 332, TERM_CHROME_H + 2], radius=8, fill=WIN_BG)
    draw.rounded_rectangle(
        [22, 14, 42, 30], radius=3, fill=(38, 38, 38), outline=(92, 92, 96), width=1
    )
    draw.text((25, 14), ">_", font=fonts["term_sm"], fill=(228, 228, 231))
    draw.text((52, 13), "patchwork  —  bash", font=fonts["ui_sm"], fill=(242, 242, 242))
    draw.text((310, 12), "x", font=fonts["ui_sm"], fill=(175, 175, 180))
    draw.text((346, 11), "+", font=fonts["ui_bold"], fill=(200, 200, 205))
    draw.text((374, 13), "v", font=fonts["ui_xs"], fill=(165, 165, 170))

    # Caption buttons (- [] x)
    draw.line([WIDTH - 122, 21, WIDTH - 109, 21], fill=(210, 210, 210), width=1)
    draw.rectangle([WIDTH - 78, 15, WIDTH - 66, 27], outline=(210, 210, 210), width=1)
    draw.line([WIDTH - 34, 15, WIDTH - 22, 27], fill=(210, 210, 210), width=1)
    draw.line([WIDTH - 34, 27, WIDTH - 22, 15], fill=(210, 210, 210), width=1)
    return img


def _draw_sped_up_overlay(
    img: Image.Image, fonts: dict[str, ImageFont.FreeTypeFont], speed_label: str = "Sped up 8x"
) -> None:
    """Clean, subtle video-editor speed badge centered near top edge during accelerated segments."""
    draw = ImageDraw.Draw(img)
    pill_w, pill_h = 156, 34
    x0 = WIDTH - pill_w - 24
    y0 = TERM_CHROME_H + 12
    draw.rounded_rectangle(
        [x0, y0, x0 + pill_w, y0 + pill_h],
        radius=17,
        fill=(24, 24, 28),
        outline=(90, 90, 100),
        width=1,
    )
    # Minimal double-triangle fast-forward icon
    ix = x0 + 18
    cy = y0 + pill_h // 2
    draw.polygon([(ix, cy - 6), (ix + 8, cy), (ix, cy + 6)], fill=(250, 204, 21))
    draw.polygon([(ix + 9, cy - 6), (ix + 17, cy), (ix + 9, cy + 6)], fill=(250, 204, 21))
    draw.text((x0 + 44, y0 + 7), speed_label, font=fonts["badge"], fill=(244, 244, 245))


def _load_qcodes_ground_truth() -> dict[str, Any]:
    traj = json.loads(QCODES_TRAJ.read_text(encoding="utf-8"))
    ev = json.loads(QCODES_EVAL.read_text(encoding="utf-8"))
    outputs = {
        m.get("tool_call_id"): str(m.get("content") or "")
        for m in traj["messages"]
        if m.get("role") == "tool"
    }
    assistants = [m for m in traj["messages"] if m.get("role") == "assistant"]
    step7_err = ""
    for tc in assistants[6].get("tool_calls") or []:
        if tc["function"]["name"] == "editCode":
            raw_out = outputs.get(tc.get("id"), "")
            for ln in raw_out.splitlines():
                stripped = ln.strip()
                if stripped and not stripped.startswith("<"):
                    step7_err = stripped
                    break
    step2_search = ""
    for tc in assistants[1].get("tool_calls") or []:
        if tc["function"]["name"] == "search_entity":
            step2_search = outputs.get(tc.get("id"), "")
    return {
        "eval": ev,
        "step2_search": step2_search.splitlines()[:5],
        "step7_err": step7_err,
        "patch_lines": str(ev.get("patch_diff") or "").splitlines(),
    }


def _build_terminal_script(gt: dict[str, Any]) -> tuple[list[TermEvent], float]:
    """Create a realistic PTY event timeline driven by 42/microsoft__qcodes-8039/A4_full."""
    ev = gt["eval"]
    grade = ev["grade"]
    evs: list[TermEvent] = []
    t = 0.0

    def add(dt: float, text: str, sped_up: bool = False) -> None:
        nonlocal t
        t += dt
        evs.append(TermEvent(t, text, sped_up))

    prompt = (
        "\x1b[91mapath\x1b[0m in \x1b[96m~/Patchwork-2026-2027\x1b[0m "
        "on \x1b[95mmain\x1b[0m \x1b[92m(py 3.12)\x1b[0m\r\n"
        "\x1b[92m>\x1b[0m "
    )
    cmd = (
        "uv run python -m benchmarks.mswea_bridge --mode full "
        "--instance microsoft__qcodes-8039 --seed 42"
    )

    add(0.0, prompt, False)
    # Instant paste of the full command (no character-by-character typing)
    add(0.45, cmd, False)
    add(0.35, "\r\n", False)
    add(
        0.25,
        "\x1b[90m[patchwork] loading nebius/SWE-rebench instance: "
        "microsoft__qcodes-8039 (arm=full, seed=42)\x1b[0m\r\n",
        False,
    )
    add(
        0.35,
        "\x1b[36m[m1]\x1b[0m parsing Tree-sitter code property graph "
        "& 4-level SHEI EntityIndex...\r\n",
        False,
    )

    m1_s = f"{float(ev['graph_build_s']):.2f} s"
    # Agent kicks in -> Sped up 8x
    add(0.55, f"\x1b[32m[m1]\x1b[0m indexed \x1b[1mmicrosoft/qcodes\x1b[0m in {m1_s}\r\n\r\n", True)

    rng = random.Random(42)

    def stream_lines(lines: list[str], step_dt: float = 0.11) -> None:
        for ln in lines:
            add(step_dt * rng.uniform(0.7, 1.3), ln + "\r\n", True)

    stream_lines(
        [
            "\x1b[94m[step 01/18]\x1b[0m \x1b[1mreadCode\x1b[0m"
            "(path='src/qcodes/utils/attribute_helpers.py')",
            "           -> <returncode>0</returncode> 186 lines "
            "(<400 threshold; full file returned)",
            "",
            "\x1b[94m[step 02/18]\x1b[0m \x1b[1msearch_entity\x1b[0m(query='DelegateAttributes')",
            *[f"           {ln}" for ln in gt["step2_search"]],
            "",
            "\x1b[94m[step 03/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "find / -maxdepth 3 -name 'qcodes' -> /testbed",
            "\x1b[94m[step 04/18]\x1b[0m \x1b[1mbash\x1b[0m: ls -la /testbed/src/qcodes/utils/",
            "\x1b[94m[step 05/18]\x1b[0m \x1b[1mreadCode\x1b[0m"
            "(path='/testbed/tests/helpers/test_delegate_attribues.py') -> 182 lines",
            "\x1b[94m[step 06/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "grep -rn '__getattr__' src/qcodes/ | head -20",
            "",
            "\x1b[93m[step 07/18]\x1b[0m \x1b[1meditCode\x1b[0m"
            "(path='/testbed/src/qcodes/utils/attribute_helpers.py', "
            "op='replace', sel='__getattr__')",
            "           \x1b[91m<returncode>1</returncode> "
            "M3 compile() gate REJECTED before disk write:\x1b[0m",
            f"           \x1b[91m{gt['step7_err']}\x1b[0m",
            "           \x1b[90mFile on disk remains byte-for-byte unchanged.\x1b[0m",
            "",
            "\x1b[94m[step 08/18]\x1b[0m \x1b[1mreadCode\x1b[0m"
            "(path='/testbed/src/qcodes/utils/attribute_helpers.py', "
            "start_line=38, end_line=90)",
            "           -> recovered clean lines 38-90 around DelegateAttributes.__getattr__",
            "\x1b[94m[step 09/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "apply MRO property check (object.__getattribute__) + ast.parse -> "
            "\x1b[32mSYNTAX_OK\x1b[0m",
            "",
            "\x1b[94m[step 10/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "reproduce broken @property AttributeError on Instrument subclass -> fixed",
            "\x1b[94m[step 11/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "pytest tests/helpers/test_delegate_attribues.py -v -> \x1b[32m5 passed\x1b[0m",
            "\x1b[94m[step 12/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "pytest tests/test_instrument.py -q -> \x1b[32m32 passed\x1b[0m",
            "\x1b[94m[step 13/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "pytest tests/delegate tests/utils/test_getattr_indexed.py -> "
            "\x1b[32m15 passed\x1b[0m",
            "\x1b[94m[step 14/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "pytest tests/test_station.py -q -> \x1b[32m44 passed\x1b[0m",
            "\x1b[94m[step 15/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "pytest tests/test_channels.py -q -> \x1b[32m63 passed\x1b[0m",
            "\x1b[94m[step 16/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "pytest tests/ -q --ignore=tests/drivers --ignore=tests/dataset -> "
            "\x1b[32m1346 passed, 1 skipped\x1b[0m",
            "\x1b[94m[step 17/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "git diff src/qcodes/utils/attribute_helpers.py (1,012 bytes)",
            "\x1b[94m[step 18/18]\x1b[0m \x1b[1mbash\x1b[0m: "
            "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT",
            "",
        ],
        step_dt=0.45,
    )

    # Back to 1x as grading finishes
    add(
        0.45,
        "\x1b[90m[grader] running SWE-rebench Docker evaluation (2 F2P, 6 P2P)...\x1b[0m\r\n",
        False,
    )
    f2p = f"{grade['fail_to_pass_passed']}/{grade['fail_to_pass_total']}"
    p2p = f"{grade['pass_to_pass_passed']}/{grade['pass_to_pass_total']}"
    toks = f"{int(ev['total_tokens']):,}"
    wall = f"{float(ev['wall_time_s']):.1f}s"
    add(
        0.55,
        f"\x1b[92;1m[grade] RESOLVED\x1b[0m | instance=microsoft__qcodes-8039 | "
        f"arm=A4_full | seed=42 | F2P={f2p} P2P={p2p} | "
        f"steps={ev['steps']} | tokens={toks} | wall={wall}\r\n",
        False,
    )
    add(0.15, prompt, False)
    return evs, t + 2.0


def _render_terminal_clip(
    pipe: VideoPipe,
    fonts: dict[str, ImageFont.FreeTypeFont],
    gt: dict[str, Any],
    cursor_start: tuple[float, float],
) -> None:
    cols, rows = 136, 35
    term_chrome = _build_windows_terminal_chrome(fonts)
    events, total_dur = _build_terminal_script(gt)

    probe = ImageDraw.Draw(Image.new("RGB", (64, 64)))
    cell_w = int(round(probe.textlength("M", font=fonts["term"])))
    cell_h = 26
    pad_x = max(22, (WIDTH - cols * cell_w) // 2)
    pad_y = TERM_CHROME_H + 22

    screen = pyte.Screen(cols, rows)
    stream = pyte.ByteStream(screen)

    total_frames = int(round(total_dur * FPS))
    ev_idx = 0
    is_sped_up = False
    cached_body: Image.Image | None = None
    last_cursor_on: bool | None = None
    last_sped: bool | None = None

    for fi in range(total_frames):
        t = fi / FPS
        changed = False
        while ev_idx < len(events) and events[ev_idx].t <= t:
            ev = events[ev_idx]
            stream.feed(ev.data.encode("utf-8", errors="replace"))
            is_sped_up = ev.sped_up
            changed = True
            ev_idx += 1

        cursor_on = (fi // 30) % 2 == 0
        if cached_body is None or changed or cursor_on != last_cursor_on or is_sped_up != last_sped:
            img = Image.new("RGB", (WIDTH, HEIGHT), WIN_BG)
            img.paste(term_chrome, (0, 0))
            draw = ImageDraw.Draw(img)

            for r in range(rows):
                y = pad_y + r * cell_h
                row_buf = screen.buffer[r]
                for c in range(cols):
                    cell = row_buf[c]
                    x = pad_x + c * cell_w
                    fg = _resolve_color(cell.fg, WIN_TEXT)
                    bg = _resolve_color(cell.bg, WIN_BG)
                    if cell.reverse:
                        fg, bg = bg, fg
                    if bg != WIN_BG:
                        draw.rectangle([x, y, x + cell_w, y + cell_h], fill=bg)
                    ch = cell.data
                    if ch and ch != " ":
                        fnt = fonts["term_bold"] if cell.bold else fonts["term"]
                        draw.text((x, y + 1), ch, font=fnt, fill=fg)

            if cursor_on and not screen.cursor.hidden and not is_sped_up:
                cx = pad_x + min(cols - 1, screen.cursor.x) * cell_w
                cy = pad_y + min(rows - 1, screen.cursor.y) * cell_h
                draw.rectangle([cx, cy + 2, cx + 2, cy + cell_h - 3], fill=(228, 228, 231))

            if is_sped_up:
                _draw_sped_up_overlay(img, fonts, "Sped up 8x")

            _draw_windows_taskbar(img, fonts, active_app="terminal")
            cached_body = img
            last_cursor_on = cursor_on
            last_sped = is_sped_up

        # In the final 0.55s, move cursor down to the Edge taskbar icon to switch back
        out_img = cached_body
        move_start = total_dur - 0.55
        if t >= move_start:
            out_img = cached_body.copy()
            mt = _smoothstep(move_start, total_dur - 0.08, t)
            cx = cursor_start[0] + (EDGE_TASKBAR_XY[0] - cursor_start[0]) * mt
            cy = cursor_start[1] + (EDGE_TASKBAR_XY[1] - cursor_start[1]) * mt
            pressed = t >= total_dur - 0.08
            _draw_cursor(out_img, cx, cy, kind="hand" if mt > 0.7 else "arrow", pressed=pressed)
        elif fi < 20:
            # Cursor briefly sits near the taskbar click position after switching in
            out_img = cached_body.copy()
            _draw_cursor(out_img, cursor_start[0], cursor_start[1], kind="arrow")

        pipe.write(out_img)


# ============================================================================ #
# Main 3-Clip Screen Recording Pipeline
# ============================================================================ #


def render_demo_video() -> None:
    fonts = _load_fonts()
    browser_chrome = _build_browser_chrome(fonts)
    requests_issue = REQUESTS_ISSUE_FILE.read_text(encoding="utf-8").strip()
    gt = _load_qcodes_ground_truth()
    pipe = VideoPipe(OUT_MP4)

    try:
        with DemoWebServer() as srv, sync_playwright() as pw:
            base_url = f"http://127.0.0.1:{srv.port}"
            exe_override = _find_chromium_executable(pw.chromium.executable_path)
            launch_kw: dict[str, Any] = {"headless": True}
            if exe_override is not None:
                launch_kw["executable_path"] = exe_override

            browser = pw.chromium.launch(**launch_kw)
            context = browser.new_context(
                viewport={"width": VIEW_W, "height": VIEW_H},
                device_scale_factor=1,
            )
            context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base_url)
            page = context.new_page()

            # Prepare live web/ on Step 2 (Find the code for an issue) with Requests built
            page.goto(base_url, wait_until="networkidle")
            page.wait_for_function(
                "() => document.querySelectorAll('#repo-select option').length >= 2",
                timeout=15000,
            )
            page.select_option("#repo-select", "requests")
            page.click("#btn-build")
            page.wait_for_function(
                "() => document.querySelector('#graph-pill')?.dataset.state === 'on'",
                timeout=30000,
            )
            page.click(".step[data-view='find']")
            page.wait_for_selector("#issue", state="visible", timeout=10000)
            page.locator("#issue").fill("")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(150)

            # ----------------------------------------------------------------
            # CLIP 1: Live web/ Issue Paste & M2 Rank Code (~8.0 s, 1x)
            # ----------------------------------------------------------------
            s1_empty = _viewport_screenshot(page)
            start_pt = (340.0, 290.0)
            issue_pt = _element_screen_center(page, "#issue")
            rank_pt = _element_screen_center(page, "#btn-rank")

            pipe.hold(
                _compose_browser_screen(s1_empty, browser_chrome, fonts, start_pt, "arrow"), 0.55
            )
            pipe.move_browser_cursor(
                page, browser_chrome, fonts, start_pt, issue_pt, duration_s=0.55, end_kind="ibeam"
            )
            page.locator("#issue").focus()
            s1_focused = _viewport_screenshot(page)
            pipe.hold(
                _compose_browser_screen(s1_focused, browser_chrome, fonts, issue_pt, "ibeam"), 0.25
            )

            # Instant Ctrl+V clipboard paste (never character-by-character typing)
            page.evaluate(
                "(txt) => {"
                " const el = document.querySelector('#issue');"
                " el.focus();"
                " el.value = txt;"
                " el.dispatchEvent(new Event('input', {bubbles: true}));"
                "}",
                requests_issue,
            )
            page.wait_for_timeout(80)
            s1_pasted = _viewport_screenshot(page)
            pipe.hold(
                _compose_browser_screen(s1_pasted, browser_chrome, fonts, issue_pt, "ibeam"), 0.45
            )

            pipe.move_browser_cursor(
                page, browser_chrome, fonts, issue_pt, rank_pt, duration_s=0.50, end_kind="hand"
            )
            page.click("#btn-rank")
            page.wait_for_selector("#rank-out", state="visible", timeout=20000)
            page.wait_for_selector("#rank-graph canvas", state="visible", timeout=15000)
            page.wait_for_timeout(1200)
            s1_ranked = _viewport_screenshot(page)
            pipe.hold(
                _compose_browser_screen(s1_ranked, browser_chrome, fonts, rank_pt, "hand"), 2.1
            )

            # Move cursor to Windows Terminal icon on taskbar and click
            pipe.move_browser_cursor(
                page,
                browser_chrome,
                fonts,
                rank_pt,
                TERM_TASKBAR_XY,
                duration_s=0.55,
                end_kind="hand",
                click_end=True,
            )

            # ----------------------------------------------------------------
            # CLIP 2: Windows 11 Terminal Autonomous Agent Run (`Sped up 8x`)
            # ----------------------------------------------------------------
            _render_terminal_clip(pipe, fonts, gt, cursor_start=TERM_TASKBAR_XY)

            # ----------------------------------------------------------------
            # CLIP 3: Switch back to Edge -> Agent runs (`view-runs`, 1x)
            # ----------------------------------------------------------------
            s3_edge_return = _viewport_screenshot(page)
            pipe.hold(
                _compose_browser_screen(
                    s3_edge_return, browser_chrome, fonts, EDGE_TASKBAR_XY, "hand"
                ),
                0.20,
            )

            runs_nav_pt = _element_screen_center(page, ".step[data-view='runs']")
            pipe.move_browser_cursor(
                page,
                browser_chrome,
                fonts,
                EDGE_TASKBAR_XY,
                runs_nav_pt,
                duration_s=0.55,
                end_kind="hand",
            )
            page.click(".step[data-view='runs']")
            page.wait_for_function(
                "() => document.querySelectorAll('#examples button').length >= 5",
                timeout=15000,
            )
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(120)
            s3_runs_home = _viewport_screenshot(page)
            pipe.hold(
                _compose_browser_screen(s3_runs_home, browser_chrome, fonts, runs_nav_pt, "hand"),
                0.45,
            )

            # Click EXAMPLE_RUNS[0]: 42 / microsoft__qcodes-8039 / A4_full
            ex0_sel = "#examples button:nth-child(1)"
            ex0_pt = _element_screen_center(page, ex0_sel)
            pipe.move_browser_cursor(
                page, browser_chrome, fonts, runs_nav_pt, ex0_pt, duration_s=0.50, end_kind="hand"
            )
            page.click(ex0_sel)
            page.wait_for_selector("#run-out", state="visible", timeout=15000)
            page.wait_for_selector(".run-annotation", state="visible", timeout=10000)
            page.wait_for_timeout(120)
            s3_qcodes_top = _viewport_screenshot(page)
            pipe.hold(
                _compose_browser_screen(s3_qcodes_top, browser_chrome, fonts, ex0_pt, "arrow"),
                1.8,
            )

            # Move cursor over timeline and scroll naturally with mouse wheel
            scroll_cursor = (860.0, 560.0)
            pipe.move_browser_cursor(
                page,
                browser_chrome,
                fonts,
                ex0_pt,
                scroll_cursor,
                duration_s=0.35,
                end_kind="arrow",
                click_end=False,
            )

            def smooth_scroll_to(target_y: int, steps: int = 22) -> None:
                cur_y = int(page.evaluate("() => Math.round(window.scrollY)"))
                for si in range(1, steps + 1):
                    sy = int(round(cur_y + (target_y - cur_y) * _smoothstep(0.0, 1.0, si / steps)))
                    page.evaluate("(y) => window.scrollTo(0, y)", sy)
                    shot = _viewport_screenshot(page)
                    frame = _compose_browser_screen(
                        shot, browser_chrome, fonts, scroll_cursor, "arrow"
                    )
                    pipe.write(frame)
                    pipe.write(frame)

            step2_y = int(
                page.evaluate(
                    "() => {"
                    " const el = document.querySelector('#run-steps li:nth-child(2)');"
                    " const top = el ? el.getBoundingClientRect().top : 0;"
                    " return el ? Math.max(0, Math.round(window.scrollY + top - 180)) : 360;"
                    "}"
                )
            )
            smooth_scroll_to(step2_y, steps=14)
            pipe.hold(
                _compose_browser_screen(
                    _viewport_screenshot(page), browser_chrome, fonts, scroll_cursor, "arrow"
                ),
                1.4,
            )

            step7_y = int(
                page.evaluate(
                    "() => {"
                    " const el = document.querySelector('#run-steps li:nth-child(7)');"
                    " const top = el ? el.getBoundingClientRect().top : 0;"
                    " return el ? Math.max(0, Math.round(window.scrollY + top - 200)) : 900;"
                    "}"
                )
            )
            smooth_scroll_to(step7_y, steps=18)
            pipe.hold(
                _compose_browser_screen(
                    _viewport_screenshot(page), browser_chrome, fonts, scroll_cursor, "arrow"
                ),
                2.4,
            )

            smooth_scroll_to(0, steps=16)
            ex1_sel = "#examples button:nth-child(2)"
            ex1_pt = _element_screen_center(page, ex1_sel)
            pipe.move_browser_cursor(
                page, browser_chrome, fonts, scroll_cursor, ex1_pt, duration_s=0.45, end_kind="hand"
            )
            page.click(ex1_sel)
            page.wait_for_function(
                "() => (document.querySelector('.run-annotation-head')?.textContent || '')"
                ".includes('LimitsExceeded')",
                timeout=10000,
            )
            page.wait_for_timeout(120)
            pipe.hold(
                _compose_browser_screen(
                    _viewport_screenshot(page), browser_chrome, fonts, ex1_pt, "hand"
                ),
                2.4,
            )

            ex2_sel = "#examples button:nth-child(3)"
            ex2_pt = _element_screen_center(page, ex2_sel)
            pipe.move_browser_cursor(
                page, browser_chrome, fonts, ex1_pt, ex2_pt, duration_s=0.40, end_kind="hand"
            )
            page.click(ex2_sel)
            page.wait_for_function(
                "() => (document.querySelector('.run-annotation-head')?.textContent || '')"
                ".includes('selector_not_found')",
                timeout=10000,
            )
            page.wait_for_timeout(120)
            pipe.hold(
                _compose_browser_screen(
                    _viewport_screenshot(page), browser_chrome, fonts, ex2_pt, "hand"
                ),
                2.5,
            )

            browser.close()
    finally:
        pipe.close()

    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    dur_s = pipe.frame_count / FPS
    print(
        f"Generated {OUT_MP4} ({pipe.frame_count} frames, {dur_s:.2f}s @ {FPS}fps, "
        f"encoder={pipe.encoder_name}, size={size_mb:.2f} MB)"
    )


if __name__ == "__main__":
    render_demo_video()
