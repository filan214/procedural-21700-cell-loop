<div align="center">

# 21700 Energy Cell Inspection Loop

**A fully procedural, code-modelled 21700 lithium-ion cell teardown and thermal-protection study — built in Python, rendered in Blender Cycles, composited with tracked diagnostic telemetry, and scored in NumPy.**

[![Blender 5.2.1 LTS](https://img.shields.io/badge/Blender-5.2.1%20LTS-E87D0D?style=flat-square&logo=blender&logoColor=white)](https://www.blender.org/)
[![Cycles OptiX](https://img.shields.io/badge/Cycles-OptiX%20GPU-76B900?style=flat-square&logo=nvidia&logoColor=white)](#workstation-preflight)
[![Python 3.13](https://img.shields.io/badge/Python-3.13.2-3776AB?style=flat-square&logo=python&logoColor=white)](#reproduce-the-production)
[![Format](https://img.shields.io/badge/Format-1080%C3%971920%20%7C%20288f%20%40%2030fps-1F2937?style=flat-square)](#sequence-architecture)
[![Audio](https://img.shields.io/badge/Audio-48%20kHz%20%7C%20%E2%88%9214.0%20LUFS-334155?style=flat-square)](#audio-design--cue-sheet)
[![QA Gates](https://img.shields.io/badge/QA%20Gates-All%20Verified-0F766E?style=flat-square)](#verified-quality-gates)

<br />

<a href="https://raw.githubusercontent.com/filan214/procedural-21700-cell-loop/main/deliver/cell21700_master.mp4">
  <img src="board/preview.gif" alt="21700 Energy Cell Inspection Loop — 9.6s seamless preview (click for full 1080p MP4 with audio)" width="300" />
</a>

<br />

[![Watch Master MP4](https://img.shields.io/badge/%E2%96%B6%20Master%20MP4-1080%C3%971920%20CRF%2015%20%2810.1%20MB%29-111827?style=for-the-badge)](https://raw.githubusercontent.com/filan214/procedural-21700-cell-loop/main/deliver/cell21700_master.mp4)
[![Watch IG MP4](https://img.shields.io/badge/%E2%96%B6%20IG%20MP4-16%20Mb%2Fs%202--Pass%20%2818.3%20MB%29-1F2937?style=for-the-badge)](https://raw.githubusercontent.com/filan214/procedural-21700-cell-loop/main/deliver/cell21700_ig.mp4)
[![Watch Clean MP4](https://img.shields.io/badge/%E2%96%B6%20Clean%20MP4-HUD--Free%20Plate%20%289.4%20MB%29-374151?style=for-the-badge)](https://raw.githubusercontent.com/filan214/procedural-21700-cell-loop/main/deliver/cell21700_clean.mp4)

*9.600 s seamless optical loop · Click the preview or buttons above for full-resolution H.264 MP4s with 48 kHz stereo audio ([`deliver/cell21700_master.mp4`](deliver/cell21700_master.mp4))*

<br />

<table>
  <tr>
    <td align="center" width="20%">
      <a href="deliver/stills/0000_hook.png"><img src="deliver/stills/0000_hook.png" alt="Frame 000 — Dispersive Glass Hook" /></a>
      <sub><b>F000 · Acquisition</b><br />Dispersive glass hook</sub>
    </td>
    <td align="center" width="20%">
      <a href="deliver/stills/0114_winding.png"><img src="deliver/stills/0114_winding.png" alt="Frame 114 — Wound Laminate Core Lock" /></a>
      <sub><b>F114 · Core Lock</b><br />6-band spiral jelly roll</sub>
    </td>
    <td align="center" width="20%">
      <a href="deliver/stills/0240_limit.png"><img src="deliver/stills/0240_limit.png" alt="Frame 240 — Thermal Peak and PTC Cut" /></a>
      <sub><b>F240 · Peak Limit</b><br />95.0 °C · PTC tripped</sub>
    </td>
    <td align="center" width="20%">
      <a href="deliver/stills/0262_recovery.png"><img src="deliver/stills/0262_recovery.png" alt="Frame 262 — Thermal Recovery" /></a>
      <sub><b>F262 · Recovery</b><br />Surface-to-core cooling</sub>
    </td>
    <td align="center" width="20%">
      <a href="deliver/stills/0280_clean.png"><img src="deliver/stills/0280_clean.png" alt="Frame 280 — Clean Portrait Loop" /></a>
      <sub><b>F280 · Clean Portrait</b><br />Seamless optical loop</sub>
    </td>
  </tr>
</table>

*Five native 4K (`2160 × 3840`) key stills rendered directly from the production pipeline · [Full Release Report](board/REPORT.md) · [Object Study & Citations](board/OBJECT.md)*

</div>

---

## Overview

This repository contains the complete, reproducible production pipeline for an unbranded **21 × 70 mm cylindrical energy cell** inspection loop (**288 frames at 30 fps · 9.600 s**). No hand-sculpted assets, external textures, or DAW sessions are used:

- **Zero-DCC Procedural CAD Geometry** — All **26 tracked components (`P01`–`P26`)** and **370,442 vertices** are synthesized in pure NumPy as watertight, manifold meshes (nonuniform cylindrical revolutions, anisotropic SDF Surface Nets, and a continuous 6-band stepped-profile wound laminate).
- **Unified Three-State Cycles Shader** — A single shared `Strobe` node group transitions every component across 14 physically based `SOLID` materials, chromatic dispersive `GLASS` (`IOR` 1.47 / 1.51 / 1.57), and calibrated thermal `FIELD` emission (`T(v) = 25 + 70 v^1.6 °C`) with a feathered longitudinal cutaway.
- **Analytical Camera & 2D Projection Tracking** — Camera framing, spread targets, and act-boundary shutter clamping are solved mathematically from 26-direction vertex support clouds, exporting exact per-frame 3D/2D tracking (`board/track.json`, `board/track2d.json`) that locks the HUD to the rendered geometry.
- **Frame-Accurate Diagnostic HUD & Compositor** — Linear-light 16-bit RGBA compositing over procedural studio sweeps, adaptive local-luminance polarity inversion across silhouette edges, social-UI safe-zone enforcement, and calibrated pre-alarm colour guardrails.
- **Procedural 48 kHz Stereo Audio** — Synthesized entirely in NumPy across three stems (`mechanics`, `charger`, `data`), featuring a temperature-driven charge-coil harmonic sweep that hard-cuts at frame 234 on PTC relay opening, mastered with FFmpeg loudness metering to **−14.02 LUFS-I / −1.51 dBTP**.
- **Automated Verification Suite** — Programmatic checks validate every delivery MP4, all **7,488** evaluated Blender part states (`288 × 26`), 3,186 placed HUD labels, 720p platform-compression legibility, loop continuity, flash thresholds, and single-frame GPU repeatability.

---

## Visual Studies

### 48-Frame Sequence Contact Sheet

Every 6th frame across the 288-frame optical loop (`F000`–`F282`). Also see [1:1 native-pixel detail crops](board/final-sheet-detail.png).

<p align="center">
  <a href="board/final-sheet.jpg">
    <img src="board/final-sheet.jpg" alt="48-frame contact sheet of the 21700 inspection loop" width="100%" />
  </a>
</p>

### Material Lookdev & UI Safe-Zone Audit

<table>
  <tr>
    <td width="44%" valign="top">
      <a href="board/materials.jpg"><img src="board/materials.jpg" alt="12-panel lookdev study across solid, glass, and thermal field states" width="100%" /></a>
      <p align="center"><sub><b>Material & Shader Matrix</b> — Assembled, exploded, core crown, and cap stack across <code>SOLID</code>, dispersive <code>GLASS</code>, and <code>FIELD</code> states (<a href="board/materials-detail.png">1:1 detail crops</a>).</sub></p>
    </td>
    <td width="56%" valign="top">
      <a href="board/safe-band.jpg"><img src="board/safe-band.jpg" alt="Six-frame UI safe-zone verification overlay" width="100%" /></a>
      <p align="center"><sub><b>Social-Platform UI Safe-Zone Audit</b> — Six key frames audited against top/bottom and right-edge UI exclusion bands (<code>0</code> unsafe labels, <code>0</code> overlaps across <code>3,186</code> placements; <a href="board/720p-type.png">720p text legibility crops</a>).</sub></p>
    </td>
  </tr>
</table>

---

## Sequence Architecture

Frame indices run from `0` to `287` (`30 fps`, `9.600 s`). All on-screen timestamps use the compressed simulated clock in [`scripts/cell.py`](scripts/cell.py).

| Frames | Real Time | Act / HUD Phase | Sim Clock & Rate | Key Events & Visual Behaviour |
|---|---|---|---|---|
| `0–11` | `0.00–0.40 s` | **Acquire** (`ACQUISITION`) | `00:00` · `HOLD` | 512-sample dispersive glass hook on warm studio paper; alpha-fitted convex hull acquisition trace. |
| `12–53` | `0.40–1.80 s` | **Separation** (`AXIAL SEPARATION`) | `00:00` · `HOLD` | Staggered smoothstep axial explosion (`shell` → `small` → `core`), motion trails, and velocity readout. |
| `54–89` | `1.80–3.00 s` | **Inspection** (`SEGMENT INSPECTION`) | `00:00` · `HOLD` | Three rotating callout sets with corner brackets and leader lines identifying shell, closure, tabs, and windings. |
| `90–131` | `3.00–4.40 s` | **Core Lock** (`CORE LOCK`) | `00:00` · `HOLD` | Camera locks onto the spiral jelly-roll crown (`P05`–`P10`) with a 1-bit Bayer-dithered optical crop, depth-sorted probe inset, and three 4-frame field pulses (`F096`, `F108`, `F120`). |
| `132–167` | `4.40–5.60 s` | **Reassembly** (`AXIAL REASSEMBLY`) | `00:00` · `HOLD` | Exact monotonic reverse seating (`0.000 px` spread increase) into crimp-seat registration (`F166`). |
| `168–215` | `5.60–7.20 s` | **Working** (`THERMAL SCAN`) | `00:00 → 06:16` · `240×` | Longitudinal cutaway opens through outer turns; simulated abusive charging begins (`P13`/`P05` lead), crossing the 45 °C charge ceiling at `F203`. |
| `216–245` | `7.20–8.20 s` | **Limit** (`THERMAL SCAN`) | `06:24 → 10:16` · `240×` | `60 °C` alarm crossed at `F222` (`07:12`, `60.4 °C`); PTC ring trips at `90.0 °C` at `F234` (`08:48`, charger latches off); core probe peaks at `95.0 °C` at `F240` (`09:36`) below the `132 °C` ARC reference. CID & vent stay intact. |
| `246–269` | `8.20–9.00 s` | **Recovery** (`THERMAL RECOVERY`) | `10:24 → 33:24` · `1800×` | Zero-current cooling from surface and negative end inward (`SURFACE → CORE`); PTC resets at `F266` with charger still latched off. |
| `270–287` | `9.00–9.60 s` | **Clean** (Portrait) | Hidden | HUD clears on warm paper background; optical silhouette returns to `F000` within `0.000 px` projected bounds (`1 px` alpha raster delta). |

---

## Pipeline Architecture

```mermaid
flowchart LR
    cell["cell.py\nDimensions · 26 IDs\nClock · Thermal Model"] --> geom["geometry.py\nRevolve & Surface Nets\n26 Manifold .npz Meshes"]
    cell --> study["study.py\nOBJECT.md & Timing Study"]
    cell --> sound["sound.py\nNumPy Stereo Stems\nLUFS Mastering & cues.csv"]

    geom --> scene["scene.py + camera.py + shaders.py\nBlender 5.2 Cycles OptiX\n21700.blend · 16-bit RGBA · track2d.json"]
    cell --> scene

    scene --> vision["vision.py + hud.py\nLinear-Light Compositor\nTracked Telemetry & Safe Zones"]
    vision --> encode["encode.py\nsRGB → BT.709 H.264 + AAC\nMaster · IG · Clean · 720p"]
    sound --> encode

    encode --> qa["quality.py + verify_scene.py\n+ repeatability.py"]
    scene --> qa
    qa --> report["report.py\nboard/REPORT.md"]
```

### Production Scripts (`scripts/`)

| Script | Responsibility |
|---|---|
| [`scripts/cell.py`](scripts/cell.py) | Authoritative drawing dimensions (`D`), 26 permanent part IDs (`P01`–`P26`), thermal colour palette, probe temperatures, three-state logic, exploded poses, and compressed clock. |
| [`scripts/geometry.py`](scripts/geometry.py) | Pure-NumPy mesh generator (revolved profiles, anisotropic SDF Surface Nets, 6-band stepped spiral winding) with manifold/watertight validation into `renders/cache/P*.npz`. |
| [`scripts/shaders.py`](scripts/shaders.py) | Builds 14 PBR material finishes and the shared three-state `Strobe` Cycles node group (`solid`, dispersive `glass`, thermal `field` + feathered cutaway). |
| [`scripts/camera.py`](scripts/camera.py) | Solves perspective framing and spread targets from 26-direction vertex support clouds; shares one millimetre projection between Blender and the 2D tracker. |
| [`scripts/scene.py`](scripts/scene.py) | Assembles and lights the Blender 5.2 scene, bakes shutter-clamped shot curves and per-part properties, exports `track.json` / `track2d.json`, saves `21700.blend`, and renders Cycles frames. |
| [`scripts/vision.py`](scripts/vision.py) | Linear-light 16-bit RGBA compositor with procedural studio backdrops, contact shadows, optical fringing/bloom, glitch accents, and pre-alarm colour guardrails. |
| [`scripts/hud.py`](scripts/hud.py) | Track-driven diagnostic graphics in `1080 × 1920` coordinates: callouts, 1-bit Bayer optical inset, depth-sorted probe map, calibrated °C ruler, live event log, and polarity-adaptive text. |
| [`scripts/sound.py`](scripts/sound.py) | Synthesizes 48 kHz 24-bit stereo `mechanics`, `charger`, and `data` stems in NumPy, masters with look-ahead limiting and FFmpeg `loudnorm`, and writes `deliver/cues.csv`. |
| [`scripts/encode.py`](scripts/encode.py) | Converts graded sRGB sequences to limited-range BT.709 H.264 + AAC (`master`, `ig`, `clean`, and `720p` platform proof) and validates VUI/container tags via `ffprobe`. |
| [`scripts/production.py`](scripts/production.py) | Orchestrates resumable serial Cycles stages (`raw`, `still-raw`, `stream`, `after-raw`, `finish`) with SHA-256 source fingerprinting and PNG header/IEND integrity checks. |
| [`scripts/study.py`](scripts/study.py) | Generates [`board/OBJECT.md`](board/OBJECT.md), the component schedule, and the pre-model six-frame diagnostic timing study (`board/study-sheet.jpg`). |
| [`scripts/sheets.py`](scripts/sheets.py) | Builds numbered contact sheets and unresampled 1:1 detail-crop boards (`look`, `extremes`, `film`). |
| [`scripts/preflight.py`](scripts/preflight.py) | Configures Cycles OptiX, benchmarks the `540 × 960` reference cube, and writes `board/benchmark.json`. |
| [`scripts/quality.py`](scripts/quality.py) | Measures assembly seams, loop bounds, rolling flash pairs, composite & decoded MP4 colour rules, HUD safe-zones/overlaps, probe accuracy, and 720p compression legibility. |
| [`scripts/verify_scene.py`](scripts/verify_scene.py) | Opens `deliver/21700.blend` and evaluates all 288 frames × 26 parts (`7,488` states) against `scripts/cell.py`. |
| [`scripts/repeatability.py`](scripts/repeatability.py) | Compares an isolated single-frame Cycles re-render and recomposite against the approved production frame. |
| [`scripts/readback.ps1`](scripts/readback.ps1) | Synthesizes a spoken Windows SAPI QA readback (`board/readback.wav`) of the six audited frames' visible telemetry (`board/readback.txt`). |
| [`scripts/report.py`](scripts/report.py) | Aggregates render timings, `ffprobe` metadata, and all quality-gate JSONs into [`board/REPORT.md`](board/REPORT.md). |
| [`scripts/mcp_scene.py`](scripts/mcp_scene.py) | Starts the Blender MCP socket listener (`port 9876`) in an isolated Blender session. |
| [`scripts/mcp_check.py`](scripts/mcp_check.py) | Opens a live MCP stdio session against the project-local server and writes the returned scene inventory to `board/mcp.json`. |

---

## Deliverables & Verified Quality Gates

### Delivery Outputs (`deliver/`)

| Artifact | Specification | Measured Rate / Size |
|---|---|---:|
| [`deliver/cell21700_master.mp4`](deliver/cell21700_master.mp4) | `1080 × 1920`, 30 fps, H.264 CRF 15, BT.709 TV, AAC | `8.61 Mb/s` video · `184 kb/s` audio · 10.08 MB |
| [`deliver/cell21700_ig.mp4`](deliver/cell21700_ig.mp4) | `1080 × 1920`, 30 fps, H.264 2-pass 16 Mb/s, BT.709 TV, AAC | `15.81 Mb/s` video · `184 kb/s` audio · 18.32 MB |
| [`deliver/cell21700_clean.mp4`](deliver/cell21700_clean.mp4) | `1080 × 1920`, 30 fps, H.264 CRF 15, HUD-free clean plate, BT.709 TV | `8.02 Mb/s` video · `184 kb/s` audio · 9.41 MB |
| `renders/encode/720p-check.mp4` | `720 × 1280`, 30 fps, H.264 2.5 Mb/s CBR/VBV platform proxy | `2.48 Mb/s` video · `184 kb/s` audio |
| [`deliver/21700.blend`](deliver/21700.blend) | Editable Blender 5.2 project (`26` tracked meshes, `370,442` vertices) | 12.28 MB |
| [`deliver/stills/`](deliver/stills/) | 5 native 4K PNGs (`2160 × 3840`): `0000_hook`, `0114_winding`, `0240_limit`, `0262_recovery`, `0280_clean` | 4.44–6.27 MB each |
| [`deliver/cover.png`](deliver/cover.png) | Clean 9:16 cover plate (`1080 × 1920`, Lanczos downsampled from 4K `F000`) | 1.41 MB |
| [`deliver/audio/`](deliver/audio/) | Mastered 48 kHz 24-bit WAV (`mix.wav`) + isolated `mechanics`, `charger`, `data` stems | 2.64 MB each |
| [`deliver/cues.csv`](deliver/cues.csv) | 54 frame-accurate audio synthesis cues with timecode & bar/beat grid | 6.2 KB |

### Verified Quality Gates

All gates are measured automatically by `scripts/quality.py`, `scripts/verify_scene.py`, `scripts/repeatability.py`, and compiled into [`board/REPORT.md`](board/REPORT.md):

| Gate | Measured Result |
|---|---|
| **Assembly seams** | `0.370 px` max boundary spread jump · `0.000 px` max reassembly spread increase |
| **Optical loop** | `0.000 px` max projected bounding-box delta · `1 px` max 1%-alpha raster bounds delta (`F000` vs `F287`) |
| **Flash screening** | `1` opposing flash pair max in any rolling 30-frame window (25%-of-frame criterion, including loop seam) |
| **Colour discipline** | `0` saturated-red pixels across frames `0–221` · `0` qualifying green pixels across all 288 frames (both 8-bit sRGB composites and all 288 decoded frames of `ig`, `master`, and `clean` MP4s) |
| **Typography & safe zones** | `3,186` recorded HUD labels · `0` in excluded UI regions · `0` overlapping text pairs · `0` telemetry mismatches |
| **720p platform legibility** | `0.991` median high-frequency luma correlation (`0.986` 5th percentile) across all `3,186` label regions at 2.5 Mb/s |
| **Thermal accuracy** | `59.7 °C` max before alarm · first `> 60 °C` crossing at `F222` · PTC ring `90.0 °C` at `F234` · core peak `95.0 °C` at `F240` · max probe `32.5 °C` at `F269` · CID intact |
| **Blender state verification** | `7,488` evaluated part states verified (`288 × 26`) · `0.000005 °C` max track-to-probe error |
| **Audio mastering** | Stereo `−14.02 LUFS-I` / `−1.51 dBTP` · Mono fold-down `−16.94 LUFS-I` / `−1.61 dBTP` · Stereo correlation `0.996` |
| **Repeatability (`F240`)** | Pixel-identical recomposite from stored 16-bit raw · Fresh isolated GPU render `0.559` levels RMS (8-bit), `98.68%` pixels within ±2 levels per channel |
| **Production render time** | `1 h 19 min 27 s` for 288 production frames + `10 min 39 s` for five 4K stills on RTX 3060 Laptop GPU (PNG write included) |

---

## Audio Design & Cue Sheet

The entire 9.600 s stereo soundtrack is generated deterministically in [`scripts/sound.py`](scripts/sound.py) at `48 kHz / 24-bit` with periodic wrap-around rendering so tails loop cleanly across the `F287 → F000` seam:

- **Mechanics stem (`deliver/audio/mechanics.wav`)** — Sub-bass acquisition impact (`84 Hz`), modal inharmonic metallic partials for staggered shell/cap/tab release and reverse stack seating, filtered air friction/cooling sweeps, and the sharp `1220 Hz` PTC relay mechanical cut at frame `234`.
- **Charger stem (`deliver/audio/charger.wav`)** — Continuous `110 Hz` coil oscillator (fundamental + 3rd, 5th, 7th harmonics) whose pitch and amplitude track `P05` core temperature from frame `168`, paired with `720 Hz` / `840 Hz` warning chimes, terminating cleanly at frame `234` with a 0.5 ms anti-click contact opening.
- **Data stem (`deliver/audio/data.wav`)** — High-frequency diagnostic scan ticks (`1120–1790 Hz`) calibrated `−18 dB` below the main stems.
- **Mastering** — Mid/side high-pass on side energy below `200–300 Hz` for mono compatibility, look-ahead peak limiting (4 ms look-ahead / 40 ms release), and iterative FFmpeg `loudnorm` calibration. Full event table in [`deliver/cues.csv`](deliver/cues.csv).

---

## Workstation Preflight

| Component | Verified Configuration |
|---|---|
| **Blender** | `5.2.1 LTS`, Khronos PBR Neutral at `−1 EV`, 16-bit RGBA PNG |
| **Cycles GPU** | NVIDIA GeForce RTX 3060 Laptop GPU, OptiX ray tracing & RGB/Albedo/Normal denoising |
| **Preflight Benchmark** | `540 × 960` reference cube at `128` samples in `3.881 s` (`83.83` cube-equivalent min pre-modelling estimate) |
| **FFmpeg** | `8.1.1` with `libx264`, `zscale`, and `AAC` |
| **Python** | `3.13.2` virtual environment with `numpy`, `opencv-python`, `pillow`, and `mcp-for-blender` |
| **Typography** | Local [`FiraMono-Regular.ttf`](fonts/FiraMono-Regular.ttf) (telemetry) & [`SpaceGrotesk.ttf`](fonts/SpaceGrotesk.ttf) (labels) with OFL licences in [`fonts/`](fonts/) |

---

## Reproduce the Production

Run these PowerShell commands from the repository root. Adjust `$blender` if Blender 5.2 is installed elsewhere or already on `PATH`. The production pipeline targets a single OptiX GPU — let each Blender command finish before starting the next.

### 1. Environment, Preflight, Study & Audio

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$py = '.\.venv\Scripts\python.exe'

python -m venv .venv
uv pip install --python $py --cache-dir .venv/uv-cache --index-url https://pypi.org/simple `
  numpy==2.5.5 pillow==13.0.0 opencv-python==5.1.0.95 mcp-for-blender==2.3.1

& $blender -b --factory-startup --python-exit-code 1 -P scripts/preflight.py
& $py scripts/study.py
& $py scripts/sound.py
```

### 2. Geometry Cache, Lookdev & Half-Res Proofs

```powershell
& $py scripts/geometry.py
& $py scripts/geometry.py --check

& $blender -b --factory-startup --python-exit-code 1 -P scripts/scene.py -- --lookdev --quality preview
& $py scripts/sheets.py look renders/lookdev board/materials.jpg

$proofFrames = (@(0,110,200,240,262,280) + @(0..47 | ForEach-Object { $_ * 6 }) | Select-Object -Unique) -join ','
& $blender -b --factory-startup --python-exit-code 1 -P scripts/scene.py -- --track --track2d --frames $proofFrames --size 50 --quality preview --output renders/proof
& $py scripts/vision.py --source renders/proof --output renders/proof-comp --frames $proofFrames --boxes board/proof-hud.json
& $py scripts/sheets.py extremes renders/proof-comp board/temperature-proof.jpg --frames 0,110,200,240,262,280
& $py scripts/sheets.py film renders/proof-comp board/shot-proof.jpg
```

### 3. Full Production Render, Finishing & QA Verification

```powershell
& $py scripts/production.py raw
& $py scripts/production.py still-raw
& $py scripts/production.py finish

& $blender -b deliver/21700.blend --python-exit-code 1 -P scripts/verify_scene.py
powershell.exe -NoProfile -File scripts/readback.ps1
& $py scripts/report.py
```

> **Resumability & Sampling:** `production.py raw` also writes `deliver/21700.blend`, `board/track.json`, and `board/track2d.json`. Hook frames `0–11` render at **512 samples** (`0.01` adaptive threshold); frames `12–287` render at **128 samples** (`0.03`). `still-raw` renders native `2160 × 3840` plates with the same settings. A SHA-256 source fingerprint plus PNG header/IEND validation allows interrupted batches to resume cleanly.

### 4. Isolated Single-Frame Repeatability Test

```powershell
& $blender -b --factory-startup --python-exit-code 1 -P scripts/scene.py -- --frames 240 --size 100 --quality final --output renders/single
& $py scripts/vision.py --frames 240 --source renders/single --output renders/single-comp --boxes board/single-hud.json
& $py scripts/repeatability.py
& $py scripts/report.py
```

<details>
<summary><b>Optional: Live Blender MCP Inspection</b></summary>

If the `blender_mcp` add-on is installed in Blender and `.codex/config.toml` points to this checkout's virtual environment, you can launch the delivered scene with the MCP listener active and write a live scene inventory to [`board/mcp.json`](board/mcp.json):

```powershell
Start-Process -FilePath $blender -ArgumentList '--factory-startup','--addons','blender_mcp','deliver/21700.blend','--python','scripts/mcp_scene.py' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden
codex.cmd mcp get blender --json
& $py scripts/mcp_check.py
```

</details>

---

## Repository Layout

```text
procedural-21700-cell-loop/
├── scripts/        # 20 Python & PowerShell scripts (CAD, Cycles, HUD, audio, encode, QA)
├── deliver/        # Final MP4s (master, ig, clean), 21700.blend, cover.png, 4K stills/, audio/, cues.csv
├── board/          # OBJECT.md, REPORT.md, tracking JSONs, QA metrics, contact sheets, readback QA
├── fonts/          # Fira Mono Regular & Space Grotesk (with SIL OFL 1.1 licences)
└── renders/        # Local build output (gitignored): cached .npz meshes & raw/comp/proof sequences
```

---

## Scientific Basis & Interpretation

- **Reference Data vs. Authored Scenario:** The `21.00 × 70.00 mm` envelope and electrode/separator thicknesses follow Chen et al. teardown measurements; the `0–45 °C` charge ceiling and `60 °C` upper discharge rating follow an energy-cell manufacturer datasheet. The `90 °C` polymer PTC ring trip (`F234`), latched charger cut-off, post-cut probe lag peaking at `95.0 °C` (`F240`), and pressure remaining below CID activation are authored scenario assumptions for this composite cell. The `132 °C` marker is cited as a study-specific ARC thermal runaway reference (Shelke et al.). Full citations and drawing constants live in [`board/OBJECT.md`](board/OBJECT.md).
- **Exploded-View Conventions:** The six telescoping winding bands (`P05`–`P10`) visualize one continuous wound laminate with exaggerated pitch (`0.74 mm` display pitch vs. `~0.374 mm` actual double-sided repeat) to keep collector margins, coatings, and separator edges legible at 1080p.
- **Compliance & Benchmarks:** The flash audit checks the 25%-of-frame luminance rule across all 288 frames including the loop seam; formal [WCAG 2.2 flash assessment](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html) additionally evaluates a 10° visual field and saturated-red transitions. The `83.83`-minute preflight figure is a cube-equivalent reference workload; actual production time (`79.5 min` for 288 frames) reflects geometry complexity, transparent rays, adaptive stopping, and OptiX denoising.
- **Typography Licences:** Local copies of Fira Mono Regular and Space Grotesk (variable font, regular weight) plus their SIL Open Font Licenses are bundled in [`fonts/`](fonts/) ([Google Fonts source](https://github.com/google/fonts/tree/main/ofl)).
