"""สร้างเมืองกล่องปากน้ำระยอง-แหลมเจริญ จาก data/processed/city.json

ใน Blender : แท็บ Scripting > Open ไฟล์นี้ > Run Script (ฉากใหม่ชื่อ Rayong จะถูกสร้าง ไม่ลบงานเดิม)
Command line: blender -b --factory-startup -P blender/build_city.py -- output/rayong_paknam.blend
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

COLORS = {
    "water": (0.10, 0.34, 0.45), "ground": (0.42, 0.45, 0.30), "sand": (0.80, 0.68, 0.45),
    "roads": (0.16, 0.16, 0.17), "breakwater": (0.33, 0.32, 0.30), "landmark": (0.9, 0.05, 0.05),
    "house": (0.78, 0.66, 0.50), "shophouse": (0.72, 0.52, 0.40), "shed": (0.45, 0.42, 0.38),
    "warehouse": (0.50, 0.58, 0.64), "apartment": (0.75, 0.73, 0.68), "school": (0.85, 0.72, 0.42),
    "religious": (0.85, 0.35, 0.10), "roof": (0.48, 0.20, 0.12),
}
KINDS = ["house", "shophouse", "shed", "warehouse", "apartment", "school", "religious"]


def script_dir(file):
    """หาโฟลเดอร์สคริปต์ ทั้งตอนรันจากแท็บ Scripting และจาก command line"""
    text = getattr(getattr(bpy.context, "space_data", None), "text", None)
    return Path(bpy.path.abspath(text.filepath) if text and text.filepath else file).resolve().parent


def save_scene(scene, out):
    """บันทึกเฉพาะฉากนี้ (ใช้ในโหมด command line ที่เริ่มจากไฟล์ว่าง)"""
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    for s in [s for s in bpy.data.scenes if s != scene]:
        bpy.data.scenes.remove(s)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    print("saved", out)


def material(name):
    m = bpy.data.materials.get("RY_" + name) or bpy.data.materials.new("RY_" + name)
    rgba = (*COLORS[name], 1.0)
    m.diffuse_color = rgba
    if not m.node_tree:
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = 0.25 if name == "water" else 0.85
    return m


def add_mesh(name, verts, faces, mats, coll, mat_idx=None, ids=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(material(m))
    if mat_idx:
        me.polygons.foreach_set("material_index", mat_idx)
    if ids:  # ลำดับอาคารใน city.json ใช้ย้อนกลับไปหาข้อมูลเดิมได้
        me.attributes.new("building_index", "INT", "FACE").data.foreach_set("value", ids)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def camera(scene, coll, name, loc, target, lens):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, 0.5, 12000
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(cam)
    return cam


def build(city, keep=None):
    """keep = เซตลำดับอาคารที่จะสร้าง (None = ทั้งหมด)"""
    scene = bpy.data.scenes.new("Rayong")
    scene.unit_settings.system = "METRIC"

    def coll(name):
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        return c

    base, blds, marks, rig = coll("01_Ground"), coll("02_Buildings"), coll("03_Landmarks"), coll("04_Cameras_Light")

    x0, y0, x1, y1 = city["extent"]
    pad = 3000  # น้ำยื่นเลยขอบ เพื่อให้เห็นเส้นขอบฟ้าทะเล
    add_mesh("water", [(x0 - pad, y0 - pad, -1), (x1 + pad, y0 - pad, -1), (x1 + pad, y1, -1), (x0 - pad, y1, -1)],
             [(0, 1, 2, 3)], ["water"], base)
    for name, z in (("ground", 0.0), ("sand", 0.08), ("roads", 0.2), ("breakwater", 1.2)):
        s = city["surfaces"][name]
        add_mesh(name, [(x, y, z) for x, y in s["verts"]], s["tris"], [name], base)

    size, tiles = city["tile_size_m"], defaultdict(list)
    for i, b in enumerate(city["buildings"]):
        if keep is not None and i not in keep:
            continue
        cx = sum(p[0] for p in b["ring"]) / len(b["ring"])
        cy = sum(p[1] for p in b["ring"]) / len(b["ring"])
        tiles[math.floor((cx - x0) / size), math.floor((cy - y0) / size)].append((i, b))
    for (tx, ty), items in sorted(tiles.items()):
        verts, faces, mi, ids = [], [], [], []
        for i, b in items:
            n, s, ring = len(b["ring"]), len(verts), b["ring"]
            low = -1.5 if b.get("over_water") else -0.2
            verts += [(x, y, low) for x, y in ring] + [(x, y, b["height"]) for x, y in ring]
            faces += [(s + k, s + (k + 1) % n, s + n + (k + 1) % n, s + n + k) for k in range(n)]
            faces.append(tuple(range(s + n, s + 2 * n)))
            mi += [KINDS.index(b["kind"])] * n + [len(KINDS)]
            ids += [i] * (n + 1)
        add_mesh(f"bld_x{tx:02d}_y{ty:02d}", verts, faces, [*KINDS, "roof"], blds, mi, ids)

    for m in city["landmarks"]:
        ob = bpy.data.objects.new("LM_" + m["name"], None)
        ob.empty_display_type, ob.empty_display_size = "SINGLE_ARROW", 40
        ob.location = (*m["xy"], 0)
        ob["status"] = m["status"]
        marks.objects.link(ob)

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 2.2, (math.radians(48), 0, math.radians(35))
    rig.objects.link(sun)
    scene.camera = camera(scene, rig, "CAM_Aerial_RiverMouth", (1250, -950, 420), (150, 450, 0), 28)
    camera(scene, rig, "CAM_Top", (0, 0, 6000), (0, 0.01, 0), 36)
    world = bpy.data.worlds.new("RY_Sky")
    world.color = (0.45, 0.68, 0.95)
    if not world.node_tree:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.45, 0.68, 0.95, 1)
        bg.inputs["Strength"].default_value = 0.6
    scene.world = world
    scene.render.resolution_x, scene.render.resolution_y, scene.render.fps = 1280, 704, 24
    return scene


if __name__ == "__main__":
    ROOT = script_dir(__file__).parent
    data = json.loads((ROOT / "data/processed/city.json").read_text(encoding="utf-8"))
    sc = build(data)
    if bpy.context.window:
        bpy.context.window.scene = sc
    print("Rayong:", len(data["buildings"]), "buildings,", len(sc.objects), "objects")
    if "--" in sys.argv:
        save_scene(sc, sys.argv[sys.argv.index("--") + 1])
