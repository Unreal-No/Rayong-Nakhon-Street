"""ตรวจไฟล์ .blend: อาคารครบ ตำแหน่งตรงกับข้อมูลดิบ ความสูงตรง ผนังหันออก

ใช้: python scripts/check_blend.py output/rayong_paknam.blend   (ต้องมี pip install bpy pyproj shapely)
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from pyproj import Transformer
from shapely.geometry import Polygon, shape

ROOT = Path(__file__).resolve().parent.parent
bpy.ops.wm.open_mainfile(filepath=str(Path(sys.argv[1]).resolve()))
city = json.loads((ROOT / "data/processed/city.json").read_text(encoding="utf-8"))
raw = {f["properties"]["id"]: shape(f["geometry"]) for f in
       json.loads((ROOT / "data/raw/buildings.geojson").read_text(encoding="utf-8"))["features"]}
back = Transformer.from_crs(city["crs"], "EPSG:4326", always_xy=True)
utm = Transformer.from_crs("EPSG:4326", city["crs"], always_xy=True)
ox, oy = city["origin_utm"]
seen, worst, bad_h, bad_n = set(), 0.0, 0, 0
for ob in bpy.data.objects:
    if not ob.name.startswith("bld_"):
        continue
    me = ob.data
    ids = [a.value for a in me.attributes["building_index"].data]
    for f, i in zip(me.polygons, ids):
        b = city["buildings"][i]
        if f.normal.z > 0.5:  # หลังคา: มีหน้าเดียวต่ออาคาร
            assert i not in seen, f"หลังคาซ้ำ {b['id']}"
            seen.add(i)
            pts = [ob.matrix_world @ me.vertices[v].co for v in f.vertices]
            bad_h += abs(pts[0].z - b["height"]) > 0.01
            c = Polygon([(p.x, p.y) for p in pts]).centroid
            lon, lat = back.transform(c.x + ox, c.y + oy)
            if "#" not in b["id"]:
                r = raw[b["id"]].centroid
                rx, ry = utm.transform(r.x, r.y)
                px, py = utm.transform(lon, lat)
                worst = max(worst, float(np.hypot(px - rx, py - ry)))
        elif f.normal.z < -0.5:
            bad_n += 1
print(f"roofs {len(seen)}/{len(city['buildings'])}  max centroid error {worst:.2f} m  bad height {bad_h}  flipped {bad_n}")
sys.exit(not (len(seen) == len(city["buildings"]) and worst < 1.0 and not bad_h and not bad_n))
