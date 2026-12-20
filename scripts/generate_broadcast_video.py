"""Render the election night as a CNN-style MP4 recap.

Plays data/election_sequence.csv in release_order (1 -> 182): Key Race Alert, Top-4 + Others
bars for the division, the X / 182 national counter with cumulative bars, the active District
Portal and the 22-district grid.

    python scripts/generate_broadcast_video.py              # full night, 182 results
    python scripts/generate_broadcast_video.py --limit 15   # fast preview clip

Output: output/election_2024_cnn_broadcast.mp4 (preview: ..._preview.mp4)
"""

from __future__ import annotations

import argparse
import sys
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import data_loader as dl  # noqa: E402
from backend.election_meta import CANDIDATE_COLORS, DISTRICTS, TOTAL_RESULTS  # noqa: E402

W, H, FPS = 1280, 720, 10
NAVY, RED, GOLD, WHITE, MUTED = (10, 26, 61), (204, 0, 0), (242, 194, 0), (255, 255, 255), (170, 185, 215)
OUT_DIR = ROOT / "output"


@lru_cache(maxsize=None)
def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = []
    try:
        import matplotlib
        base = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        candidates.append(base / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"))
    except ImportError:
        pass
    candidates += [Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
                   Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def hex_rgb(h: str) -> tuple[int, int, int]:
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


@lru_cache(maxsize=1)
def background() -> Image.Image:
    """Static layer drawn once: gradient, panels and fixed labels."""
    y = np.linspace(0, 1, H)[:, None]
    grad = (np.array(NAVY)[None, None, :] * (1 - 0.55 * y[..., None]) +
            np.array((19, 48, 107))[None, None, :] * (0.25 * (1 - y[..., None])))
    img = Image.fromarray(np.repeat(grad, W, axis=1).clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 64], fill=RED)
    d.text((24, 12), "ELECTION NIGHT IN SRI LANKA", font=font(28), fill=WHITE)
    d.text((26, 44), "2024 PRESIDENTIAL ELECTION  ·  ELECTION DESK", font=font(12, False), fill=WHITE)
    for box in ([24, 182, 628, 452], [652, 182, 1256, 452], [24, 466, 1256, 700]):
        d.rectangle(box, fill=(8, 19, 46), outline=(35, 64, 125))
        d.rectangle([box[0], box[1], box[2], box[1] + 4], fill=RED)
    return img


def draw_bars(d: ImageDraw.ImageDraw, x: int, y: int, w: int, breakdown: list[dict], grow: float, row_h: int = 44) -> None:
    max_pct = max(60.0, max(b["pct"] for b in breakdown) + 5)
    for i, b in enumerate(breakdown):
        yy = y + i * row_h
        d.text((x, yy + 8), b["short"], font=font(16), fill=WHITE)
        bw = int((w - 330) * (b["pct"] / max_pct) * grow)
        d.rectangle([x + 150, yy + 4, x + 150 + max(bw, 2), yy + row_h - 10], fill=hex_rgb(CANDIDATE_COLORS[b["key"]]))
        d.text((x + 160 + bw, yy + 8), f"{int(b['votes'] * grow):,}  {b['pct'] * grow:.2f}%", font=font(16), fill=WHITE)


def render_frame(df, idx: int, grow: float) -> Image.Image:
    img = background().copy()
    d = ImageDraw.Draw(img)
    row = df.iloc[idx]
    facts = dl.row_facts(row)
    nat = dl.national_tally(df, idx)

    d.text((W - 300, 8), f"{nat['counted']} / {TOTAL_RESULTS}", font=font(34), fill=WHITE)
    d.text((W - 300, 46), "RESULTS REPORTED", font=font(12), fill=WHITE)

    # key race alert
    d.rectangle([24, 78, 268, 166], fill=RED)
    d.text((40, 88), "KEY RACE", font=font(30), fill=WHITE)
    d.text((40, 122), "ALERT", font=font(30), fill=WHITE)
    d.text((176, 132), f"#{int(row.release_order)}", font=font(22), fill=GOLD)
    d.rectangle([268, 78, 1256, 166], fill=GOLD)
    name = row.display_name if len(row.display_name) < 48 else row.display_name[:46] + "…"
    d.text((288, 88), name.upper(), font=font(30), fill=NAVY)
    d.text((288, 132), f"{facts['leader_name'].upper()} LEADS BY {facts['margin_pct']:.2f} PTS  ·  "
                       f"TURNOUT {facts['turnout_pct']:.1f}%  ·  {row.announced_at}", font=font(16), fill=NAVY)

    # division + national panels
    d.text((40, 194), "DIVISION RESULT", font=font(18), fill=GOLD)
    draw_bars(d, 40, 226, 588, dl.vote_breakdown(row), grow)
    d.text((668, 194), "NATIONWIDE CUMULATIVE", font=font(18), fill=GOLD)
    draw_bars(d, 668, 226, 588, nat["breakdown"], 1.0)
    d.rectangle([668, 440, 1240, 446], fill=(35, 64, 125))
    d.rectangle([668, 440, 668 + int(572 * nat["counted"] / TOTAL_RESULTS), 446], fill=GOLD)

    # district portal + 22 grid
    dt = dl.district_tally(df, idx, row.district)
    d.text((40, 478), f"DISTRICT PORTAL  ·  {row.district.upper()}  ·  {dt['reported']} / {dt['total']} REPORTED",
           font=font(18), fill=GOLD)
    x0, total = 40, max(dt["valid_votes"], 1)
    for b in dt["breakdown"]:
        w = int(1200 * b["votes"] / total)
        d.rectangle([x0, 508, x0 + w, 532], fill=hex_rgb(CANDIDATE_COLORS[b["key"]]))
        if w > 90:
            d.text((x0 + 6, 511), f"{b['short'].split(' ')[0]} {b['pct']:.1f}%", font=font(14), fill=NAVY if b["key"] == "ranil" else WHITE)
        x0 += w
    tallies = {t["district"]: t for t in dl.all_district_tallies(df, idx)}
    tw, th = 104, 70
    for i, name in enumerate(DISTRICTS):
        gx, gy = 40 + (i % 11) * (tw + 6), 546 + (i // 11) * (th + 4)
        t = tallies[name]
        color = hex_rgb(CANDIDATE_COLORS[t["leader_key"]]) if t["leader_key"] else (68, 83, 111)
        active = name == row.district
        d.rectangle([gx, gy, gx + tw, gy + th], fill=(13, 31, 74), outline=GOLD if active else (35, 64, 125),
                    width=3 if active else 1)
        d.rectangle([gx, gy, gx + 6, gy + th], fill=color)
        d.text((gx + 12, gy + 10), name if len(name) < 12 else name[:11] + ".", font=font(13), fill=WHITE)
        d.text((gx + 12, gy + 36), f"{t['reported']} / {t['total']}", font=font(18), fill=GOLD if active else MUTED)
    return img


def title_card(text: str, sub: str) -> Image.Image:
    img = background().copy()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 280, W, 440], fill=RED)
    d.text((60, 300), text, font=font(52), fill=WHITE)
    d.text((62, 380), sub, font=font(22, False), fill=GOLD)
    return img


def render_video(limit: int = TOTAL_RESULTS, out: Path | None = None, seconds_per_result: float | None = None,
                 progress: Callable[[float], None] | None = None) -> Path:
    import imageio.v2 as imageio

    df = dl.load_sequence()
    limit = max(1, min(limit, len(df)))
    hold_s = seconds_per_result or (1.4 if limit <= 20 else 0.7)
    grow_frames, hold_frames = 4, max(1, int(hold_s * FPS) - 4)
    OUT_DIR.mkdir(exist_ok=True)
    out = out or OUT_DIR / ("election_2024_cnn_broadcast.mp4" if limit == len(df)
                            else "election_2024_cnn_broadcast_preview.mp4")
    writer = imageio.get_writer(str(out), fps=FPS, codec="libx264", quality=7, macro_block_size=8)
    try:
        intro = np.asarray(title_card("KEY RACE ALERT", f"2024 Sri Lanka Presidential Election · {limit} results"))
        for _ in range(2 * FPS):
            writer.append_data(intro)
        for i in range(limit):
            for g in range(1, grow_frames + 1):
                writer.append_data(np.asarray(render_frame(df, i, g / grow_frames)))
            final = np.asarray(render_frame(df, i, 1.0))
            for _ in range(hold_frames):
                writer.append_data(final)
            if progress:
                progress((i + 1) / limit)
        nat = dl.national_tally(df, limit - 1)
        outro = np.asarray(title_card(f"{nat['counted']} / {TOTAL_RESULTS} REPORTED",
                                      f"Leading: {nat['leader']} {nat['leader_share_pct']:.2f}%  ·  synthetic demo data"))
        for _ in range(3 * FPS):
            writer.append_data(outro)
    finally:
        writer.close()
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--limit", type=int, default=TOTAL_RESULTS, help="number of results (15 = preview)")
    p.add_argument("--seconds-per-result", type=float)
    p.add_argument("--still", type=int, help="write a single PNG frame for result N (1-based) and exit")
    a = p.parse_args()
    if a.still:
        OUT_DIR.mkdir(exist_ok=True)
        path = OUT_DIR / f"frame_{a.still:03d}.png"
        render_frame(dl.load_sequence(), a.still - 1, 1.0).save(path)
        print(path)
        return
    path = render_video(a.limit, seconds_per_result=a.seconds_per_result,
                        progress=lambda f: print(f"\r{int(f * 100)}%", end="", flush=True))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
