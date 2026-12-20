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
from backend.election_meta import (CANDIDATE_CARD, CANDIDATE_COLORS, CANDIDATE_INITIALS,  # noqa: E402
                                   CANDIDATE_TEXT_COLORS, DISTRICTS, TOTAL_RESULTS)

W, H, FPS = 1280, 720, 10
RED, WHITE, INK, MUTED = (204, 0, 0), (255, 255, 255), (17, 17, 17), (150, 152, 156)
PANEL, EDGE, TILE = (34, 35, 39), (85, 88, 95), (52, 54, 59)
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


def color(key: str) -> tuple[int, int, int]:
    return hex_rgb(CANDIDATE_COLORS[key])


def text_color(key: str) -> tuple[int, int, int]:
    return hex_rgb(CANDIDATE_TEXT_COLORS[key])


@lru_cache(maxsize=1)
def background() -> Image.Image:
    """Static layer drawn once: CNN-style grey studio gradient, top bar and dark side/bottom panels."""
    y = np.linspace(0, 1, H)[:, None, None]
    top, bottom = np.array((217, 218, 220)), np.array((120, 122, 127))
    grad = top * (1 - y) + bottom * y
    img = Image.fromarray(np.repeat(grad, W, axis=1).clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 56], fill=RED)
    d.text((20, 8), "ELECTION NIGHT IN SRI LANKA", font=font(26), fill=WHITE)
    d.text((22, 38), "2024 PRESIDENTIAL ELECTION  ·  ELECTION DESK", font=font(11, False), fill=WHITE)
    for box in ([880, 70, 1260, 470], [20, 484, 1260, 708]):
        d.rectangle(box, fill=PANEL, outline=EDGE)
        d.rectangle([box[0], box[1], box[2], box[1] + 4], fill=RED)
    return img


def draw_key_race_alert(d: ImageDraw.ImageDraw, row, grow: float) -> None:
    card = dl.key_race_card(row)
    # header: red KEY RACE ALERT tag + big white title bar
    d.rectangle([20, 70, 860, 150], fill=WHITE)
    d.rectangle([20, 70, 108, 150], fill=RED)
    for i, word in enumerate(("KEY", "RACE", "ALERT")):
        d.text((64, 88 + i * 22), word, font=font(18), fill=WHITE, anchor="mm")
    title = card["title"].upper()
    size = 54 if len(title) <= 16 else 40 if len(title) <= 22 else 30
    d.text((122, 110), title, font=font(size), fill=INK, anchor="lm")
    d.text((848, 90), "RESULT", font=font(13, False), fill=MUTED, anchor="rm")
    d.text((848, 116), f"#{int(row.release_order)}", font=font(24), fill=RED, anchor="rm")
    # race line
    d.rectangle([20, 154, 860, 184], fill=(111, 113, 118))
    d.rectangle([24, 157, 150, 181], fill=WHITE)
    d.text((87, 169), "PRESIDENT", font=font(17), fill=INK, anchor="mm")
    d.text((162, 169), card["subtitle"].upper(), font=font(15), fill=WHITE, anchor="lm")
    # candidate rows
    for i, b in enumerate(card["rows"]):
        k, y0 = b["key"], 189 + i * 54
        first, last, party, tag = CANDIDATE_CARD[k]
        d.rectangle([20, y0, 860, y0 + 48], fill=WHITE)
        d.rectangle([20, y0, 80, y0 + 48], fill=color(k))
        d.text((50, y0 + 20), CANDIDATE_INITIALS[k], font=font(16), fill=text_color(k), anchor="mm")
        if party:
            d.text((50, y0 + 37), party, font=font(10, False), fill=text_color(k), anchor="mm")
        d.text((90, y0 + 3), first, font=font(14, False), fill=INK)
        if tag:
            w = d.textlength(first, font=font(14, False))
            d.rectangle([96 + w, y0 + 4, 96 + w + 78, y0 + 20], fill=RED)
            d.text((100 + w, y0 + 5), tag, font=font(11), fill=WHITE)
        d.text((90, y0 + 19), last, font=font(24), fill=INK)
        if b["ahead"]:
            d.text((688, y0 + 4), f"{int(b['ahead'] * grow):,} AHEAD", font=font(12, False), fill=MUTED, anchor="ra")
        d.text((688, y0 + 45), f"{int(b['votes'] * grow):,}", font=font(28), fill=INK, anchor="rd")
        d.rectangle([700, y0, 860, y0 + 48], fill=color(k))
        d.text((780, y0 + 25), f"{b['pct'] * grow:.1f}%", font=font(32), fill=text_color(k), anchor="mm")
    d.text((22, 474), f"TURNOUT {row.turnout_pct:.1f}%  ·  VALID {int(row.valid_votes):,}  ·  "
                          f"ANNOUNCED {row.announced_at}", font=font(11), fill=INK, anchor="ld")


def render_frame(df, idx: int, grow: float) -> Image.Image:
    img = background().copy()
    d = ImageDraw.Draw(img)
    row = df.iloc[idx]
    nat = dl.national_tally(df, idx)
    draw_key_race_alert(d, row, grow)

    # nationwide panel: X / 182 counter, progress, cumulative bars
    d.text((896, 84), "NATIONWIDE CUMULATIVE", font=font(16), fill=WHITE)
    d.text((896, 108), f"{nat['counted']} / {TOTAL_RESULTS}", font=font(40), fill=WHITE)
    d.text((1244, 140), "RESULTS REPORTED", font=font(11), fill=MUTED, anchor="rd")
    d.rectangle([896, 160, 1244, 166], fill=EDGE)
    d.rectangle([896, 160, 896 + int(348 * nat["counted"] / TOTAL_RESULTS), 166], fill=WHITE)
    max_pct = max(60.0, max(b["pct"] for b in nat["breakdown"]) + 5)
    for i, b in enumerate(nat["breakdown"]):
        y0 = 182 + i * 56
        d.text((896, y0), b["short"], font=font(14), fill=WHITE)
        bw = int(220 * b["pct"] / max_pct)
        d.rectangle([896, y0 + 20, 896 + max(bw, 2), y0 + 44], fill=color(b["key"]))
        d.text((904 + bw, y0 + 32), f"{b['pct']:.2f}%", font=font(14), fill=WHITE, anchor="lm")
        d.text((1244, y0), f"{b['votes']:,}", font=font(12, False), fill=MUTED, anchor="ra")

    # district portal + 22 grid
    dt = dl.district_tally(df, idx, row.district)
    d.text((36, 494), f"DISTRICT PORTAL  ·  {row.district.upper()}  ·  {dt['reported']} / {dt['total']} REPORTED",
           font=font(16), fill=WHITE)
    x0, total = 36, max(dt["valid_votes"], 1)
    for b in dt["breakdown"]:
        w = int(1208 * b["votes"] / total)
        d.rectangle([x0, 518, x0 + w, 542], fill=color(b["key"]))
        if w > 90:
            d.text((x0 + 6, 521), f"{b['short'].split(' ')[0]} {b['pct']:.1f}%", font=font(14), fill=text_color(b["key"]))
        x0 += w
    tallies = {t["district"]: t for t in dl.all_district_tallies(df, idx)}
    tw, th = 104, 72
    for i, name in enumerate(DISTRICTS):
        gx, gy = 36 + (i % 11) * (tw + 6), 552 + (i // 11) * (th + 4)
        t = tallies[name]
        lead = color(t["leader_key"]) if t["leader_key"] else (107, 110, 117)
        active = name == row.district
        d.rectangle([gx, gy, gx + tw, gy + th], fill=TILE, outline=WHITE if active else EDGE, width=3 if active else 1)
        d.rectangle([gx, gy, gx + 7, gy + th], fill=lead)
        d.text((gx + 13, gy + 10), name if len(name) < 12 else name[:11] + ".", font=font(13), fill=WHITE)
        d.text((gx + 13, gy + 38), f"{t['reported']} / {t['total']}", font=font(18), fill=WHITE if active else MUTED)
    return img


def title_card(text: str, sub: str) -> Image.Image:
    img = background().copy()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 280, W, 440], fill=RED)
    d.text((60, 300), text, font=font(52), fill=WHITE)
    d.text((62, 380), sub, font=font(22, False), fill=WHITE)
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
                                      f"Leading: {nat['leader']} {nat['leader_share_pct']:.2f}%  ·  Ada Derana results"))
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
