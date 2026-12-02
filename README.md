# The Last Kiln of Ember Valley

An original unified IP created for **The Chroma Awards Season 2** (`https://qidianyan.github.io/the-last-kiln-chroma/`) spanning all three core divisions:
- **Film & TV Division (*Animation & Anime / Experimental*)** — **`132.58s` (`02:12.58`, strictly `>= 2:00`)** 2.39:1 `1920×1080 @ 24fps` living oil animated short (`film-renderer/render_v7_shortfilm.py`) assembling `20` continuous CinemaScope segments: **`8` forward-only `Lightricks/LTX-Video-0.9.5` AI Image-to-Video clips (`648` AI frames at `768×448` upscaled cleanly to `1080p`)** braided with subpixel affine Ken Burns camera choreography across `1376×768` impasto oil plates, an exact **`77.52s` 2-frame stoneware fracture cut**, and a 5-track `-14.15 LUFS` soundscape (`Zyphra ZONOS3-Mini` + offline `Kokoro-82M` neural voices, formant-filtered algorithmic harmonic chamber score, procedural ceramic Foley, `1300°C` sub-bass cavity bed, bottom-bar Georgia subtitles + `.srt`).
- **Game Division (*Interactive Narrative*)** — Playable 5-act browser fable (`game/`) featuring `600°C–1300°C` ceramic blackbody thermal physics, `16` valley mineral glaze blends, **interactive Act IV mouse/touch/keyboard Kintsugi gold-seam repair (`src/kintsugi.ts`)**, **zero-dependency WebAudio kiln Foley (`src/audio/kilnFoley.ts`)**, **all `16` unique offline `Kokoro-82M` branch/ending MP3 cues (`public/audio/vo/vo_*.mp3`)**, and **`4` distinct illustrated endings** downloadable as `1000×1400` Ceramic Relic Card PNGs.
- **Behind-The-Scenes Division** — **`63.38s`** `1920×1080 @ 24fps` Game & BTS Master Trailer (`film-renderer/render_v7_bts_trailer.py`) uniting unedited native `1080p` Playwright gameplay (`capture_gameplay_video.mjs`), side-by-side `1376×768` oil plate vs. forward `LTX-Video-0.9.5` I2V comparisons, and a live 2×2 forward I2V monitor beside the 5-track `-14.09 LUFS` engineering deck + `.srt`.

## Repository Structure

```text
code/last-kiln/
├── game/                          # Playable React 19 + TypeScript + Vite 6 interactive narrative game
│   ├── dist/                      # Production static bundle (deployed at GitHub Pages)
│   ├── public/art/                # 7 bespoke 1376x768 impasto oil plates (Hearth..4 Distinct Endings)
│   ├── public/audio/vo/           # All 16 unique offline Kokoro-82M MP3 cues + availableCues manifest.json
│   ├── scripts/                   # Headless Chromium Playwright E2E verifier (1280x720 + 390x844 + 4 endings + 16 VOs)
│   └── src/
│       ├── audio/kilnFoley.ts     # Pure WebAudio procedural kiln bellows, flue, glaze, crack & gold shimmer Foley
│       ├── kintsugi.ts            # 1300°C ceramic blackbody curve & interactive Kintsugi fracture repair engine
│       ├── components/            # Accessible native <dialog> Relic Archive, Chapter Drawer, responsive mobile aperture
│       ├── data/                  # Verbatim-aligned 5-act English script & 16-cue audioManifest.ts
│       ├── engine/                # Kiln physics, glaze blender, Canvas2D renderer, audio engine, 21 Vitest tests
│       └── styles/                # Tokenized 2.39:1 obsidian cinema & mobile 390x844 first-fold CSS
└── film-renderer/                 # Clean V7 reproducible cinema, Kokoro TTS, gameplay capture & BTS pipeline
    ├── art/                       # 10 bespoke 1376x768 impasto oil plates (01..10_*)
    ├── package.json               # Reproducible npm scripts: render:vo / render:film / capture:gameplay / render:trailer / render:all
    ├── generate_i2v_colab.py      # Lightricks/LTX-Video-0.9.5 8-shot I2V generator (Colab L4 + auto-stop)
    ├── generate_kokoro_vo.py      # Offline CPU Kokoro-82M TTS + verified IPA lexicon -> 16 game MP3s & trailer/film WAVs
    ├── render_v7_shortfilm.py     # 132.58s (>= 2:00) forward-only 2.39:1 Animated Short + 5-track -14.15 LUFS + .srt
    ├── capture_gameplay_video.mjs # Native 1920x1080 Playwright live gameplay capture (Acts I-V, Kintsugi drag & multi-ending)
    └── render_v7_bts_trailer.py   # 63.38s Game + BTS Master Trailer + side-by-side forward I2V + -14.09 LUFS + .srt
```

## Quick Start (Playable Web Game)

```bash
cd game
pnpm install                # or npm install
npm run dev                 # Launch interactive dev server
npm test                    # Run 21 Vitest tests (physics, 16 glazes, 4 endings, blackbody, Kintsugi, WebAudio Foley, 16-VO manifest)
npx tsc --noEmit            # Strict TypeScript check
npm run build               # Production static bundle in game/dist/
npm run verify:playthrough  # Headless Chromium desktop (1280x720) + mobile (390x844) + 4 endings + 16/16 VO HTTP 200 verification
```

## Rendering Both V7 1080p Cinema Masters

Prerequisites: Node.js 22+, Python 3.11+ (`numpy`, `pillow`, plus `sherpa-onnx` Kokoro venv for VO regeneration), FFmpeg (`libx264`, `aac`, `libass`, `libfreetype`), and local Chromium.

```bash
cd film-renderer
pnpm install

# Optional: regenerate all 16 Kokoro-82M game MP3s & trailer/film narration WAVs offline on CPU
npm run render:vo

# Render 132.58s (>= 02:00) 2.39:1 Short Film + 5-track -14.15 LUFS master + .srt
npm run render:film

# Capture 1920x1080 live Chromium gameplay + render 63.38s Game & BTS Trailer (-14.09 LUFS) + .srt
npm run capture:gameplay
npm run render:trailer

# Or run the full V7 cinema + gameplay + trailer pipeline end-to-end:
npm run render:all
```

## Honest Technical Disclosure

- **Original Art Plates:** All impasto oil keyframes and ending plates are painted/generated at **`1376×768`** and upscaled cleanly with Lanczos and subpixel bicubic sampling to `1920×1080` cinema masters.
- **Music Synthesis:** The chamber soundtrack is crafted through **formant-filtered algorithmic harmonic synthesis** (resonant body filtering around `185 / 430 / 1080 Hz` over multi-harmonic envelopes) paired with procedural ceramic and kiln Foley—not live acoustic string recordings.
- **AI Video Motion:** All `8` `Lightricks/LTX-Video-0.9.5` clips run **purely forward** (`zero [0:v]reverse` ping-pong).

## Chromatic Constitution

Every oil plate, AI I2V prompt, `1300°C` blackbody thermal curve, mineral glaze blend, and CSS token strictly honors our **Fired Terracotta, Molten Amber & Ash-Ink** palette (`#0E0B09`, `#F2E8DA`, `#FBF7F0`, `#E65A28`, `#C74325`, `#DBA13C`, `#4A5D3F`) with zero cool blue, cyan, teal, or purple channels.

## License

Released under the [MIT License](./LICENSE).
