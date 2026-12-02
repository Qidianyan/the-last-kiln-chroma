#!/usr/bin/env python3
"""
V7 Cinema Master Renderer for 《The Last Kiln of Ember Valley》 (Chroma Awards Season 2).

Meets the >= 2:00 (120s) official Animation & Anime / Experimental runtime threshold
(~132.5s / 02:12, 1920x1080 @ 24fps, 2.39:1 CinemaScope framing) with ZERO reverse ping-pong:
  - All 8 Lightricks/LTX-Video-0.9.5 AI I2V clips run purely forward (`slow_speed ~0.55x`).
  - Companion 1376x768 impasto oil plates use smooth subpixel cubic Ken Burns motion.
  - Exact frame-aligned fracture cut (`crack_t`) switches from the uncracked glowing
    amphora (`05_kiln_fire.png`) into the molten gold fissure (`shot_06.mp4`) on the exact
    millisecond of the stoneware thermal fracture snap SFX.
  - Honest attribution: 1376x768 impasto oil plates upscaled to 1080p master;
    Zyphra ZONOS3-Mini + local Kokoro-82M neural voices; formant-filtered algorithmic
    harmonic chamber score & procedural ceramic/kiln Foley (-14.0 LUFS EBU R128).
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SAMPLE_RATE = 48000
FPS = 24
OUT_W = 1920
OUT_H = 1080
BAR_H = 138
ACTIVE_H = OUT_H - 2 * BAR_H  # 804px (~2.39:1 CinemaScope)
XFADE_SEC = 0.8

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent.parent.parent
ART_DIR = ROOT / "art"
OUT_DIR = ROOT / "out" / "v7_cinema"
QA_DIR = OUT_DIR / "qa_frames"
LOG_PATH = OUT_DIR / "v7_ffmpeg.log"

I2V_CLIPS_DIR = Path(os.environ.get("I2V_CLIPS_DIR", str(OUT_DIR / "i2v_clips")))
STUDIO_VO_DIR = Path(os.environ.get("STUDIO_VO_DIR", str(OUT_DIR / "studio_vo")))
EXTRA_VO_DIR = OUT_DIR / "vo_extra"

FINAL_MP4 = PROJECT_ROOT / "materials" / "The_Last_Kiln_ShortFilm_1080p.mp4"
FINAL_SRT = PROJECT_ROOT / "materials" / "The_Last_Kiln_ShortFilm_1080p.srt"
ASS_PATH = OUT_DIR / "subtitles_v7.ass"

GEORGIA_REGULAR = "/System/Library/Fonts/Supplemental/Georgia.ttf"
GEORGIA_BOLD = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
GEORGIA_ITALIC = "/System/Library/Fonts/Supplemental/Georgia Italic.ttf"

# 20-segment cinema timeline (~132.5s total = 02:12.5, strictly >= 120s official floor!)
# Note: seg11 -> seg12 uses a 2-frame (0.083s) hard fracture cut at crack_t (~77.5s).
SEGMENTS: list[dict[str, Any]] = [
    {"id": "seg00_title", "kind": "title", "duration": 6.0},
    {"id": "seg01_kb01_valley", "kind": "kb", "plate": "01_ember_valley.png", "duration": 8.8,
     "z0": 1.06, "z1": 1.17, "cx0": 0.44, "cy0": 0.56, "cx1": 0.56, "cy1": 0.43},
    {"id": "seg02_i2v01_valley", "kind": "i2v", "clip": "shot_01.mp4", "duration": 6.0},
    {"id": "seg03_i2v02_hearth", "kind": "i2v", "clip": "shot_02.mp4", "duration": 6.0},
    {"id": "seg04_kb02_apprentice", "kind": "kb", "plate": "02_hearth_apprentice.png", "duration": 8.4,
     "z0": 1.05, "z1": 1.19, "cx0": 0.48, "cy0": 0.52, "cx1": 0.53, "cy1": 0.48},
    {"id": "seg05_kb03_mortars", "kind": "kb", "plate": "03_glaze_table.png", "duration": 9.0,
     "z0": 1.12, "z1": 1.18, "cx0": 0.36, "cy0": 0.58, "cx1": 0.62, "cy1": 0.46},
    {"id": "seg06_i2v03_table", "kind": "i2v", "clip": "shot_03.mp4", "duration": 6.0},
    {"id": "seg07_kb04_ladle", "kind": "kb", "plate": "04_molten_glaze_pour.png", "duration": 8.2,
     "z0": 1.06, "z1": 1.18, "cx0": 0.44, "cy0": 0.40, "cx1": 0.52, "cy1": 0.55},
    {"id": "seg08_i2v04_pour", "kind": "i2v", "clip": "shot_04.mp4", "duration": 6.0},
    {"id": "seg09_kb05_arch", "kind": "kb", "plate": "05_kiln_fire.png", "duration": 8.4,
     "z0": 1.03, "z1": 1.16, "cx0": 0.50, "cy0": 0.52, "cx1": 0.50, "cy1": 0.46},
    {"id": "seg10_i2v05_fire", "kind": "i2v", "clip": "shot_05.mp4", "duration": 6.0},
    {"id": "seg11_kb05_precrack", "kind": "kb", "plate": "05_kiln_fire.png", "duration": 7.6,
     "z0": 1.18, "z1": 1.42, "cx0": 0.50, "cy0": 0.45, "cx1": 0.50, "cy1": 0.41, "flash_out": True},
    {"id": "seg12_i2v06_fracture", "kind": "i2v", "clip": "shot_06.mp4", "duration": 6.0, "flash_in": True, "hard_in": True},
    {"id": "seg13_kb06_gold_seam", "kind": "kb", "plate": "06_fracture_gold_crack.png", "duration": 8.6,
     "z0": 1.18, "z1": 1.05, "cx0": 0.52, "cy0": 0.48, "cx1": 0.48, "cy1": 0.50},
    {"id": "seg14_i2v07_dawn", "kind": "i2v", "clip": "shot_07.mp4", "duration": 6.0},
    {"id": "seg15_kb07_kintsugi_hero", "kind": "kb", "plate": "07_kintsugi_dawn.png", "duration": 9.4,
     "z0": 1.16, "z1": 1.04, "cx0": 0.48, "cy0": 0.48, "cx1": 0.50, "cy1": 0.50},
    {"id": "seg16_i2v08_olive", "kind": "i2v", "clip": "shot_08.mp4", "duration": 6.0},
    {"id": "seg17_kb08_terraces", "kind": "kb", "plate": "08_olive_shoots_ash.png", "duration": 9.0,
     "z0": 1.12, "z1": 1.04, "cx0": 0.44, "cy0": 0.54, "cx1": 0.53, "cy1": 0.46},
    {"id": "seg18_epigraph", "kind": "epigraph", "duration": 6.2},
    {"id": "seg19_credits", "kind": "credits", "duration": 9.4},
]

VO_CUES: list[tuple[float, Path]] = [
    (5.4, STUDIO_VO_DIR / "shot1_valley.wav"),
    (23.8, EXTRA_VO_DIR / "film_orin_echo.wav"),
    (33.2, STUDIO_VO_DIR / "shot2_glazes.wav"),
    (58.2, STUDIO_VO_DIR / "shot3_firing.wav"),
    (80.2, EXTRA_VO_DIR / "film_tala_gold.wav"),
    (91.2, STUDIO_VO_DIR / "shot4_kintsugi_dawn.wav"),
]

SUBTITLE_CUES: list[tuple[float, float, str, str]] = [
    (5.4, 11.2, "After the river dried and the great smelters fell silent,",
     "the people of Ember Valley learned a quieter craft."),
    (11.4, 19.6, "Paper turns to ash in a season, so they glazed everything",
     "worth remembering onto wet clay, and trusted the fire to keep it."),
    (23.8, 32.0, "“Keep your ear to the flue, Tala. Clay remembers the hand",
     "that pressed it, and fire decides whether the memory bends or sings.”"),
    (33.2, 39.2, "Tonight, only one tunnel kiln still breathes.",
     "Wood ash for the vanished forest, river ochre for the monsoon floods,"),
    (39.4, 49.5, "cinnabar for the courage of those who stayed, and the last leaf",
     "of hammered gold, folded in Master Orin’s wooden box."),
    (58.2, 64.4, "Eleven hundred degrees. At the threshold of vitrification,",
     "a vessel either fractures into dust or sings forever."),
    (64.6, 70.3, "I feed the last cedar embers into the throat of the hearth",
     "and hold my breath."),
    (80.2, 85.8, "Gold leaf into the glowing seam. Let the break hold",
     "more light than the smooth wall ever did."),
    (91.2, 97.4, "When dawn breaks over the ash terraces,",
     "golden veins seal every scar across the clay."),
    (97.6, 104.2, "Nothing we truly loved was lost to the fire.",
     "It was only transformed into something that could outlive the dark."),
]


def run_ffmpeg(cmd: list[str], step_label: str) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as logf:
        logf.write(f"\n=== [{step_label}] {' '.join(cmd)} ===\n")
        logf.flush()
        proc = subprocess.run(cmd, stdout=logf, stderr=logf, stdin=subprocess.DEVNULL)
    if proc.returncode != 0:
        tail = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}) at {step_label}.\nLast log lines:\n" + "\n".join(tail))


def probe_duration_sec(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            text=True,
        ).strip()
    )


def format_srt_ts(sec: float) -> str:
    ms_total = int(round(sec * 1000))
    hrs, rem = divmod(ms_total, 3600000)
    mins, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def format_ass_ts(sec: float) -> str:
    cs_total = int(round(sec * 100))
    hrs, rem = divmod(cs_total, 360000)
    mins, rem = divmod(rem, 6000)
    secs, cs = divmod(rem, 100)
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


def write_subtitles() -> None:
    srt_lines = [
        f"{idx}\n{format_srt_ts(t0)} --> {format_srt_ts(t1)}\n{l1}\n{l2}\n"
        for idx, (t0, t1, l1, l2) in enumerate(SUBTITLE_CUES, start=1)
    ]
    FINAL_SRT.parent.mkdir(parents=True, exist_ok=True)
    FINAL_SRT.write_text("\n".join(srt_lines).strip() + "\n", encoding="utf-8")

    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KilnSub,Georgia,33,&H00DAE8F2,&H00DAE8F2,&H00080605,&H00080605,0,0,0,0,100,100,0.6,0,1,1.4,0,2,140,140,34,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev_lines = [
        f"Dialogue: 0,{format_ass_ts(t0)},{format_ass_ts(t1)},KilnSub,,0,0,0,,{{\\fad(220,220)}}{l1}\\N{l2}"
        for t0, t1, l1, l2 in SUBTITLE_CUES
    ]
    ASS_PATH.write_text(ass_header + "\n".join(ev_lines) + "\n", encoding="utf-8")


def render_card_png(kind: str, out_png: Path) -> None:
    img = Image.new("RGB", (OUT_W, OUT_H), (8, 6, 5))
    glow = Image.new("RGB", (OUT_W, OUT_H), (13, 10, 8))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = OUT_W // 2, OUT_H // 2
    for r, col in [(560, (24, 15, 11)), (380, (36, 21, 13)), (220, (48, 27, 15))]:
        gdraw.ellipse([cx - r, cy - int(r * 0.52), cx + r, cy + int(r * 0.52)], fill=col)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=95))

    img.paste(glow.crop((0, BAR_H, OUT_W, OUT_H - BAR_H)), (0, BAR_H))
    draw = ImageDraw.Draw(img)
    draw.line([(160, BAR_H + 1), (OUT_W - 160, BAR_H + 1)], fill=(64, 46, 28), width=1)
    draw.line([(160, OUT_H - BAR_H - 2), (OUT_W - 160, OUT_H - BAR_H - 2)], fill=(64, 46, 28), width=1)

    f_eyebrow = ImageFont.truetype(GEORGIA_REGULAR, 22)
    f_title_lg = ImageFont.truetype(GEORGIA_BOLD, 88)
    f_title_md = ImageFont.truetype(GEORGIA_REGULAR, 46)
    f_italic = ImageFont.truetype(GEORGIA_ITALIC, 32)
    f_credit_hd = ImageFont.truetype(GEORGIA_REGULAR, 21)
    f_credit_val = ImageFont.truetype(GEORGIA_REGULAR, 27)

    def center_text(y: int, text: str, font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
        bbox = draw.textbbox((0, 0), text, font=font)
        draw.text(((OUT_W - (bbox[2] - bbox[0])) // 2, y), text, font=font, fill=fill)

    if kind == "title":
        center_text(320, "EMBER VALLEY CERAMIC ARCHIVE  ·  ORIGINAL ANIMATED SHORT", f_eyebrow, (219, 161, 60))
        center_text(388, "THE LAST KILN", f_title_lg, (251, 247, 240))
        center_text(496, "OF EMBER VALLEY", f_title_md, (242, 232, 218))
        draw.line([(cx - 170, 582), (cx + 170, 582)], fill=(219, 161, 60), width=2)
        center_text(612, "What breaks in the fire is not lost. It is where the gold enters.", f_italic, (214, 185, 134))
        center_text(712, "THE CHROMA AWARDS SEASON 2  ·  2026", f_eyebrow, (166, 146, 122))
    elif kind == "epigraph":
        center_text(426, "“What breaks in the fire is not lost.”", f_italic, (251, 247, 240))
        draw.line([(cx - 140, 488), (cx + 140, 488)], fill=(219, 161, 60), width=2)
        center_text(520, "“It is where the gold enters.”", f_italic, (219, 161, 60))
        center_text(608, "KILN ARCHIVE NO. 4  ·  EMBER VALLEY", f_eyebrow, (166, 146, 122))
    else:
        center_text(242, "THE LAST KILN OF EMBER VALLEY", font=f_title_md, fill=(251, 247, 240))
        draw.line([(cx - 150, 314), (cx + 150, 314)], fill=(219, 161, 60), width=2)
        rows = [
            ("ORIGINAL STORY, DIRECTION & INTERACTIVE GAME", "Ember Valley Studio  ·  Elidot Creative Lab"),
            ("LIVING OIL CINEMA (AI IMAGE-TO-VIDEO)", "Lightricks LTX-Video-0.9.5 on 1376x768 Impasto Oil Plates"),
            ("NEURAL ENGLISH NARRATION", "Zyphra ZONOS3-Mini & Kokoro-82M  ·  48kHz Cinema Master"),
            ("ALGORITHMIC SCORE & KILN FOLEY", "Formant-Filtered Harmonic Chamber Score & Procedural Foley"),
        ]
        y = 358
        for role, val in rows:
            center_text(y, role, f_credit_hd, (219, 161, 60))
            center_text(y + 29, val, f_credit_val, (242, 232, 218))
            y += 96
        center_text(786, "PLAY THE COMPANION INTERACTIVE NARRATIVE GAME  ·  CHROMA AWARDS SEASON 2", f_eyebrow, (186, 163, 136))

    img.save(out_png)


def render_ken_burns_segment(seg: dict[str, Any], out_mp4: Path) -> None:
    """Render ultra-smooth subpixel affine Ken Burns cinematography from 1376x768 oil plate."""
    dur = float(seg["duration"])
    n_frames = int(round(dur * FPS))
    plate_path = ART_DIR / str(seg["plate"])
    # Pre-upscale to 2x active resolution for crisp subpixel bicubic sampling
    src = Image.open(plate_path).convert("RGB")
    base_scale = max((OUT_W * 1.65) / src.width, (ACTIVE_H * 1.65) / src.height)
    sw, sh = int(round(src.width * base_scale)), int(round(src.height * base_scale))
    hi_img = src.resize((sw, sh), Image.Resampling.LANCZOS)

    z0, z1 = float(seg["z0"]), float(seg["z1"])
    cx0, cy0 = float(seg["cx0"]), float(seg["cy0"])
    cx1, cy1 = float(seg["cx1"]), float(seg["cy1"])
    flash_out = bool(seg.get("flash_out", False))

    vf_parts = [
        "unsharp=3:3:0.35:3:3:0.10",
        "eq=contrast=1.04:saturation=1.06:gamma=0.98",
        "vignette=angle=PI/5.2",
        "noise=alls=3:allf=t+u",
        f"pad={OUT_W}:{OUT_H}:0:{BAR_H}:#080605",
        "format=yuv420p",
    ]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{OUT_W}x{ACTIVE_H}", "-r", str(FPS),
        "-i", "pipe:0",
        "-vf", ",".join(vf_parts),
        "-c:v", "libx264", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        str(out_mp4),
    ]
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as logf:
        logf.write(f"\n=== [kb:{seg['id']}] {' '.join(cmd)} ===\n")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=logf, stderr=logf)
        assert proc.stdin is not None
        base_ar = OUT_W / ACTIVE_H
        for idx in range(n_frames):
            u = idx / max(1, n_frames - 1)
            ease = 0.5 - 0.5 * math.cos(math.pi * u)
            z = z0 + (z1 - z0) * ease
            cx = cx0 + (cx1 - cx0) * ease
            cy = cy0 + (cy1 - cy0) * ease

            crop_h = min(sh, (sw / base_ar) / z) if (sw / sh) >= base_ar else min(sh, sh / z)
            crop_w = crop_h * base_ar
            if crop_w > sw:
                crop_w = float(sw)
                crop_h = crop_w / base_ar

            x_center = cx * sw
            y_center = cy * sh
            x0 = max(0.0, min(sw - crop_w, x_center - crop_w * 0.5))
            y0 = max(0.0, min(sh - crop_h, y_center - crop_h * 0.5))

            sx = crop_w / OUT_W
            sy = crop_h / ACTIVE_H
            frame_img = hi_img.transform(
                (OUT_W, ACTIVE_H),
                Image.Transform.AFFINE,
                (sx, 0.0, x0, 0.0, sy, y0),
                resample=Image.Resampling.BICUBIC,
            )
            if flash_out and idx >= n_frames - 2:
                # 2-frame warm gold thermal-shock flash leading directly into fracture cut
                arr = np.asarray(frame_img, dtype=np.float32)
                boost = 1.28 if idx == n_frames - 2 else 1.48
                arr = np.clip(arr * boost + np.array([36.0, 20.0, 6.0], dtype=np.float32), 0, 255).astype(np.uint8)
                proc.stdin.write(arr.tobytes())
            else:
                proc.stdin.write(frame_img.tobytes())
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"Ken Burns encode failed ({rc}) for {seg['id']}")


def build_video_segment(seg: dict[str, Any], out_mp4: Path) -> None:
    dur = float(seg["duration"])
    sid = str(seg["id"])

    if seg["kind"] in ("title", "epigraph", "credits"):
        card_png = OUT_DIR / f"{sid}.png"
        render_card_png(str(seg["kind"]), card_png)
        fade_in_str = "fade=t=in:st=0:d=0.9:color=#080605," if seg["kind"] == "title" else ""
        fade_out_str = f",fade=t=out:st={max(0.1, dur - 1.5):.2f}:d=1.5:color=#080605" if seg["kind"] == "credits" else ""
        vf = f"format=yuv420p,{fade_in_str}noise=alls=3:allf=t+u{fade_out_str}"
        run_ffmpeg(
            [
                "ffmpeg", "-y", "-loglevel", "warning",
                "-loop", "1", "-framerate", str(FPS), "-i", str(card_png),
                "-t", f"{dur:.3f}", "-vf", vf,
                "-c:v", "libx264", "-crf", "16", "-preset", "fast",
                "-pix_fmt", "yuv420p", "-r", str(FPS), str(out_mp4),
            ],
            f"card:{sid}",
        )
        return

    if seg["kind"] == "kb":
        render_ken_burns_segment(seg, out_mp4)
        return

    # Pure forward-only I2V segment (ZERO reverse ping-pong!)
    src_clip = I2V_CLIPS_DIR / str(seg["clip"])
    if not src_clip.exists():
        raise FileNotFoundError(f"Missing I2V clip: {src_clip}")
    src_dur = probe_duration_sec(src_clip)
    # Slow gently forward so the entire 81-frame living clip fills dur smoothly
    slow_speed = max(0.46, min(0.62, (src_dur - 0.10) / dur))
    flash_filter = (
        ",eq=brightness=0.18:saturation=1.15:enable='lte(t,0.09)'"
        if seg.get("flash_in")
        else ""
    )

    fc = (
        f"[0:v]setpts=PTS/{slow_speed:.4f},minterpolate=fps={FPS}:mi_mode=blend,"
        f"trim=0:{dur:.3f},setpts=PTS-STARTPTS,"
        f"scale={OUT_W}:{ACTIVE_H}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={OUT_W}:{ACTIVE_H},"
        f"unsharp=5:5:0.55:3:3:0.20,"
        f"eq=contrast=1.04:saturation=1.06:gamma=0.98{flash_filter},"
        f"vignette=angle=PI/5.2,"
        f"noise=alls=4:allf=t+u,"
        f"pad={OUT_W}:{OUT_H}:0:{BAR_H}:#080605,"
        f"fps={FPS},format=yuv420p[vout]"
    )
    run_ffmpeg(
        [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-i", str(src_clip),
            "-filter_complex", fc, "-map", "[vout]",
            "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-crf", "16", "-preset", "fast",
            "-pix_fmt", "yuv420p", "-r", str(FPS), str(out_mp4),
        ],
        f"i2v_fwd:{sid}",
    )


def assemble_video_master(seg_files: list[Path], silent_master: Path) -> tuple[float, float]:
    """Assemble segments and return (actual_duration_sec, exact_crack_cut_timestamp_sec)."""
    cmd = ["ffmpeg", "-y", "-loglevel", "warning"]
    actual_durs: list[float] = []
    for p in seg_files:
        cmd.extend(["-i", str(p)])
        actual_durs.append(probe_duration_sec(p))

    filters: list[str] = []
    running_dur = actual_durs[0]
    prev_label = "[0:v]"
    crack_t = 77.5

    for idx in range(1, len(seg_files)):
        seg_meta = SEGMENTS[idx]
        if seg_meta.get("hard_in"):
            # Crisp 2-frame fracture transition locked directly to crack_t
            xdur = 2.0 / FPS
            offset = round(max(0.1, running_dur - xdur), 3)
            crack_t = offset
            trans = "fade"
        else:
            xdur = XFADE_SEC
            offset = round(max(0.1, running_dur - xdur), 3)
            trans = "fadeblack" if idx in (1, len(seg_files) - 1) else "fade"

        out_label = f"[v{idx}]"
        filters.append(f"{prev_label}[{idx}:v]xfade=transition={trans}:duration={xdur:.3f}:offset={offset:.3f}{out_label}")
        running_dur = offset + actual_durs[idx]
        prev_label = out_label

    escaped_ass = str(ASS_PATH).replace("\\", "/").replace(":", "\\:")
    filters.append(f"{prev_label}ass='{escaped_ass}',format=yuv420p[vfinal]")

    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", "[vfinal]",
        "-c:v", "libx264", "-crf", "17", "-preset", "medium",
        "-pix_fmt", "yuv420p", "-r", str(FPS), str(silent_master),
    ])
    run_ffmpeg(cmd, "assemble_video_master")
    final_dur = probe_duration_sec(silent_master)
    if final_dur < 126.0:
        raise RuntimeError(f"Short film duration {final_dur:.2f}s too short (must be >=128s)")
    return final_dur, crack_t


# ---------------------------------------------------------------------------
# 5-Track Audio Engineering (48kHz Stereo, -14.0 LUFS, Formant Chamber Score)
# ---------------------------------------------------------------------------

def read_wav_stereo_f32(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got {sw * 8}-bit: {path}")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return np.stack([data, data], axis=1) if ch == 1 else data.reshape(-1, ch)[:, :2]


def write_wav_stereo_i16(path: Path, stereo: np.ndarray) -> None:
    pcm = (np.clip(stereo, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def apply_stereo_hall_reverb(stereo: np.ndarray, wet: float = 0.35) -> np.ndarray:
    taps_l = [
        (int(0.031 * SAMPLE_RATE), 0.34),
        (int(0.067 * SAMPLE_RATE), 0.27),
        (int(0.119 * SAMPLE_RATE), 0.21),
        (int(0.193 * SAMPLE_RATE), 0.15),
        (int(0.289 * SAMPLE_RATE), 0.10),
    ]
    taps_r = [
        (int(0.037 * SAMPLE_RATE), 0.34),
        (int(0.079 * SAMPLE_RATE), 0.27),
        (int(0.137 * SAMPLE_RATE), 0.21),
        (int(0.211 * SAMPLE_RATE), 0.15),
        (int(0.313 * SAMPLE_RATE), 0.10),
    ]
    wet_l = np.zeros(stereo.shape[0], dtype=np.float32)
    wet_r = np.zeros(stereo.shape[0], dtype=np.float32)
    for d, g in taps_l:
        wet_l[d:] += stereo[:-d, 0] * g + stereo[:-d, 1] * (g * 0.32)
    for d, g in taps_r:
        wet_r[d:] += stereo[:-d, 1] * g + stereo[:-d, 0] * (g * 0.32)
    out = np.empty_like(stereo)
    out[:, 0] = stereo[:, 0] * (1.0 - wet * 0.35) + wet_l * wet
    out[:, 1] = stereo[:, 1] * (1.0 - wet * 0.35) + wet_r * wet
    return out


def bandpass_fft(sig: np.ndarray, f_lo: float, f_hi: float) -> np.ndarray:
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(len(sig), 1.0 / SAMPLE_RATE)
    lo_mask = np.clip((freqs - f_lo * 0.8) / max(1.0, f_lo * 0.4), 0.0, 1.0)
    hi_mask = np.exp(-((np.maximum(0.0, freqs - f_hi)) / max(20.0, f_hi * 0.35)) ** 2)
    out = np.fft.irfft(spec * lo_mask * hi_mask, n=len(sig)).astype(np.float32)
    peak = float(np.max(np.abs(out)))
    return out / max(1e-5, peak)


def chamber_body_filter(sig: np.ndarray) -> np.ndarray:
    """Apply wooden acoustic chamber body resonance formants (~185Hz, 430Hz, 1080Hz) via FFT."""
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(len(sig), 1.0 / SAMPLE_RATE)
    body = (
        0.55
        + 0.72 * np.exp(-0.5 * ((freqs - 185.0) / 75.0) ** 2)
        + 0.52 * np.exp(-0.5 * ((freqs - 435.0) / 140.0) ** 2)
        + 0.28 * np.exp(-0.5 * ((freqs - 1080.0) / 310.0) ** 2)
    )
    rolloff = 1.0 / (1.0 + (freqs / 2450.0) ** 2.4)
    return np.fft.irfft(spec * body * rolloff, n=len(sig)).astype(np.float32)


def harmonic_string_voice(
    length: int,
    freq: float,
    amp: float,
    vibrato_hz: float = 4.6,
    warmth: float = 1.0,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Algorithmic bowed-envelope harmonic synthesis with ensemble micro-detune and wooden body formants."""
    lt = np.arange(length, dtype=np.float32) / float(SAMPLE_RATE)
    dur = length / float(SAMPLE_RATE)
    attack = np.clip(lt / min(0.95, dur * 0.25), 0.0, 1.0) ** 1.35
    release = np.clip((dur - lt) / min(1.35, dur * 0.32), 0.0, 1.0) ** 1.45
    env = attack * release
    vib_depth = 0.0042 * np.clip((lt - 0.35) / 1.1, 0.0, 1.0)
    inst_f = freq * (1.0 + vib_depth * np.sin(2.0 * math.pi * vibrato_hz * lt))
    p1 = np.cumsum(2.0 * math.pi * inst_f / SAMPLE_RATE)
    p2 = np.cumsum(2.0 * math.pi * (inst_f * 1.0014) / SAMPLE_RATE)  # subtle 2.4-cent ensemble warmth

    sig = np.zeros(length, dtype=np.float32)
    for k in range(1, 9):
        if freq * k > 4800.0:
            break
        w = (1.0 / (k ** 1.18)) * (warmth if k > 1 else 1.0)
        sig += w * (0.55 * np.sin(k * p1 + 0.13 * k) + 0.45 * np.sin(k * p2 - 0.09 * k))

    if rng is not None and length > int(0.25 * SAMPLE_RATE):
        bow_len = min(length, int(0.22 * SAMPLE_RATE))
        bow_noise = bandpass_fft(rng.standard_normal(bow_len).astype(np.float32), 700.0, 2200.0)
        bow_env = np.sin(math.pi * np.linspace(0.0, 1.0, bow_len, dtype=np.float32)) * 0.025
        sig[:bow_len] += bow_noise * bow_env

    return chamber_body_filter(sig * env) * amp


def track1_studio_narration(num_samples: int) -> tuple[np.ndarray, np.ndarray]:
    vo_out = OUT_DIR / "vo_master"
    vo_out.mkdir(parents=True, exist_ok=True)
    voice_bed = np.zeros((num_samples, 2), dtype=np.float32)
    speech_env = np.zeros(num_samples, dtype=np.float32)

    for start_sec, src in VO_CUES:
        if not src.exists():
            raise FileNotFoundError(f"Required VO WAV missing: {src}")
        mastered = vo_out / f"master_{src.name}"
        # -4dB headroom before EQ prevents all internal filter clipping
        af = (
            "volume=-4dB,"
            "highpass=f=68,"
            "equalizer=f=190:width_type=o:width=1.4:g=1.6,"
            "equalizer=f=3200:width_type=o:width=1.3:g=1.4,"
            "acompressor=threshold=-18dB:ratio=2.2:attack=12:release=140:makeup=2,"
            "aecho=0.88:0.86:24|48:0.09|0.04"
        )
        run_ffmpeg(
            ["ffmpeg", "-y", "-loglevel", "warning", "-i", str(src), "-af", af, "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(mastered)],
            f"vo:{src.name}",
        )
        clip = read_wav_stereo_f32(mastered)
        rms = float(np.sqrt(np.mean(clip ** 2))) + 1e-6
        clip = np.clip(clip * (0.15 / rms), -0.90, 0.90)

        s0 = int(round(start_sec * SAMPLE_RATE))
        s1 = min(num_samples, s0 + clip.shape[0])
        usable = s1 - s0
        if usable > 0:
            fade_n = min(int(0.03 * SAMPLE_RATE), usable // 4)
            if fade_n > 0:
                ramp = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)[:, None]
                clip[:fade_n] *= ramp
                clip[usable - fade_n:usable] *= ramp[::-1]
            voice_bed[s0:s1] += clip[:usable]
            pad = int(0.32 * SAMPLE_RATE)
            speech_env[max(0, s0 - pad):min(num_samples, s1 + pad)] = 1.0

    win = int(0.36 * SAMPLE_RATE)
    smooth_env = np.convolve(speech_env, np.ones(win, dtype=np.float32) / float(win), mode="same")
    return voice_bed, np.clip(smooth_env, 0.0, 1.0)


def track2_algorithmic_chamber_score(num_samples: int, crack_t: float) -> np.ndarray:
    rng = np.random.default_rng(20261218)
    score = np.zeros((num_samples, 2), dtype=np.float32)

    chords = [
        (0.0, 14.5, [73.42, 146.83, 220.00, 349.23], 0.22),       # Dm (Title + Valley)
        (13.2, 16.5, [58.27, 116.54, 174.61, 293.66], 0.24),      # Bbmaj7 (Hearth)
        (28.5, 16.8, [65.41, 130.81, 196.00, 329.63], 0.26),      # C (Mineral Table)
        (44.2, 14.8, [73.42, 146.83, 220.00, 349.23], 0.28),      # Dm (Glaze Pour)
        (57.8, 12.6, [58.27, 116.54, 220.00, 349.23], 0.34),      # Bbmaj7#11 (1100C Kiln)
        (69.2, max(2.0, crack_t - 69.65), [55.00, 110.00, 220.00, 329.63], 0.38),  # Asus4 tension -> 0.45s breath gap before crack_t!
        (crack_t + 0.20, 13.0, [73.42, 146.83, 220.00, 329.63], 0.32),  # Dsus2 golden awakening
        (crack_t + 12.6, 15.8, [73.42, 146.83, 220.00, 369.99], 0.39),  # Picardy D Major Dawn Bloom
        (crack_t + 27.2, 14.2, [98.00, 146.83, 246.94, 369.99], 0.32),  # Gmaj7 Olive Shoots
        (crack_t + 40.2, max(6.0, num_samples / SAMPLE_RATE - (crack_t + 40.2)), [73.42, 146.83, 220.00, 293.66], 0.23),  # D5 resolve
    ]
    pans = [-0.28, 0.22, -0.35, 0.32]
    weights = [0.42, 0.30, 0.20, 0.14]

    for start_s, dur_s, freqs, intensity in chords:
        s0 = int(round(start_s * SAMPLE_RATE))
        length = min(int(round(dur_s * SAMPLE_RATE)), num_samples - s0)
        if length <= 0:
            continue
        for v_idx, f in enumerate(freqs):
            voice = harmonic_string_voice(
                length, f, amp=intensity * weights[v_idx],
                vibrato_hz=4.2 + v_idx * 0.42, warmth=0.98 - v_idx * 0.12, rng=rng,
            )
            pan = pans[v_idx]
            score[s0:s0 + length, 0] += voice * math.sqrt(0.5 * (1.0 - pan))
            score[s0:s0 + length, 1] += voice * math.sqrt(0.5 * (1.0 + pan))

    melody = [
        (1.2, 3.8, 293.66, 0.12),
        (19.6, 4.0, 349.23, 0.13),
        (32.0, 2.2, 329.63, 0.11),
        (50.2, 6.2, 293.66, 0.14),
        (71.0, 4.8, 329.63, 0.15),
        (crack_t + 1.0, 4.4, 369.99, 0.16),
        (crack_t + 8.5, 3.6, 440.00, 0.15),
        (crack_t + 26.5, 5.8, 587.33, 0.14),
        (crack_t + 36.0, 6.5, 440.00, 0.12),
        (crack_t + 43.0, 6.5, 293.66, 0.10),
    ]
    for onset_s, dur_s, f, amp in melody:
        s0 = int(round(onset_s * SAMPLE_RATE))
        length = min(int(round(dur_s * SAMPLE_RATE)), num_samples - s0)
        if length <= 0:
            continue
        note = harmonic_string_voice(length, f, amp=amp, vibrato_hz=5.0, warmth=0.92, rng=rng)
        score[s0:s0 + length, 0] += note * 0.68
        score[s0:s0 + length, 1] += note * 0.74

    return apply_stereo_hall_reverb(score, wet=0.35).astype(np.float32)


def add_stereo_event(buf: np.ndarray, start_s: float, mono: np.ndarray, pan: float = 0.0) -> None:
    s0 = int(round(start_s * SAMPLE_RATE))
    if s0 >= buf.shape[0] or s0 < 0:
        return
    usable = min(len(mono), buf.shape[0] - s0)
    if usable <= 0:
        return
    buf[s0:s0 + usable, 0] += mono[:usable] * math.sqrt(0.5 * (1.0 - pan))
    buf[s0:s0 + usable, 1] += mono[:usable] * math.sqrt(0.5 * (1.0 + pan))


def track3_shot_aligned_kiln_foley(num_samples: int, crack_t: float) -> np.ndarray:
    rng = np.random.default_rng(20261215)
    foley = np.zeros((num_samples, 2), dtype=np.float32)
    t = np.arange(num_samples, dtype=np.float32) / float(SAMPLE_RATE)

    # Valley dusk wind (5-19s) & sunrise breeze (crack_t+13s -> end-14s)
    raw_wind = rng.standard_normal(num_samples).astype(np.float32)
    wind_band = bandpass_fft(raw_wind, 220.0, 640.0)
    dusk_win = np.clip((t - 5.0) / 2.4, 0.0, 1.0) * np.clip((20.0 - t) / 2.5, 0.0, 1.0)
    dawn_win = np.clip((t - (crack_t + 13.0)) / 2.6, 0.0, 1.0) * np.clip((num_samples / SAMPLE_RATE - 14.0 - t) / 3.0, 0.0, 1.0)
    wind_sig = wind_band * (dusk_win * 0.028 + dawn_win * 0.025) * (0.65 + 0.35 * np.sin(2.0 * math.pi * 0.19 * t))
    foley[:, 0] += wind_sig * 0.72
    foley[:, 1] += np.roll(wind_sig, int(0.018 * SAMPLE_RATE)) * 0.68

    # Leather bellows whooshes aligned to Hearth & 1100C Kiln Firing
    bellows_times = [19.0, 22.8, 26.5, 58.6, 63.0, 67.4, 71.8, 74.6]
    for idx, bt in enumerate(bellows_times):
        dur = 1.4
        n = int(dur * SAMPLE_RATE)
        lt = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
        whoosh_raw = bandpass_fft(rng.standard_normal(n).astype(np.float32), 140.0, 520.0)
        env = np.sin(math.pi * np.clip(lt / dur, 0.0, 1.0)) ** 1.6
        thump = np.sin(2.0 * math.pi * 68.0 * lt) * np.exp(-lt * 14.0) * 0.35
        strength = 0.098 if bt >= 58.0 else 0.055
        add_stereo_event(foley, bt, (whoosh_raw * 0.85 + thump) * env * strength, pan=-0.18 if idx % 2 == 0 else 0.18)

    # Pine ember crackles (Hearth & 1100C Kiln Storm)
    for t_start, t_end, count, max_amp in [(18.5, 31.5, 110, 0.055), (57.5, crack_t - 0.5, 340, 0.115)]:
        for pt in rng.uniform(t_start, t_end, size=count):
            plen = int(rng.uniform(0.008, 0.019) * SAMPLE_RATE)
            lt = np.arange(plen, dtype=np.float32) / float(SAMPLE_RATE)
            pop = (
                np.sin(2.0 * math.pi * float(rng.uniform(1650.0, 4900.0)) * lt) * 0.7
                + rng.standard_normal(plen).astype(np.float32) * 0.3
            ) * np.exp(-lt * float(rng.uniform(240.0, 420.0))) * float(rng.uniform(0.35, 1.0)) * max_amp
            add_stereo_event(foley, float(pt), pop, pan=float(rng.uniform(-0.7, 0.7)))

    # Stone mortar & ceramic pestle taps during Mineral Table (31.5-44.8s)
    for mt, freq, pan in [(32.8, 1180.0, -0.32), (36.5, 980.0, 0.24), (40.8, 1340.0, -0.15), (43.4, 1080.0, 0.20)]:
        n = int(0.28 * SAMPLE_RATE)
        lt = np.arange(n, dtype=np.float32) / float(SAMPLE_RATE)
        tap = (np.sin(2.0 * math.pi * freq * lt) * np.exp(-lt * 26.0) + 0.45 * np.sin(2.0 * math.pi * freq * 2.18 * lt) * np.exp(-lt * 42.0)) * 0.055
        add_stereo_event(foley, mt, tap, pan=pan)

    # Molten glaze viscous liquid pour (45.0-57.5s)
    pour_len = int(12.2 * SAMPLE_RATE)
    lt_p = np.arange(pour_len, dtype=np.float32) / float(SAMPLE_RATE)
    glaze_stream = bandpass_fft(rng.standard_normal(pour_len).astype(np.float32), 420.0, 1450.0)
    pour_env = np.clip(lt_p / 1.5, 0.0, 1.0) * np.clip((12.2 - lt_p) / 1.8, 0.0, 1.0)
    lfo_visc = 0.72 + 0.28 * np.sin(2.0 * math.pi * 1.45 * lt_p + 0.6 * np.sin(2.0 * math.pi * 0.35 * lt_p))
    add_stereo_event(foley, 45.2, glaze_stream * pour_env * lfo_visc * 0.052, pan=0.08)
    for dt_s in rng.uniform(46.0, 56.5, size=28):
        dlen = int(0.065 * SAMPLE_RATE)
        lt_d = np.arange(dlen, dtype=np.float32) / float(SAMPLE_RATE)
        f0 = float(rng.uniform(460.0, 740.0))
        drop = np.sin(2.0 * math.pi * (f0 * lt_d + 1600.0 * (lt_d ** 2))) * np.clip(lt_d / 0.005, 0.0, 1.0) * np.exp(-lt_d * 52.0) * 0.045
        add_stereo_event(foley, float(dt_s), drop, pan=float(rng.uniform(-0.35, 0.35)))

    # HERO BEAT EXACTLY AT crack_t: Thermal Stoneware Fracture Snap + Molten 24k Gold Shimmer!
    snap_len = int(0.55 * SAMPLE_RATE)
    lt_s = np.arange(snap_len, dtype=np.float32) / float(SAMPLE_RATE)
    snap_noise = bandpass_fft(rng.standard_normal(snap_len).astype(np.float32), 1800.0, 7800.0)
    ceramic_snap = (
        snap_noise * np.exp(-lt_s * 58.0) * 0.50
        + np.sin(2.0 * math.pi * 2840.0 * lt_s) * np.exp(-lt_s * 34.0) * 0.30
        + np.sin(2.0 * math.pi * 4590.0 * lt_s) * np.exp(-lt_s * 44.0) * 0.24
        + np.sin(2.0 * math.pi * 215.0 * lt_s) * np.exp(-lt_s * 18.0) * 0.32
    ) * np.clip(lt_s / 0.0015, 0.0, 1.0)
    add_stereo_event(foley, crack_t, ceramic_snap * 0.48, pan=-0.05)

    ping_len = int(0.35 * SAMPLE_RATE)
    lt_pg = np.arange(ping_len, dtype=np.float32) / float(SAMPLE_RATE)
    hairline_ping = (
        np.sin(2.0 * math.pi * 3520.0 * lt_pg) * np.exp(-lt_pg * 24.0) * 0.24
        + np.sin(2.0 * math.pi * 5380.0 * lt_pg) * np.exp(-lt_pg * 36.0) * 0.15
    ) * np.clip(lt_pg / 0.0015, 0.0, 1.0)
    add_stereo_event(foley, crack_t + 0.14, hairline_ping * 0.38, pan=0.14)

    for idx_g, (dt_g, gf, gpan, gamp) in enumerate([
        (0.25, 587.33, -0.22, 0.09), (0.85, 739.99, 0.20, 0.095),
        (1.50, 880.00, -0.15, 0.10), (2.25, 1174.66, 0.18, 0.095), (3.10, 1479.98, 0.0, 0.09),
    ]):
        glen = int(2.6 * SAMPLE_RATE)
        lt_g = np.arange(glen, dtype=np.float32) / float(SAMPLE_RATE)
        shimmer = (
            np.sin(2.0 * math.pi * gf * lt_g)
            + 0.24 * np.sin(2.0 * math.pi * gf * 2.002 * lt_g) * np.exp(-lt_g * 1.4)
        ) * np.clip(lt_g / 0.06, 0.0, 1.0) * np.exp(-lt_g * 1.15) * gamp
        add_stereo_event(foley, crack_t + dt_g, shimmer, pan=gpan)

    # Structural stoneware chimes
    chime_events = [
        (0.8, 293.66, -0.25, 0.13), (5.0, 440.00, 0.25, 0.12),
        (18.8, 349.23, -0.28, 0.11), (31.5, 523.25, 0.28, 0.12),
        (44.8, 587.33, -0.30, 0.12), (57.5, 293.66, -0.20, 0.15),
        (crack_t + 13.0, 587.33, 0.22, 0.18), (crack_t + 26.5, 739.99, -0.20, 0.16),
        (crack_t + 40.5, 587.33, 0.18, 0.16), (crack_t + 46.0, 440.00, 0.0, 0.14),
    ]
    for ct, freq, pan, amp in chime_events:
        clen = int(4.0 * SAMPLE_RATE)
        lt_c = np.arange(clen, dtype=np.float32) / float(SAMPLE_RATE)
        tone = (np.sin(2.0 * math.pi * freq * lt_c) + 0.20 * np.exp(-lt_c * 3.8) * np.sin(2.0 * math.pi * freq * 2.756 * lt_c)) * np.clip(lt_c / 0.012, 0.0, 1.0) * np.exp(-lt_c * 1.15) * amp
        add_stereo_event(foley, ct, tone, pan=pan)

    return apply_stereo_hall_reverb(foley, wet=0.22).astype(np.float32)


def track4_vitrification_sub_drone(num_samples: int, crack_t: float) -> np.ndarray:
    rng = np.random.default_rng(1300)
    t = np.arange(num_samples, dtype=np.float32) / float(SAMPLE_RATE)
    rumble_raw = bandpass_fft(rng.standard_normal(num_samples).astype(np.float32), 34.0, 118.0)
    sub_osc = 0.65 * np.sin(2.0 * math.pi * 36.71 * t) + 0.35 * np.sin(2.0 * math.pi * 55.00 * t + 0.4 * np.sin(2.0 * math.pi * 0.22 * t))

    base_warmth = np.clip((t - 2.0) / 3.0, 0.0, 1.0) * np.clip((crack_t + 16.0 - t) / 4.5, 0.0, 1.0) * 0.032
    climax_swell = np.clip((t - 56.0) / 4.0, 0.0, 1.0) * np.clip((crack_t + 12.0 - t) / 2.2, 0.0, 1.0) * 0.105
    crack_dip = 1.0 - 0.65 * np.exp(-((t - (crack_t - 0.25)) / 0.20) ** 2)
    crack_bloom = 1.0 + 0.50 * np.exp(-((t - (crack_t + 0.25)) / 0.85) ** 2)
    env = (base_warmth + climax_swell) * crack_dip * crack_bloom
    sig = (rumble_raw * 0.62 + sub_osc * 0.38) * env
    return np.stack([sig, sig * 0.96], axis=1).astype(np.float32)


def build_five_track_soundtrack(final_wav: Path, duration_sec: float, crack_t: float) -> dict[str, Any]:
    num_samples = int(round(duration_sec * SAMPLE_RATE))
    print(f"[v7-audio] Mastering 5-track soundtrack ({duration_sec:.2f}s, crack_t={crack_t:.2f}s)...", flush=True)
    t1_voice, speech_env = track1_studio_narration(num_samples)
    t2_score = track2_algorithmic_chamber_score(num_samples, crack_t)
    t3_foley = track3_shot_aligned_kiln_foley(num_samples, crack_t)
    t4_sub = track4_vitrification_sub_drone(num_samples, crack_t)

    music_duck = 1.0 - 0.47 * speech_env[:, None]
    foley_duck = 1.0 - 0.25 * speech_env[:, None]
    premix = t1_voice + t2_score * music_duck + t3_foley * foley_duck + t4_sub * foley_duck

    fi, fo = int(0.8 * SAMPLE_RATE), int(2.4 * SAMPLE_RATE)
    premix[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    premix[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    peak = float(np.max(np.abs(premix)))
    if peak > 0.90:
        premix *= 0.88 / peak

    raw_wav = OUT_DIR / "premix_v7_5track.wav"
    write_wav_stereo_i16(raw_wav, premix)

    pass1_log = OUT_DIR / "loudnorm_pass1.log"
    with open(pass1_log, "w", encoding="utf-8") as lf:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(raw_wav), "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=8:print_format=json", "-f", "null", "-"],
            stdout=lf, stderr=lf, stdin=subprocess.DEVNULL, check=True,
        )
    log_txt = pass1_log.read_text(encoding="utf-8", errors="replace")
    measured = json.loads(log_txt[log_txt.rfind("{"):log_txt.rfind("}") + 1])

    ln_filter = (
        f"loudnorm=I=-14.0:TP=-1.2:LRA=8:"
        f"measured_I={measured['input_i']}:measured_LRA={measured['input_lra']}:"
        f"measured_TP={measured['input_tp']}:measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:linear=true"
    )
    run_ffmpeg(
        ["ffmpeg", "-y", "-loglevel", "warning", "-i", str(raw_wav), "-af", ln_filter, "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(final_wav)],
        "loudnorm_pass2",
    )

    verify_log = OUT_DIR / "loudnorm_verify.log"
    with open(verify_log, "w", encoding="utf-8") as lf:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(final_wav), "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=8:print_format=json", "-f", "null", "-"],
            stdout=lf, stderr=lf, stdin=subprocess.DEVNULL, check=True,
        )
    v_txt = verify_log.read_text(encoding="utf-8", errors="replace")
    return json.loads(v_txt[v_txt.rfind("{"):v_txt.rfind("}") + 1])


def extract_qa_frames(mp4_path: Path, crack_t: float, total_dur: float) -> list[Path]:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    samples = [
        ("01_title_card", 2.8),
        ("02_kb01_valley_sub", 8.5),
        ("03_i2v01_valley_sub", 15.8),
        ("04_i2v02_hearth", 21.0),
        ("05_kb02_orin_sub", 27.5),
        ("06_kb03_mortars_sub", 36.0),
        ("07_i2v03_table_sub", 42.2),
        ("08_i2v04_pour_sub", 54.8),
        ("09_kb05_arch_sub", 61.5),
        ("10_precrack_macro", max(1.0, crack_t - 0.6)),
        ("11_crack_cut_i2v06", crack_t + 0.6),
        ("12_tala_gold_sub", crack_t + 5.2),
        ("13_i2v07_dawn_sub", crack_t + 16.0),
        ("14_i2v08_olive", crack_t + 29.5),
        ("15_epigraph", max(1.0, total_dur - 12.0)),
        ("16_end_credits", max(1.0, total_dur - 4.5)),
    ]
    saved: list[Path] = []
    for name, ts in samples:
        out_png = QA_DIR / f"{name}.png"
        run_ffmpeg(
            ["ffmpeg", "-y", "-loglevel", "warning", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", "-update", "1", str(out_png)],
            f"qa:{name}",
        )
        saved.append(out_png)

    for sheet_name, batch in [("v7_qa_sheet_1_8.png", saved[:8]), ("v7_qa_sheet_9_16.png", saved[8:])]:
        tw, th, pad = 960, 540, 10
        sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 4 + pad * 5), (10, 8, 7))
        draw = ImageDraw.Draw(sheet)
        for idx, fp in enumerate(batch):
            im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            x = pad + (idx % 2) * (tw + pad)
            y = pad + (idx // 2) * (th + pad)
            sheet.paste(im, (x, y))
            draw.rectangle([x + 8, y + 8, x + 280, y + 32], fill=(10, 8, 7))
            draw.text((x + 14, y + 13), fp.stem, fill=(247, 221, 160))
        sheet.save(QA_DIR / sheet_name)
    return saved


def main() -> None:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if LOG_PATH.exists():
        LOG_PATH.unlink()

    write_subtitles()
    seg_files: list[Path] = []
    for seg in SEGMENTS:
        out_seg = OUT_DIR / f"{seg['id']}.mp4"
        print(f"[v7-film] Rendering {seg['id']} ({seg['duration']:.1f}s)...", flush=True)
        build_video_segment(seg, out_seg)
        seg_files.append(out_seg)

    silent_master = OUT_DIR / "video_master_v7_1080p.mp4"
    print("[v7-film] Assembling 20-segment forward-only 2.39:1 video master...", flush=True)
    final_dur, crack_t = assemble_video_master(seg_files, silent_master)
    print(f"[v7-film] Video duration={final_dur:.2f}s, exact crack_t={crack_t:.2f}s", flush=True)

    soundtrack_wav = OUT_DIR / "soundtrack_v7_5track_14lufs.wav"
    audio_stats = build_five_track_soundtrack(soundtrack_wav, final_dur, crack_t)

    FINAL_MP4.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-i", str(silent_master), "-i", str(soundtrack_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", str(SAMPLE_RATE),
            "-shortest", "-movflags", "+faststart", str(FINAL_MP4),
        ],
        "final_mux",
    )

    qa_frames = extract_qa_frames(FINAL_MP4, crack_t, final_dur)
    size_mb = FINAL_MP4.stat().st_size / (1024 * 1024)
    print(
        f"[v7-film] DONE in {time.time() - t0:.1f}s -> {FINAL_MP4.name} "
        f"({size_mb:.2f} MB, {final_dur:.2f}s, crack_t={crack_t:.2f}s, "
        f"{audio_stats['input_i']} LUFS / {audio_stats['input_tp']} dBTP, {len(qa_frames)} QA frames)",
        flush=True,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[v7-film] ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
