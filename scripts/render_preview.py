"""เรนเดอร์ภาพตัวอย่างด้วย CPU: python scripts/render_preview.py <ไฟล์.blend> <ชื่อกล้อง> <ภาพ.png> [samples]"""
import sys
from pathlib import Path

import bpy

src, cam, dst = sys.argv[1:4]
bpy.ops.wm.open_mainfile(filepath=str(Path(src).resolve()))
s = bpy.context.scene
s.camera = bpy.data.objects[cam]
s.render.engine = "CYCLES"
s.cycles.device, s.cycles.samples, s.cycles.max_bounces = "CPU", int(sys.argv[4]) if len(sys.argv) > 4 else 24, 3
s.cycles.use_denoising = False
s.view_settings.view_transform = "Standard"
s.render.filepath = str(Path(dst).resolve())
bpy.ops.render.render(write_still=True)
