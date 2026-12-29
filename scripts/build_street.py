"""เตรียมข้อมูลถนนต้นแบบ: หาแถวตึกหน้าถนน จัดให้ขนานถนน และเล็มส่วนที่ล้ำทางเท้า

ใช้: python scripts/build_street.py   (หลัง build_layers.py)
ผลลัพธ์: data/processed/street.json  (u = ระยะตามถนน, d = ระยะจากกึ่งกลางถนน, หน่วยเมตร)
"""
import json

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box

from build_layers import CFG, ROAD_WIDTH, ROOT, load

S = CFG["street"]
A, Z = np.array(S["from"], float), np.array(S["to"], float)
LENGTH = float(np.hypot(*(Z - A)))
U = (Z - A) / LENGTH
N = np.array([-U[1], U[0]])  # ซ้ายมือเมื่อเดินจาก from ไป to
EDGE = S["road_half_width_m"] + S["sidewalk_m"]
MARGIN, REACH, NEAR = 25, 14, 420


def to_street(g):
    return shapely.transform(g, lambda c: np.column_stack([(c - A) @ U, (c - A) @ N]))


def aligned(poly, side):
    """สี่เหลี่ยมขนานถนน (u0, u1, front, back) หรือ None ถ้าอาคารเอียงเกิน 20 องศา"""
    r = np.array(shapely.minimum_rotated_rectangle(poly).exterior.coords)
    e = [r[1] - r[0], r[2] - r[1]]
    e.sort(key=lambda v: -abs(v[0]) / np.hypot(*v))
    if abs(e[0][0]) / np.hypot(*e[0]) < np.cos(np.radians(20)):
        return None
    w, dep, c = np.hypot(*e[0]), np.hypot(*e[1]), poly.centroid
    d = c.y * side
    return [c.x - w / 2, c.x + w / 2, d - dep / 2, d + dep / 2]


def main():
    city = json.loads((ROOT / "data/processed/city.json").read_text(encoding="utf-8"))
    polys = [to_street(Polygon(b["ring"])) for b in city["buildings"]]
    rows = []
    for side in (1, -1):
        cand = []
        for i, (b, p) in enumerate(zip(city["buildings"], polys)):
            u0, v0, u1, v1 = p.bounds
            near = min(v0 * side, v1 * side)
            if p.centroid.y * side < 0 or near > REACH or u1 < -MARGIN or u0 > LENGTH + MARGIN or p.area < 25:
                continue
            r = aligned(p, side)
            if r:
                cand.append((r[2], i, b, r))
        front = []
        for _, i, b, r in sorted(cand, key=lambda c: c[0]):
            hidden = sum(max(0, min(r[1], q["u1"]) - max(r[0], q["u0"])) for q in front)
            if hidden > 0.5 * (r[1] - r[0]):
                continue  # อยู่แถวหลัง คงเป็นกล่องไว้
            for q in front:  # แบ่งเขตกับหลังข้างๆ ไม่ให้ซ้อนกัน
                if q["u0"] < r[1] and r[0] < q["u1"]:
                    if (r[0] + r[1]) < (q["u0"] + q["u1"]):
                        r[1] = q["u0"]
                    else:
                        r[0] = q["u1"]
            trim = max(0.0, EDGE - r[2])
            r[2] += trim
            if r[1] - r[0] < 2.5 or r[3] - r[2] < 4:
                continue
            front.append({"index": i, "side": side, "u0": r[0], "u1": r[1], "front": r[2], "back": r[3],
                          "floors": max(2, b["floors"]) if b["kind"] == "warehouse" else b["floors"],
                          "kind": b["kind"], "trim": trim})
        rows += front

    built = shapely.union_all([box(r["u0"], min(r["front"] * r["side"], r["back"] * r["side"]), r["u1"],
                                   max(r["front"] * r["side"], r["back"] * r["side"])) for r in rows])
    street = box(-MARGIN, -EDGE, LENGTH + MARGIN, EDGE)
    mid, used, keep, dropped = shapely.Point(LENGTH / 2, 0), {r["index"] for r in rows}, [], []
    for i, p in enumerate(polys):
        if i in used or p.distance(mid) > NEAR:
            continue
        if p.intersects(street) or p.intersection(built).area > 0.3 * p.area:
            dropped.append(i)
        else:
            keep.append(i)

    # ช่องเปิดทางเท้าตรงปากซอย
    gaps, axis = {"1": [], "-1": []}, LineString([(-MARGIN, 0), (LENGTH + MARGIN, 0)])
    for p, g in load("roads"):
        g = to_street(g)
        if p.get("name") == S["name"] or g.distance(axis) > REACH:
            continue
        for side in (1, -1):
            hit = g.buffer(ROAD_WIDTH.get(p.get("class"), 4) / 2).intersection(
                shapely.transform(axis, lambda c: c + [0, side * (EDGE + 1)]))
            for part in shapely.get_parts(hit):
                if 1 < part.length < 20:
                    gaps[str(side)].append([round(part.bounds[0], 2), round(part.bounds[2], 2)])
    for side, letter in ((1, "L"), (-1, "R")):  # หมายเลขตึกเรียงตามถนน ใช้อ้างใน data/street_overrides.json
        for k, r in enumerate(sorted((r for r in rows if r["side"] == side), key=lambda r: r["u0"]), 1):
            r["label"] = f"{letter}{k}"
    for r in rows:
        for k in ("u0", "u1", "front", "back", "trim"):
            r[k] = round(float(r[k]), 2)
    out = {"name": S["name"], "origin": A.tolist(), "dir": U.tolist(), "normal": N.tolist(), "length": round(LENGTH, 2),
           "margin": MARGIN, "road_half": S["road_half_width_m"], "edge": EDGE, "gaps": gaps,
           "front": sorted(rows, key=lambda r: (r["side"], r["u0"])), "keep": keep, "dropped": dropped}
    (ROOT / "data/processed/street.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    t = [r["trim"] for r in rows]
    print(f"{S['name']} {LENGTH:.0f} m: front {len(rows)}, context {len(keep)}, dropped {len(dropped)}, "
          f"trimmed {sum(x > 0 for x in t)} (max {max(t):.1f} m), gaps {gaps}")


if __name__ == "__main__":
    main()
