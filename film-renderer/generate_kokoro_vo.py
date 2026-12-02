#!/usr/bin/env python3
"""
Local Kokoro-82M Neural Voiceover Synthesizer for The Last Kiln of Ember Valley.

Generates all 16 dedicated game branch/ending MP3 cues (`game/public/audio/vo/vo_*.mp3`),
updates `game/public/audio/vo/manifest.json`, and synthesizes synchronized V7 trailer
narration WAVs with verified IPA lexicon overrides (`kintsugi`, `ochre`, `Orin`, etc.).
Runs 100% locally on CPU via sherpa-onnx + Kokoro-82M (zero Colab GPU burn).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import sherpa_onnx

ROOT = Path(__file__).resolve().parent
GAME_DIR = ROOT.parent / "game"
MANIFEST_TS = GAME_DIR / "src" / "data" / "audioManifest.ts"
VO_OUT_DIR = GAME_DIR / "public" / "audio" / "vo"
VO_JSON = VO_OUT_DIR / "manifest.json"

FILM_VO_DIR = ROOT / "out" / "v7_cinema" / "vo_extra"
TRAILER_VO_DIR = ROOT / "out" / "v7_bts" / "vo_src"
KOKORO_MODEL_DIR = Path(
    os.environ.get("KOKORO_MODEL_DIR", str(ROOT / "models" / "kokoro-int8-multi-lang-v1_0"))
)
CUSTOM_LEXICON = ROOT / "out" / "kokoro_custom_lexicon.txt"

# Kokoro v1.0 speaker IDs:
#   3 = af_heart (warm expressive narrator)
#   2 = af_bella (intimate apprentice Tala)
#   6 = af_nicole (tender archival whisper)
#  26 = bm_george (grounded baritone craftsman / narrator)
GAME_VOICE_MAP: dict[str, tuple[int, float]] = {
    "vo_act1_hearth": (26, 0.94),
    "vo_act2_glaze": (2, 0.95),
    "vo_choice1_harvest": (6, 0.93),
    "vo_choice1_ledger": (26, 0.94),
    "vo_act3_stoking": (2, 0.95),
    "vo_choice2_lullaby": (6, 0.92),
    "vo_choice2_warning": (26, 0.94),
    "vo_act4_vitrification": (2, 0.94),
    "vo_choice3_kintsugi": (2, 0.94),
    "vo_choice3_unmended": (2, 0.94),
    "vo_choice3_open_door": (2, 0.96),
    "vo_act5_unsealing": (3, 0.94),
    "vo_ending_gilded": (3, 0.93),
    "vo_ending_singing": (3, 0.93),
    "vo_ending_witness": (26, 0.93),
    "vo_ending_open": (3, 0.94),
}

TRAILER_CUES: list[tuple[str, int, float, str]] = [
    (
        "act1_game_intro.wav",
        26,
        0.98,
        "Step inside The Last Kiln of Ember Valley, a playable narrative craft game "
        "created for Chroma Awards Season Two. Every act unfolds over hand-painted "
        "oil canvases with interactive kiln firelight and sixteen neural voice cues.",
    ),
    (
        "act2_mineral_physics.wav",
        2,
        0.97,
        "Blend wild valley minerals, balance reduction airflow against real ceramic "
        "thermal physics, and guide the vessel past thirteen hundred degrees Celsius.",
    ),
    (
        "act3_kintsugi_endings.wav",
        26,
        0.95,
        "When thermal shock fractures the stoneware shoulder at midnight, trace glowing "
        "lacquer seams by hand to unlock four distinct endings, from shattered ash "
        "to luminous gold-seam kintsugi dawn.",
    ),
    (
        "act4_bts_craft.wav",
        26,
        0.96,
        "Behind the scenes, eight impasto oil plates transform via Lightricks LTX Video "
        "into smooth forward cinema, paired with procedural chamber synthesis and "
        "open-source game craft unified into one living world.",
    ),
]

FILM_EXTRA_CUES: list[tuple[str, int, float, str]] = [
    (
        "film_orin_echo.wav",
        26,
        0.91,
        "Keep your ear to the flue, Tala. Clay remembers the hand that pressed it, "
        "and fire decides whether the memory bends or sings.",
    ),
    (
        "film_tala_gold.wav",
        2,
        0.92,
        "Gold leaf into the glowing seam. Let the break hold more light than the smooth wall ever did.",
    ),
]

CUSTOM_LEXICON_ENTRIES = """\
kintsugi k ˌ ɪ n t s ˈ u ɡ i
orin ˈ ɔ ɹ ɪ n
orin's ˈ ɔ ɹ ɪ n z
tala t ˈ ɑ l ə
ochre ˈ O k ə ɹ
persimmons p ə ɹ s ˈ ɪ m ᵊ n z
created k ɹ i ˈ A ɾ ᵻ d
memories m ˈ ɛ m ə ɹ i z
unmarred ʌ n m ˈ ɑ ɹ d
opens ˈ O p ᵊ n z
vessel's v ˈ ɛ s ᵊ l z
vitrified v ˈ ɪ t ɹ ᵻ f ˌ I d
lightricks l ˈ I t ɹ ɪ k s
ltx ɛ l t ˈ i ɛ k s
"""


def parse_game_manifest() -> list[tuple[str, str]]:
    src = MANIFEST_TS.read_text(encoding="utf-8")
    pattern = re.compile(r"id:\s*'([^']+)'[\s\S]*?text:\s*'([^']+)'", re.MULTILINE)
    cues = pattern.findall(src)
    if len(cues) != 16:
        raise RuntimeError(f"Expected 16 cues in {MANIFEST_TS}, found {len(cues)}")
    return cues


def normalize_text(text: str) -> str:
    return (
        text.replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("—", ", ")
        .replace(";", ", ")
        .strip()
    )


def write_wav_pcm16(path: Path, samples: list[float] | np.ndarray, sr: int) -> None:
    arr = np.asarray(samples, dtype=np.float32)
    peak = float(np.max(np.abs(arr))) if arr.size else 1.0
    if peak > 0.88:
        arr = arr * (0.85 / peak)
    pcm = (np.clip(arr, -0.95, 0.95) * 32767.0).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def encode_game_mp3(wav_path: Path, mp3_path: Path) -> None:
    af = (
        "volume=-4dB,"
        "highpass=f=70,"
        "equalizer=f=200:width_type=o:width=1.4:g=1.4,"
        "equalizer=f=3200:width_type=o:width=1.3:g=1.2,"
        "acompressor=threshold=-18dB:ratio=2.0:attack=12:release=140:makeup=1.5,"
        "loudnorm=I=-16:TP=-1.5:LRA=8"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(wav_path),
            "-af", af,
            "-ar", "48000", "-ac", "1",
            "-c:a", "libmp3lame", "-b:a", "128k",
            str(mp3_path),
        ],
        check=True,
    )


def main() -> None:
    CUSTOM_LEXICON.parent.mkdir(parents=True, exist_ok=True)
    CUSTOM_LEXICON.write_text(CUSTOM_LEXICON_ENTRIES, encoding="utf-8")

    cfg = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(KOKORO_MODEL_DIR / "model.int8.onnx"),
                voices=str(KOKORO_MODEL_DIR / "voices.bin"),
                tokens=str(KOKORO_MODEL_DIR / "tokens.txt"),
                data_dir=str(KOKORO_MODEL_DIR / "espeak-ng-data"),
                lexicon=(
                    f"{CUSTOM_LEXICON},"
                    f"{KOKORO_MODEL_DIR / 'lexicon-us-en.txt'},"
                    f"{KOKORO_MODEL_DIR / 'lexicon-gb-en.txt'}"
                ),
            ),
            provider="cpu",
            num_threads=4,
        )
    )
    tts = sherpa_onnx.OfflineTts(cfg)

    cues = parse_game_manifest()
    VO_OUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = ROOT / "out" / "vo_tmp_wav"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    available_ids: list[str] = []
    for cue_id, raw_text in cues:
        sid, speed = GAME_VOICE_MAP[cue_id]
        text = normalize_text(raw_text)
        audio = tts.generate(text, sid=sid, speed=speed)
        if not audio.samples:
            raise RuntimeError(f"Empty audio for {cue_id}")
        wav_p = tmp_dir / f"{cue_id}.wav"
        mp3_p = VO_OUT_DIR / f"{cue_id}.mp3"
        write_wav_pcm16(wav_p, audio.samples, audio.sample_rate)
        encode_game_mp3(wav_p, mp3_p)
        available_ids.append(cue_id)
        dur = len(audio.samples) / audio.sample_rate
        print(f"[kokoro-game] {cue_id}.mp3 ({dur:.2f}s, sid={sid}, {mp3_p.stat().st_size}B)", flush=True)

    VO_JSON.write_text(
        json.dumps(
            {
                "schema": "ember-valley-kokoro-vo-v2",
                "engine": "Kokoro-82M (sherpa-onnx offline CPU)",
                "availableCues": available_ids,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"[kokoro-game] Updated {VO_JSON} with {len(available_ids)} cues.", flush=True)

    TRAILER_VO_DIR.mkdir(parents=True, exist_ok=True)
    for fname, sid, speed, raw_text in TRAILER_CUES:
        audio = tts.generate(normalize_text(raw_text), sid=sid, speed=speed)
        out_wav = TRAILER_VO_DIR / fname
        write_wav_pcm16(out_wav, audio.samples, audio.sample_rate)
        dur = len(audio.samples) / audio.sample_rate
        print(f"[kokoro-trailer] {fname} ({dur:.2f}s, sid={sid})", flush=True)

    FILM_VO_DIR.mkdir(parents=True, exist_ok=True)
    for fname, sid, speed, raw_text in FILM_EXTRA_CUES:
        audio = tts.generate(normalize_text(raw_text), sid=sid, speed=speed)
        out_wav = FILM_VO_DIR / fname
        write_wav_pcm16(out_wav, audio.samples, audio.sample_rate)
        dur = len(audio.samples) / audio.sample_rate
        print(f"[kokoro-film] {fname} ({dur:.2f}s, sid={sid})", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[kokoro] ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
