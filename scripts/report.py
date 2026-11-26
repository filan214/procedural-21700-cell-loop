"""Summarize completed deliverables and the measured release gates."""
from pathlib import Path
import json
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'board'
def read(name):return json.loads((B/name).read_text(encoding='utf-8-sig'))
def duration(seconds):
    m,s=divmod(round(seconds),60)
    return f'{m//60} h {m%60:02d} min {s:02d} s' if m>=60 else f'{m} min {s:02d} s'

def main():
    a=read('quality-assembly.json');p=read('quality-picture.json');labels=read('quality-labels.json')
    c=read('quality-compression.json');audio=read('audio.json');scene=read('scene-verification.json')
    decoded=read('quality-decoded-colour.json')
    for name in ('ig','master','clean'):
        assert decoded[name]['checked_frames']==288
        assert decoded[name]['prealarm_red_pixels']==0 and decoded[name]['green_pixels']==0, (name,decoded[name])
    repeat=''
    if (B/'single-frame.json').exists():
        r=read('single-frame.json')
        assert r['batch_recomposite_identical']
        repeat=(f"| Repeat render | Re-compositing the stored frame {r['frame']} reproduced identical pixels. "
                f"A fresh isolated Cycles render differed by {r['composite_rms_8bit']:.3f} levels RMS on an "
                f"8-bit display. {r['composite_pixels_within_two_levels_pct']:.2f}% of pixels matched within two levels in every channel. |\n")
    timings={r['file']:r for r in (json.loads(line) for line in (B/'render-times.jsonl').read_text().splitlines())}
    raw=[r for k,r in timings.items() if k.startswith('renders/raw/')]
    large=[r for k,r in timings.items() if k.startswith('renders/still-raw/')]
    assert len(raw)==288 and len(large)==5
    assert not labels['unsafe'] and not labels['overlaps'] and not labels['telemetry_mismatches']
    assert a['largest_jump_px']<=2 and a['reassembly_largest_increase_px']<.001
    assert max(a['loop_box_edge_deltas_px'])<=2 and max(p['raster_box_edge_deltas_px'])<=2
    assert p['prealarm_red_pixels_sum']==0 and p['green_pixels_max']==0
    assert p['opposing_flash_pairs_max_per_30_frames']<=3 and a['first_over_60']==222 and a['peak_frame']==240
    stills=sorted((ROOT/'deliver/stills').glob('*.png'))
    assert len(stills)==5 and all(Image.open(v).size==(2160,3840) for v in stills)
    assert Image.open(ROOT/'deliver/cover.png').size==(1080,1920)
    versions=[]
    for name in ('ig','master','clean','platform'):
        data=read(f'probe-{name}.json')
        video=next(v for v in data['streams'] if v['codec_type']=='video')
        sound=next(v for v in data['streams'] if v['codec_type']=='audio')
        assert video['nb_frames']=='288' and abs(float(video['duration'])-9.6)<.001
        assert abs(float(sound['duration'])-9.6)<.035 and sound['codec_name']=='aac'
        assert all(video[k]=='bt709' for k in ('color_space','color_primaries','color_transfer'))
        versions.append(f"| {name} | {video['width']} × {video['height']} | {float(video['bit_rate'])/1e6:.2f} Mb/s | {float(sound['bit_rate'])/1000:.0f} kb/s |")
    total=sum(r['seconds'] for r in raw);extra=sum(r['seconds'] for r in large)
    md=f"""# 21700 release report

The three delivery films contain 288 frames at 30 fps, with a 9.600 s video duration. The editable Blender project has {scene['mesh_count']} tracked meshes and {scene['vertices']:,} vertices. The live Blender MCP query returned the same project and mesh count.

| Encode | Raster | Measured video rate | Measured AAC rate |
|---|---|---:|---:|
"""+'\n'.join(versions)+f"""

### Measured gates

| Gate | Result |
|---|---|
| Assembly seams | Largest boundary change {a['largest_jump_px']:.3f} px. Largest reassembly spread increase {a['reassembly_largest_increase_px']:.3f} px. |
| Optical loop | Maximum projected box difference {max(a['loop_box_edge_deltas_px']):.3f} px. Maximum difference in the final 1%-alpha raster bounds {max(p['raster_box_edge_deltas_px'])} px. |
| Flash screen | Maximum opposing flash pairs in any rolling second: {p['opposing_flash_pairs_max_per_30_frames']}, using the requested 25%-of-frame criterion, including the loop. |
| Colour | {p['prealarm_red_pixels_sum']} saturated-red pixels over frames 0–221. Maximum qualifying green pixels per frame {p['green_pixels_max']}. Test uses 8-bit sRGB composites, saturation above 0.5 and value above 0.35. |
| Encoded colour | Decoded all 288 frames of each delivery MP4 to sRGB. Each had zero qualifying early-red pixels and zero qualifying green pixels. |
| Type and placement | {labels['placed_labels']:,} recorded labels, {len(labels['unsafe'])} in excluded UI areas, {len(labels['overlaps'])} overlapping text pairs. |
| Platform proof | 720 × 1280, 2.5 Mb/s target. Across {c['label_regions']:,} labels, median high-frequency luma correlation {c['median_detail_correlation']:.3f}. Fifth percentile {c['fifth_percentile_detail_correlation']:.3f}. |
| Thermal truth | {a['maximum_before_frame222_C']:.1f} °C maximum before the alarm. First crossing at frame {a['first_over_60']}. The PTC reads {a['ptc_ring_at_234']:.1f} °C at frame 234. The core peaks at {a['peak_C']:.1f} °C at frame {a['peak_frame']}. Highest probe at frame 269 is {a['all_recovered_at_269_C']:.1f} °C. CID intact. |
| State and readout agreement | {scene['checked_id_property_states']:,} evaluated Blender part states checked. Maximum track-to-probe conversion error {a['track_max_temperature_error_C']:.6f} °C. {len(labels['telemetry_mismatches'])} live readout discrepancies. |
| Audio | Stereo {audio['integrated_LUFS']:.2f} LUFS-I and {audio['true_peak_dBTP']:.2f} dBTP. Mono fold-down {audio['mono_LUFS']:.2f} LUFS-I at {audio['mono_dBTP']:.2f} dBTP. Stereo correlation {audio['stereo_correlation']:.3f}. |
{repeat}| Render time | {duration(total)} for the 288 production frames and {duration(extra)} for five native 4K stills on the RTX 3060 Laptop GPU. These intervals include writing the PNGs. |

### Interpretation

The 45 °C charging ceiling and 60 °C discharge ceiling come from an energy-cell datasheet. The PTC ring's 90 °C transition, the residual heating after charger cut-off and the pressure staying below CID activation are assumptions for this composite specimen. Its temperature field is an illustrative simulation. The 132 °C runaway reference is a study-specific reported value. Source citations and layer dimensions are in [the object study](OBJECT.md).

The flash measurement uses the brief's whole-frame area rule. Formal WCAG assessment depends on the area within a 10-degree visual field and also considers saturated-red transitions. The compression proof is a local platform proxy. [W3C flash criteria](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)

The AAC encoder was set to 320 kb/s. Its measured average is lower over this sparse score. The animation is keyed by frame and the compositor uses a fixed grain seed. The isolated GPU test establishes the visual repeatability recorded above. Pixel-exact finishes can be rebuilt from the supplied 16-bit RGBA render sequence.

[Final contact sheet](final-sheet.jpg) · [Native-pixel crops](final-sheet-detail.png) · [Six UI-zone overlays](safe-band.jpg) · [720p text crops](720p-type.png) · [Six-frame readback](readback.txt) · [Spoken readback](readback.wav) · [Render timings](render-times.jsonl)
"""
    (B/'REPORT.md').write_text(md,encoding='utf-8')
    print(md)

if __name__=='__main__':main()
