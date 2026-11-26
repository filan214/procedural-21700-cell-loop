# 21700 release report

The three delivery films contain 288 frames at 30 fps, with a 9.600 s video duration. The editable Blender project has 26 tracked meshes and 370,442 vertices. The live Blender MCP query returned the same project and mesh count.

| Encode | Raster | Measured video rate | Measured AAC rate |
|---|---|---:|---:|
| ig | 1080 × 1920 | 15.81 Mb/s | 184 kb/s |
| master | 1080 × 1920 | 8.61 Mb/s | 184 kb/s |
| clean | 1080 × 1920 | 8.02 Mb/s | 184 kb/s |
| platform | 720 × 1280 | 2.48 Mb/s | 184 kb/s |

### Measured gates

| Gate | Result |
|---|---|
| Assembly seams | Largest boundary change 0.370 px. Largest reassembly spread increase 0.000 px. |
| Optical loop | Maximum projected box difference 0.000 px. Maximum difference in the final 1%-alpha raster bounds 1 px. |
| Flash screen | Maximum opposing flash pairs in any rolling second: 1, using the requested 25%-of-frame criterion, including the loop. |
| Colour | 0 saturated-red pixels over frames 0–221. Maximum qualifying green pixels per frame 0. Test uses 8-bit sRGB composites, saturation above 0.5 and value above 0.35. |
| Encoded colour | Decoded all 288 frames of each delivery MP4 to sRGB. Each had zero qualifying early-red pixels and zero qualifying green pixels. |
| Type and placement | 3,186 recorded labels, 0 in excluded UI areas, 0 overlapping text pairs. |
| Platform proof | 720 × 1280, 2.5 Mb/s target. Across 3,186 labels, median high-frequency luma correlation 0.991. Fifth percentile 0.986. |
| Thermal truth | 59.7 °C maximum before the alarm. First crossing at frame 222. The PTC reads 90.0 °C at frame 234. The core peaks at 95.0 °C at frame 240. Highest probe at frame 269 is 32.5 °C. CID intact. |
| State and readout agreement | 7,488 evaluated Blender part states checked. Maximum track-to-probe conversion error 0.000005 °C. 0 live readout discrepancies. |
| Audio | Stereo -14.02 LUFS-I and -1.51 dBTP. Mono fold-down -16.94 LUFS-I at -1.61 dBTP. Stereo correlation 0.996. |
| Repeat render | Re-compositing the stored frame 240 reproduced identical pixels. A fresh isolated Cycles render differed by 0.559 levels RMS on an 8-bit display. 98.68% of pixels matched within two levels in every channel. |
| Render time | 1 h 19 min 27 s for the 288 production frames and 10 min 39 s for five native 4K stills on the RTX 3060 Laptop GPU. These intervals include writing the PNGs. |

### Interpretation

The 45 °C charging ceiling and 60 °C discharge ceiling come from an energy-cell datasheet. The PTC ring's 90 °C transition, the residual heating after charger cut-off and the pressure staying below CID activation are assumptions for this composite specimen. Its temperature field is an illustrative simulation. The 132 °C runaway reference is a study-specific reported value. Source citations and layer dimensions are in [the object study](OBJECT.md).

The flash measurement uses the brief's whole-frame area rule. Formal WCAG assessment depends on the area within a 10-degree visual field and also considers saturated-red transitions. The compression proof is a local platform proxy. [W3C flash criteria](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)

The AAC encoder was set to 320 kb/s. Its measured average is lower over this sparse score. The animation is keyed by frame and the compositor uses a fixed grain seed. The isolated GPU test establishes the visual repeatability recorded above. Pixel-exact finishes can be rebuilt from the supplied 16-bit RGBA render sequence.

[Final contact sheet](final-sheet.jpg) · [Native-pixel crops](final-sheet-detail.png) · [Six UI-zone overlays](safe-band.jpg) · [720p text crops](720p-type.png) · [Six-frame readback](readback.txt) · [Spoken readback](readback.wav) · [Render timings](render-times.jsonl)
