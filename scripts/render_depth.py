"""เรนเดอร์วิดีโอ depth สำหรับ ControlNet (ใกล้ = ขาว, ไกล/ฟ้า = ดำ) ใช้ CPU ได้

python scripts/render_depth.py output/street_taksin.blend CAM_Street_Dolly shots/shot01
หรือ blender -b --factory-startup -P scripts/render_depth.py -- <blend> <กล้อง> <โฟลเดอร์>

ใช้สเกลเดียวกันทุกเฟรม จึงไม่กะพริบ: ค่า = (NEAR / ระยะ) ^ GAMMA
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy

NEAR, GAMMA, SAMPLES = 3.0, 0.6, 8


def depth_material():
    m = bpy.data.materials.new("DEPTH")
    if not m.node_tree:
        m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    cam, div, pw = t.nodes.new("ShaderNodeCameraData"), t.nodes.new("ShaderNodeMath"), t.nodes.new("ShaderNodeMath")
    emit, out = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
    div.operation, div.use_clamp, div.inputs[0].default_value = "DIVIDE", True, NEAR
    pw.operation, pw.inputs[1].default_value = "POWER", GAMMA
    t.links.new(cam.outputs["View Z Depth"], div.inputs[1])
    t.links.new(div.outputs[0], pw.inputs[0])
    t.links.new(pw.outputs[0], emit.inputs["Color"])
    t.links.new(emit.outputs[0], out.inputs["Surface"])
    return m


def main(blend, cam, dst):
    dst = Path(dst).resolve()
    dst.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(blend).resolve()))
    s = bpy.context.scene
    s.camera = bpy.data.objects[cam]
    s.view_layers[0].material_override = depth_material()
    s.world = None
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples, s.cycles.max_bounces = "CPU", SAMPLES, 0
    s.cycles.use_denoising = s.cycles.use_adaptive_sampling = False
    s.render.use_persistent_data = True
    s.display_settings.display_device, s.view_settings.view_transform = "sRGB", "Raw"
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "BW"
    with tempfile.TemporaryDirectory() as tmp:
        s.render.filepath = f"{tmp}/d_"
        bpy.ops.render.render(animation=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(s.render.fps), "-start_number", str(s.frame_start),
                        "-i", f"{tmp}/d_%04d.png", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p",
                        str(dst / "depth.mp4")], check=True)
    print("saved", dst / "depth.mp4", s.frame_end - s.frame_start + 1, "frames")


if __name__ == "__main__":
    main(*(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:4]))
