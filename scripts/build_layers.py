"""แปลงข้อมูลดิบ (WGS84) เป็นพิกัดเมตรรอบจุดกำเนิด และประมาณความสูงอาคาร

ใช้: python scripts/build_layers.py
ผลลัพธ์: data/processed/city.json  (x = ตะวันออก, y = เหนือ, หน่วยเมตร, UTM 47N ลบจุดกำเนิด)
"""
import json
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
TF = Transformer.from_crs("EPSG:4326", CFG["crs"], always_xy=True)
OX, OY = TF.transform(*CFG["origin"])

# ความกว้างผิวถนนโดยประมาณ (เมตร) เพราะข้อมูลต้นทางไม่มีความกว้าง
ROAD_WIDTH = {"primary": 11, "tertiary": 8, "unclassified": 6, "residential": 5, "service": 4,
              "unknown": 4, "track": 3, "path": 2, "footway": 2}
CANAL_WIDTH = 6
FLOOR_M = 3.2


def to_local(g):
    def f(c):
        x, y = TF.transform(c[:, 0], c[:, 1])
        return np.column_stack([x - OX, y - OY])
    return shapely.transform(g, f)


def load(name):
    fc = json.loads((ROOT / f"data/raw/{name}.geojson").read_text(encoding="utf-8"))
    return [(f["properties"], to_local(shape(f["geometry"]))) for f in fc["features"]]


def pick(key, options):
    """สุ่มแบบคงที่จาก id: รันกี่ครั้งก็ได้ผลเดิม"""
    return options[zlib.crc32(key.encode()) % len(options)]


def classify(p, area, elong, road_dist):
    """คืน (ชนิด, จำนวนชั้น, ที่มา) - เป็นการเดาจากรูปผัง ไม่ใช่ค่าที่วัดจริง"""
    sub, cls, key = p.get("subtype"), p.get("class"), p["id"]
    kind = {"religious": "religious", "education": "school"}.get(sub)
    if kind is None:
        if cls == "apartments":
            kind = "apartment"
        elif cls == "house":
            kind = "house"
        elif area < 25:
            kind = "shed"
        elif area >= 700:
            kind = "warehouse"
        elif elong >= 2.2 and area >= 120:
            kind = "shophouse"
        elif road_dist < 15 and area >= 60:
            kind = "shophouse"
        else:
            kind = "house"
    if p.get("num_floors"):
        return kind, int(p["num_floors"]), "source"
    floors = pick(key, {"shed": [1], "house": [1, 1, 2, 2], "shophouse": [2, 2, 3, 3], "warehouse": [2],
                        "apartment": [4], "school": [2, 3], "religious": [2]}[kind])
    return kind, floors, "estimated"


def mesh(g):
    """แตกพื้นที่เป็นสามเหลี่ยม เพื่อให้ฝั่ง Blender ไม่ต้องพึ่งไลบรารีเพิ่ม"""
    index, verts, tris = {}, [], []
    for part in shapely.get_parts(g):
        if part.geom_type != "Polygon" or part.area < 0.01:
            continue
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(part)):
            ring = shapely.geometry.polygon.orient(t).exterior.coords[:3]
            tri = []
            for x, y in ring:
                k = (round(x, 2), round(y, 2))
                if k not in index:
                    index[k] = len(verts)
                    verts.append(k)
                tri.append(index[k])
            if len(set(tri)) == 3:
                tris.append(tri)
    return {"verts": verts, "tris": tris}


def main():
    roads, water, land = load("roads"), load("water"), load("land")
    area_box = to_local(shapely.segmentize(shapely.box(*CFG["bbox"]), 0.001))

    rivers = [g for p, g in water if g.area and p["subtype"] not in ("ocean", "physical")]
    canals = [g.buffer(CANAL_WIDTH / 2) for p, g in water if not g.area and p["subtype"] in ("canal", "stream")]
    inland = shapely.union_all(rivers + canals)
    ground = shapely.union_all([g for p, g in land if p["subtype"] == "land"]).difference(inland)
    sand = shapely.union_all([g for p, g in land if p["subtype"] == "sand"]).intersection(ground)
    # ถนนที่ข้ามน้ำยังคงไว้เป็นแถบสะพานแบนๆ
    paved = shapely.union_all([g.buffer(ROAD_WIDTH.get(p.get("class"), 4) / 2, cap_style="flat", join_style="round",
                                        quad_segs=2) for p, g in roads]).intersection(area_box)
    walls = shapely.union_all([g.buffer(5) for p, g in load("infrastructure") if p.get("class") == "breakwater"])

    main_roads = shapely.union_all([g for p, g in roads if p.get("class") in ("primary", "tertiary")])
    shapely.prepare(ground)
    out, stats = [], Counter()
    for p, g in load("buildings"):
        for i, part in enumerate(x for x in shapely.get_parts(shapely.make_valid(g)) if x.geom_type == "Polygon"):
            part = shapely.geometry.polygon.orient(part.simplify(0.15))
            if part.area < 4:
                stats["skipped_tiny"] += 1
                continue
            stats["holes_filled"] += len(part.interiors)
            box = shapely.minimum_rotated_rectangle(part).exterior.coords
            a, b = (shapely.Point(box[k]).distance(shapely.Point(box[k + 1])) for k in (0, 1))
            kind, floors, src = classify(p, part.area, max(a, b) / max(min(a, b), 0.1), part.distance(main_roads))
            height = float(p.get("height") or (7.5 if kind == "warehouse" else 2.6 if kind == "shed"
                                               else floors * FLOOR_M + 0.6))
            b = {"id": p["id"] + (f"#{i}" if i else ""), "kind": kind, "floors": floors, "height": round(height, 1),
                 "height_source": "source" if p.get("height") else src,
                 "ring": [[round(x, 2), round(y, 2)] for x, y in part.exterior.coords[:-1]]}
            if p.get("name"):
                b["name"] = p["name"]
            if not ground.intersects(part.centroid):
                b["over_water"] = True
                stats["over_water"] += 1
            out.append(b)
            stats[kind] += 1
            stats["height_" + b["height_source"]] += 1

    marks = json.loads((ROOT / "data/landmarks.json").read_text(encoding="utf-8"))
    for m in marks:
        x, y = TF.transform(*m["lonlat"])
        m["xy"] = [round(x - OX, 2), round(y - OY, 2)]
    city = {"area": CFG["area"], "crs": CFG["crs"], "origin_lonlat": CFG["origin"],
            "origin_utm": [round(OX, 3), round(OY, 3)], "tile_size_m": CFG["tile_size_m"],
            "extent": [round(v, 2) for v in area_box.bounds],
            "surfaces": {"ground": mesh(ground), "sand": mesh(sand), "roads": mesh(paved), "breakwater": mesh(walls)},
            "landmarks": marks, "buildings": out}
    dst = ROOT / "data/processed/city.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(city, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("buildings", len(out), dict(stats))
    print("ground km2", round(ground.area / 1e6, 2), "paved km2", round(paved.area / 1e6, 3), "extent", city["extent"])


if __name__ == "__main__":
    main()
