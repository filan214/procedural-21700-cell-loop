"""Run with Blender in background mode from the project root."""
import json
import time
from pathlib import Path

import bpy


root = Path(__file__).resolve().parents[1]
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
devices = []
for backend in ("OPTIX", "CUDA", "METAL", "HIP"):
    try:
        prefs.compute_device_type = backend
        devices = [d for d in prefs.get_devices_for_type(backend) if d.type == backend]
    except (TypeError, RuntimeError):
        continue
    if devices:
        break
if devices:
    for device in prefs.devices:
        device.use = device.name == devices[0].name and device.type == backend
    scene.cycles.device = "GPU"
else:
    backend = "CPU"
    scene.cycles.device = "CPU"
scene.cycles.samples = 128 if devices else 64
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
scene.cycles.seed = 21700
scene.view_settings.view_transform = "Khronos PBR Neutral"
scene.view_settings.exposure = -1
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 50
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.5
scene.camera.data.lens = 62
scene.world.color = (0.38, 0.38, 0.38)
lamp = bpy.data.objects["Light"].data
lamp.type = "AREA"
bpy.data.objects["Light"].data.energy = 720
bpy.data.objects["Light"].data.shape = "DISK"
bpy.data.objects["Light"].data.size = 2.5
from mathutils import Vector
light = bpy.data.objects["Light"]
light.rotation_euler = (Vector((0, 0, 0)) - light.location).to_track_quat("-Z", "Y").to_euler()
out = root / "renders" / "preflight"
out.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(out / "cube.png")
start = time.perf_counter()
bpy.ops.render.render(write_still=True)
elapsed = time.perf_counter() - start
report = dict(blender=bpy.app.version_string, backend=backend,
              device=devices[0].name if devices else "CPU", seconds=elapsed,
              samples=scene.cycles.samples, denoiser=scene.cycles.denoiser,
              view=scene.view_settings.view_transform, pixels=[540, 960],
              cube_equivalent_minutes=elapsed * 4 * (276 + 4 * 12) / 60)
board = root / "board"
board.mkdir(exist_ok=True)
(board / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report))
