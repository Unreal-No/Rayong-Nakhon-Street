"""สร้างถนนต้นแบบแบบมีรายละเอียด (ตึกแถว ทางเท้า เสาไฟ รถ) วางบนเมืองกล่องรอบๆ

ใน Blender : แท็บ Scripting > Open ไฟล์นี้ > Run Script
Command line: blender -b --factory-startup -P blender/build_street.py -- output/street_taksin.blend

หน้าตาอาคารเป็นตึกแถวไทยทั่วไปที่สุ่มแบบคงที่ ยังไม่ได้อิงรูปถ่ายจริง
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh  # ต้องอยู่หลัง bpy เมื่อใช้ bpy แบบ pip
from mathutils import Vector

_text = getattr(getattr(bpy.context, "space_data", None), "text", None)
sys.path.insert(0, str(Path(bpy.path.abspath(_text.filepath) if _text and _text.filepath else __file__).resolve().parent))
import build_city as bc  # noqa: E402

bc.COLORS.update({
    "w_cream": (.78, .68, .50), "w_white": (.80, .78, .72), "w_mint": (.42, .62, .50), "w_blue": (.12, .32, .58),
    "w_pink": (.74, .48, .42), "w_yellow": (.80, .62, .28), "w_grey": (.55, .54, .50),
    "wood": (.22, .10, .05), "glass": (.10, .16, .20), "alu": (.62, .64, .64), "inside": (.07, .05, .04),
    "shutter_green": (.08, .26, .20), "shutter_grey": (.42, .44, .45), "shutter_brown": (.20, .11, .07),
    "awn_green": (.10, .42, .30), "awn_orange": (.82, .26, .08), "awn_blue": (.12, .28, .58), "awn_white": (.88, .85, .78),
    "awn_yellow": (.85, .58, .12), "sign_red": (.60, .06, .05), "sign_wood": (.30, .15, .07), "sign_white": (.85, .84, .80),
    "roof_rust": (.40, .16, .08), "roof_teal": (.18, .40, .40), "roof_tile": (.62, .22, .09), "roof_grey": (.42, .42, .40),
    "concrete": (.52, .51, .48), "asphalt": (.17, .17, .18), "line": (.85, .84, .78), "yard": (.42, .41, .38),
    "metal": (.30, .31, .32), "wire": (.03, .03, .03), "tyre": (.03, .03, .03), "pot": (.50, .20, .10),
    "leaf": (.10, .34, .08), "leaf2": (.22, .46, .12), "trunk": (.24, .16, .10), "flower": (.75, .12, .32),
    "car_blue": (.06, .18, .50), "car_red": (.60, .06, .06), "car_white": (.82, .82, .80), "tank": (.20, .40, .66),
    "skin": (.62, .40, .27), "cloth_a": (.70, .30, .32), "cloth_b": (.85, .85, .88), "cloth_c": (.25, .40, .65),
})
WALLS = ["w_cream", "w_cream", "w_white", "w_mint", "w_blue", "w_pink", "w_yellow", "w_grey"]
AWNINGS = ["awn_green", "awn_orange", "awn_blue", "awn_yellow"]
FRAMES, FPS = 107, 24  # Tela/MiniMax-H3 รับจำนวนเฟรมแบบ 17k+5 ที่ 24 fps
BASE, GF, UF = 0.4, 3.6, 3.1  # ระดับทางเท้า, สูงชั้นล่าง, สูงชั้นบน


class Kit:
    """สะสมชิ้นส่วนตันในพิกัดถนน (u ตามถนน, d ห่างจากกึ่งกลาง, z) แล้วรวมเป็น mesh เดียว"""

    def __init__(self, st, side=1):
        self.o, self.u, self.n = Vector(st["origin"]), Vector(st["dir"]), Vector(st["normal"]) * side
        self.verts, self.faces, self.mi, self.mats = [], [], [], []

    def pt(self, u, d, z):
        p = self.o + self.u * u + self.n * d
        return (p.x, p.y, z)

    def solid(self, pts, faces, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        s = len(self.verts)
        self.verts += [self.pt(*p) for p in pts]
        self.faces += [tuple(s + i for i in f) for f in faces]
        self.mi += [self.mats.index(mat)] * len(faces)

    def hexa(self, low, high, mat):
        self.solid([*low, *high], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def box(self, u0, u1, d0, d1, z0, z1, mat):
        q = [(u0, d0), (u1, d0), (u1, d1), (u0, d1)]
        self.hexa([(*p, z0) for p in q], [(*p, z1) for p in q], mat)

    def slab(self, u0, u1, d0, z0, d1, z1, t, mat):
        """แผ่นเอียงจาก (d0, z0) ไป (d1, z1) หนา t"""
        q = [(u0, d0, z0), (u1, d0, z0), (u1, d1, z1), (u0, d1, z1)]
        self.hexa(q, [(u, d, z + t) for u, d, z in q], mat)

    def tube(self, a, b, r, mat, seg=8, r2=None):
        a, b = Vector(a), Vector(b)
        w = (b - a).normalized()
        x = w.orthogonal().normalized()
        y = w.cross(x)
        ring = [x * math.cos(2 * math.pi * k / seg) + y * math.sin(2 * math.pi * k / seg) for k in range(seg)]
        pts = [tuple(a + v * r) for v in ring] + [tuple(b + v * (r if r2 is None else r2)) for v in ring]
        self.solid(pts, [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]
                   + [tuple(reversed(range(seg))), tuple(range(seg, 2 * seg))], mat)

    def blob(self, u, d, z, r, mat, rng):
        """พุ่มใบไม้ทรงกลมหยาบ"""
        seg, rows, pts = 7, 4, [(u, d, z - r * .8)]
        for i in range(1, rows):
            t = math.pi * i / rows
            for k in range(seg):
                a, q = 2 * math.pi * (k + i / 2) / seg, r * rng.uniform(.82, 1.15)
                pts.append((u + q * math.sin(t) * math.cos(a), d + q * math.sin(t) * math.sin(a), z - q * .8 * math.cos(t)))
        pts.append((u, d, z + r * .85))
        top, f = len(pts) - 1, []
        for k in range(seg):
            m = (k + 1) % seg
            f.append((0, 1 + m, 1 + k))
            for i in range(rows - 2):
                f.append((1 + i * seg + k, 1 + i * seg + m, 1 + (i + 1) * seg + m, 1 + (i + 1) * seg + k))
            f.append((1 + (rows - 2) * seg + k, 1 + (rows - 2) * seg + m, top))
        self.solid(pts, f, mat)

    def finish(self, name, coll):
        ob = bc.add_mesh(name, self.verts, self.faces, self.mats, coll, self.mi)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
        return ob


def plant(k, u, d, z, rng, size=1.0):
    k.tube((u, d, z), (u, d, z + .35 * size), .15 * size, "pot", 7, .21 * size)
    k.blob(u, d, z + .7 * size, .38 * size, rng.choice(["leaf", "leaf2"]), rng)
    if rng.random() < .3:
        k.blob(u + .1, d, z + .95 * size, .16 * size, "flower", rng)


def windows(k, u0, u1, f, z, style, rng):
    w, mid = u1 - u0, (u0 + u1) / 2
    if style == "band":  # หน้าต่างบานเลื่อนยาว
        k.box(u0 + .4, u1 - .4, f - .06, f + .05, z + .95, z + 2.35, "alu")
        n = max(2, round((w - .8) / .9))
        pane = (w - .9) / n
        for i in range(n):
            a = u0 + .45 + i * pane
            k.box(a + .04, a + pane - .04, f - .08, f, z + 1.02, z + 2.28, "glass")
        return
    if style == "balcony":
        k.box(u0 + .15, u1 - .15, f - 1.0, f, z - .12, z + .04, "concrete")
        for i in range(round((w - .3) / .16) + 1):
            a = u0 + .17 + i * .16
            if a < u1 - .17:
                k.box(a - .015, a + .015, f - .97, f - .94, z, z + .95, "metal")
        k.box(u0 + .15, u1 - .15, f - 1.0, f - .92, z + .95, z + 1.02, "metal")
        k.box(mid - .8, mid + .8, f - .05, f + .05, z + .05, z + 2.25, "wood")
        k.box(mid - .7, mid + .7, f - .07, f, z + .15, z + 2.15, "glass")
        if rng.random() < .6:  # ราวตากผ้า
            k.tube((u0 + .3, f - .5, z + 2.0), (u1 - .3, f - .5, z + 2.0), .015, "metal", 5)
            a = u0 + .5
            while a < u1 - .9:
                c = rng.uniform(.35, .55)
                k.box(a, a + c, f - .51, f - .49, z + rng.uniform(1.15, 1.4), z + 2.0, rng.choice(["cloth_a", "cloth_b", "cloth_c"]))
                a += c + rng.uniform(.08, .3)
        else:
            plant(k, u0 + .5, f - .7, z + .04, rng, .8)
        return
    n = 2 if w > 3 else 1  # หน้าต่างบานไม้เปิด
    for i in range(n):
        c = u0 + w * (i + .5) / n
        k.box(c - .5, c + .5, f - .07, f + .05, z + .85, z + 2.4, "wood")
        k.box(c - .42, c + .42, f - .09, f, z + .93, z + 2.32, "glass")
        k.box(c - .56, c + .56, f - .16, f, z + .75, z + .85, "concrete")
        for s in (-1, 1):
            h = c + s * .5
            q = [(h, f - .08), (h + s * .34, f - .30), (h + s * .34, f - .26), (h, f - .04)]
            k.hexa([(*p, z + .87) for p in q], [(*p, z + 2.38) for p in q], "wood")


def shop_unit(k, u0, u1, f, back, floors, wall, style, roof, rng):
    top = BASE + GF + (floors - 1) * UF
    w = u1 - u0
    # ชั้นล่างร่นเข้าไป 1 ม. ให้เห็นเงาใต้ตึก
    k.box(u0 + .1, u1 - .1, f + 1.0, back - .1, 0, BASE + GF - .3, "inside")
    k.box(u0, u1, f, back, BASE + GF - .3, top, wall)
    for a in (u0, u1 - .22):
        k.box(a, a + .22, f, back, 0, BASE + GF - .3, wall)
    k.box(u0, u1, back - .15, back, 0, BASE + GF - .3, wall)
    k.box(u0, u1, f + .05, f + 1.05, 0, BASE + .08, "concrete")
    if rng.random() < .5:  # ประตูเหล็กยืดปิด
        m = rng.choice(["shutter_green", "shutter_grey", "shutter_brown"])
        k.box(u0 + .22, u1 - .22, f + .35, f + .42, BASE, BASE + 2.75, m)
        for i in range(int((w - .5) / .28)):
            a = u0 + .32 + i * .28
            k.box(a, a + .07, f + .29, f + .36, BASE + .08, BASE + 2.7, m)
        k.box(u0 + .22, u1 - .22, f + .3, f + .45, BASE + 2.75, BASE + GF - .3, wall)
    else:  # ร้านเปิด
        for i in range(rng.randint(2, 4)):
            a = u0 + .4 + i * (w - 1.2) / 4
            k.box(a, a + rng.uniform(.4, .7), f + .5, f + .95, BASE, BASE + rng.uniform(.5, 1.5),
                  rng.choice(["wood", "sign_white", "awn_blue", "pot", "alu"]))
        k.box(u0 + .22, u1 - .22, f + .1, f + .5, BASE + 2.8, BASE + GF - .3, "metal")
    for fl in range(1, floors):
        z = BASE + GF + (fl - 1) * UF
        k.box(u0, u1, f - .14, f + .02, z - .18, z - .02, "concrete")
        windows(k, u0, u1, f, z, style, rng)
        if rng.random() < .45 and style != "balcony":
            a = rng.uniform(u0 + .2, u1 - 1.05)
            k.box(a, a + .8, f - .42, f - .05, z + .12, z + .66, "sign_white")
            k.tube((a + .3, f - .42, z + .39), (a + .3, f - .44, z + .39), .22, "metal", 10)
    if rng.random() < .8:  # กันสาด
        c, z = rng.choice(AWNINGS), BASE + 2.95
        n = max(4, round(w / .45)) if rng.random() < .45 else 1
        for i in range(n):
            a, b = u0 + .1 + (w - .2) * i / n, u0 + .1 + (w - .2) * (i + 1) / n
            m = c if i % 2 == 0 else "awn_white"
            k.slab(a, b, f - .02, z, f - 1.15, z - .5, .04, m)
            k.box(a, b, f - 1.17, f - 1.13, z - .72, z - .46, m)
    if rng.random() < .65:
        k.box(u0 + .35, u1 - .35, f - .12, f, BASE + 3.02, BASE + 3.4, rng.choice(["sign_red", "sign_wood", "sign_white"]))
    if rng.random() < .22:  # ป้ายยื่น
        k.box(u1 - .3, u1 - .2, f - 1.0, f - .1, BASE + GF + .5, BASE + GF + 2.0, rng.choice(["sign_red", "awn_yellow", "awn_blue"]))
    for a in (u0 + .3, u1 - .35):
        if rng.random() < .5:
            plant(k, a, f - .3, BASE, rng, rng.uniform(.8, 1.3))
    depth = back - f
    if roof == "flat":
        for q in ((u0, u1, f, f + .15), (u0, u0 + .1, f, back), (u1 - .1, u1, f, back), (u0, u1, back - .15, back)):
            k.box(*q, top, top + .9, wall)
        if rng.random() < .5:
            k.tube((u0 + 1.2, f + 2.5, top), (u0 + 1.2, f + 2.5, top + 1.6), .55, rng.choice(["tank", "alu"]), 12)
        if rng.random() < .5:
            plant(k, u1 - .8, f + .7, top, rng, 1.8)
    else:
        span = min(depth, 12)
        rise = span / 2 * .42
        a, m, b = f - .5, f + span / 2, f + span
        k.solid([(u0, f, top), (u0, b, top), (u0, m, top + rise), (u1, f, top), (u1, b, top), (u1, m, top + rise)],
                [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], wall)
        k.slab(u0, u1, a, top - .5 * rise / (span / 2), m, top + rise, .1, roof)
        k.slab(u0, u1, b + .3, top - .3 * rise / (span / 2), m, top + rise, .1, roof)


def front_row(st, coll, seed, real):
    """real = ลักษณะจริงต่อหลังจาก data/street_overrides.json ค่าที่ไม่ได้ระบุจะสุ่มแบบคงที่"""
    count = 0
    for r in st["front"]:
        rng = random.Random(f"{seed}-{r['index']}")
        fix = real.get(r["label"], {})
        k = Kit(st, r["side"])
        n = fix.get("units") or max(1, round((r["u1"] - r["u0"]) / 4.2))
        w = (r["u1"] - r["u0"]) / n
        left = 0
        for i in range(n):
            if left == 0:  # แถวยาวมักสร้างคนละรุ่น แบ่งเป็นช่วงละ 2-4 คูหา
                left = rng.randint(2, 4) if n >= 5 else n
                style = fix.get("style") or rng.choice(["wood", "wood", "band", "balcony"])
                roof = fix.get("roof") or rng.choice(["flat", "roof_rust", "roof_teal", "roof_tile", "roof_grey"])
                wall = fix.get("wall") or rng.choice(WALLS)
                floors = fix.get("floors") or max(1, r["floors"] + (rng.choice([0, 0, 1]) if n >= 5 else 0))
            left -= 1
            if "wall" not in fix and rng.random() < .4:  # คูหาที่เจ้าของทาสีใหม่
                wall = rng.choice(WALLS)
            shop_unit(k, r["u0"] + i * w, r["u0"] + (i + 1) * w, r["front"], r["back"], floors, wall, style, roof, rng)
        ob = k.finish(f"shop_{r['label']}", coll)
        ob["building_index"], ob["trimmed_m"], ob["from_reference"] = r["index"], r["trim"], bool(fix)
        count += n
    return count


def in_gap(st, side, u, pad=1.0):
    return any(a - pad < u < b + pad for a, b in st["gaps"][str(side)])


def road(st, coll):
    k, (u0, u1), h, e = Kit(st), (-st["margin"], st["length"] + st["margin"]), st["road_half"], st["edge"]
    k.box(u0, u1, -12, 12, -.3, .24, "yard")
    k.box(u0, u1, -h, h, -.3, .28, "asphalt")
    for side in (1, -1):
        a = u0
        for g0, g1 in [*sorted(st["gaps"][str(side)]), (u1, u1)]:
            if g0 > a:
                k.box(a, g0, *sorted((side * h, side * (e + .3))), 0, BASE, "concrete")
            if g1 > g0:
                k.box(g0, g1, *sorted((side * h, side * 12)), 0, .27, "asphalt")
            a = max(a, g1)
    u = u0 + 2
    while u < u1 - 3:
        k.box(u, u + 2, -.05, .05, .28, .29, "line")
        u += 5
    c = next((g[0] - 5 for g in st["gaps"]["-1"] if 20 < g[0] < 120), 50)
    for i in range(6):  # ทางม้าลาย
        d = -h + .35 + i * (2 * h - .4) / 6
        k.box(c, c + 3, d, d + .5, .28, .295, "line")
    k.finish("street_surface", coll)


def poles(st, coll):
    k, d = Kit(st, -1), st["road_half"] + .35
    spots, u = [], 2.0
    while u < st["length"]:
        spots.append(next(v for v in (u, u + 3, u - 3, u + 6) if not in_gap(st, -1, v)))
        u += 30
    for u in spots:
        k.tube((u, d, 0), (u, d, 9.2), .17, "concrete", 8, .11)
        for z in (8.8, 7.9):
            k.box(u - .05, u + .05, d - .9, d + .9, z, z + .1, "metal")
        k.tube((u + .3, d, 6.4), (u + .3, d, 7.3), .24, "metal", 10)
        k.tube((u, d, 7.4), (u, d - 1.8, 7.9), .04, "metal", 6)
        k.box(u - .1, u + .1, d - 2.4, d - 1.7, 7.86, 7.98, "alu")
    lines = [(-.8, 8.93, .5), (0, 8.93, .55), (.8, 8.93, .5), (-.7, 8.03, .6), (.7, 8.03, .65),
             (.15, 6.3, .8), (.2, 6.1, 1.0), (.12, 5.9, .9), (.22, 5.75, 1.15)]
    ends = [spots[0] - 30, *spots, spots[-1] + 30]
    for a, b in zip(ends, ends[1:]):
        for off, z, sag in lines:
            p = [(a + (b - a) * t / 8, d + off, z - sag * 4 * (t / 8) * (1 - t / 8)) for t in range(9)]
            for q, s in zip(p, p[1:]):
                k.tube(q, s, .022, "wire", 4)
    for r in st["front"]:  # สายเข้าบ้าน
        if r["side"] < 0:
            m = (r["u0"] + r["u1"]) / 2
            s = min(spots, key=lambda v: abs(v - m))
            k.tube((s, d + .15, 6.2), (m, r["front"], BASE + GF + 1.9), .018, "wire", 4)
    k.finish("power_poles", coll)


def wheel(k, u, d, z, r, w):
    k.tube((u, d - w / 2, z), (u, d + w / 2, z), r, "tyre", 12)


def motorbike(k, u, d, mat):
    z = .28
    for a in (-.6, .6):
        wheel(k, u + a, d, z + .28, .28, .1)
    k.hexa([(u - .55, d - .1, z + .4), (u + .2, d - .1, z + .3), (u + .2, d + .1, z + .3), (u - .55, d + .1, z + .4)],
           [(u - .7, d - .14, z + .75), (u + .1, d - .12, z + .68), (u + .1, d + .12, z + .68), (u - .7, d + .14, z + .75)], mat)
    k.box(u - .65, u + .05, d - .13, d + .13, z + .75, z + .84, "tyre")
    k.box(u + .1, u + .45, d - .1, d + .1, z + .3, z + .42, mat)
    k.tube((u + .6, d, z + .28), (u + .38, d, z + 1.0), .05, mat, 6)
    k.tube((u + .36, d - .32, z + 1.02), (u + .36, d + .32, z + 1.02), .02, "metal", 6)


def pickup(k, u, d, mat, songthaew, face=1):
    """รถกระบะ; songthaew = สองแถวมีหลังคา"""
    z, f = .28, face
    def bx(a, b, d0, d1, z0, z1, m):
        k.box(*sorted((u + f * a, u + f * b)), d + d0, d + d1, z + z0, z + z1, m)
    for a in (-1.5, 1.5):
        for s in (-.72, .72):
            wheel(k, u + f * a, d + s, z + .36, .36, .22)
    bx(-2.5, 2.5, -.85, .85, .38, .85, mat)
    bx(1.0, 2.45, -.82, .82, .85, 1.08, mat)
    low = [(u + f * a, d + s, z + .85) for a, s in ((-.6, -.8), (1.25, -.8), (1.25, .8), (-.6, .8))]
    high = [(u + f * a, d + s, z + 1.62) for a, s in ((-.5, -.68), (.6, -.68), (.6, .68), (-.5, .68))]
    k.hexa(low, high, "glass")
    bx(-.5, .6, -.7, .7, 1.6, 1.68, mat)
    if songthaew:
        for a in (-2.4, -.7):
            for s in (-.78, .74):
                bx(a, a + .05, s, s + .05, .85, 2.0, "alu")
        bx(-2.55, -.6, -.88, .88, 2.0, 2.1, mat)
        for s in (-.8, .45):
            bx(-2.4, -.7, s, s + .35, .85, 1.1, "sign_wood")
    else:
        for s in (-.85, .78):
            bx(-2.5, -.65, s, s + .07, .85, 1.12, mat)
        bx(-2.5, -2.42, -.85, .85, .85, 1.12, mat)


def person(k, u, d, z, shirt, trousers, walk=0.0, rng=None):
    """หุ่นคนหยาบ สูงราว 1.65 ม. ให้ AI รู้ว่าตรงนี้มีคน"""
    s = rng.uniform(.93, 1.05)
    hip, neck = z + .82 * s, z + 1.38 * s
    for side, step in ((-.09, walk), (.09, -walk)):
        k.tube((u + step, d + side, z), (u, d + side, hip), .06, trousers, 7, .085)
        k.tube((u - step * .8, d + side * 2.6, z + .8 * s), (u, d + side * 2.1, neck - .04), .035, "skin", 6, .05)
    k.tube((u, d, hip - .05), (u, d, neck), .15, shirt, 9, .18)
    k.tube((u, d, neck), (u, d, neck + .08), .05, "skin", 7)
    k.blob(u, d, neck + .19, .125, "skin", rng)
    k.blob(u - .02, d, neck + .235, .13, "tyre", rng)


def cart(k, u, d):
    for s in (-.4, .4):
        wheel(k, u, d + s, BASE + .3, .3, .05)
    k.box(u - .8, u + .8, d - .38, d + .38, BASE + .45, BASE + 1.0, "alu")
    k.box(u - .75, u + .1, d - .33, d + .33, BASE + 1.0, BASE + 1.45, "glass")
    k.tube((u, d, BASE + 1.0), (u, d, BASE + 2.3), .025, "metal", 6)
    k.tube((u, d, BASE + 2.05), (u, d, BASE + 2.5), 1.25, "awn_orange", 10, .05)


def animate(ob, velocity):
    """เลื่อนด้วยความเร็วคงที่ตลอดช็อต"""
    ob.location = (0, 0, 0)
    ob.keyframe_insert("location", frame=1)
    ob.location = (*(velocity * ((FRAMES - 1) / FPS)), 0)
    ob.keyframe_insert("location", frame=FRAMES)
    linear(ob)


def linear(ob):
    act = ob.animation_data.action
    curves = act.fcurves if hasattr(act, "fcurves") else [c for la in act.layers for st in la.strips
                                                          for bag in st.channelbags for c in bag.fcurves]
    for c in curves:
        for p in c.keyframe_points:
            p.interpolation = "LINEAR"


def life(st, coll, seed):
    rng = random.Random(f"{seed}-life")
    h = st["road_half"]
    for side in (1, -1):
        k = Kit(st, side)
        u = 6.0
        while u < st["length"]:
            if not in_gap(st, side, u, 2):
                for j in range(rng.randint(1, 3)):
                    if not in_gap(st, side, u + j * 1.7, 1.2):
                        motorbike(k, u + j * 1.7, h - .35, rng.choice(["car_red", "car_blue", "tyre", "car_white"]))
            u += rng.uniform(16, 30)
        for u in ((34, 118) if side > 0 else (92, 142)):
            if not in_gap(st, side, u, 2):
                cart(k, u, h + .55)
        k.finish(f"parked_{'L' if side > 0 else 'R'}", coll)
    for side in (1, -1):
        k = Kit(st, side)
        for u, off, walk in ((13, .75, .2), (27, .9, 0), (28, .95, 0), (35.6, .95, 0), (47, .7, .22), (71, .8, .18), (93.5, .95, 0)):
            u += 0 if side > 0 else 6
            if not in_gap(st, side, u, 1):
                person(k, u, h + off, BASE, rng.choice(["cloth_a", "cloth_b", "cloth_c", "awn_yellow"]),
                       rng.choice(["tyre", "wood", "car_blue"]), walk, rng)
        k.finish(f"people_{'L' if side > 0 else 'R'}", coll)
    # รถวิ่ง: (ตำแหน่งเริ่ม, ฝั่งถนน, สี, สองแถว, ความเร็ว ม./วินาที)
    for i, (u, d, mat, bench, speed) in enumerate(((40, 1.6, "car_blue", True, 7.5), (92, -1.6, "car_red", True, -7),
                                                  (122, 1.6, "car_white", False, 6), (150, -1.6, "car_blue", True, -7))):
        k = Kit(st)
        pickup(k, u, d, mat, bench, 1 if speed > 0 else -1)
        animate(k.finish(f"vehicle_{i + 1}", coll), k.u * speed)
    # ต้นไม้ในช่องว่างระหว่างตึก
    for side in (1, -1):
        k, row = Kit(st, side), sorted((r for r in st["front"] if r["side"] == side), key=lambda r: r["u0"])
        for a, b in zip(row, row[1:]):
            gap, u = b["u0"] - a["u1"], (a["u1"] + b["u0"]) / 2
            if gap > 3 and not in_gap(st, side, u, 1.5):
                d, t = st["edge"] + 2.5, rng.uniform(2.6, 3.6)
                k.tube((u, d, 0), (u + .2, d, t + .6), .2, "trunk", 7, .12)
                for _ in range(7):
                    k.blob(u + rng.uniform(-1.4, 1.4), d + rng.uniform(-1.2, 1.4), t + rng.uniform(.6, 2.4),
                           rng.uniform(.9, 1.5), rng.choice(["leaf", "leaf2"]), rng)
        if k.verts:
            k.finish(f"trees_{'L' if side > 0 else 'R'}", coll)


def cameras(st, scene, coll):
    k, frames = Kit(st), FRAMES
    scene.frame_start, scene.frame_end, scene.render.fps = 1, frames, FPS
    dolly = bc.camera(scene, coll, "CAM_Street_Dolly", k.pt(4, 1.0, 2.3), k.pt(60, -.4, 3.4), 24)
    dolly.keyframe_insert("location", frame=1)
    dolly.location = k.pt(32, 1.0, 2.3)
    dolly.keyframe_insert("location", frame=frames)
    linear(dolly)
    bc.camera(scene, coll, "CAM_Street_High", k.pt(-14, -1, 15), k.pt(70, 0, 0), 26)
    scene.camera = dolly


def check_overrides(real, st):
    """แจ้งทันทีถ้าพิมพ์หมายเลขหรือค่าผิด แทนที่จะเงียบแล้วไม่มีผล"""
    allowed = {"wall": set(WALLS), "style": {"wood", "band", "balcony"},
               "roof": {"flat", "roof_rust", "roof_teal", "roof_tile", "roof_grey"}}
    labels = {r["label"] for r in st["front"]}
    for label, fix in real.items():
        if label not in labels:
            raise ValueError(f"ไม่มีตึก {label}")
        for key, v in fix.items():
            ok = key == "note" or (v in allowed[key] if key in allowed else
                                   key in ("floors", "units") and isinstance(v, int) and 1 <= v <= 30)
            if not ok:
                raise ValueError(f"{label}: {key}={v!r} ใช้ไม่ได้")


def build(city, st, real=None, seed="taksin"):
    real = real or {}
    check_overrides(real, st)
    scene = bc.build(city, keep=set(st["keep"]))
    scene.name = "Rayong_Street"

    def coll(name):
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        return c
    units = front_row(st, coll("05_Shophouses"), seed, real)
    street = coll("06_Street")
    road(st, street)
    poles(st, street)
    life(st, street, seed)
    cameras(st, scene, coll("07_Street_Cameras"))
    return scene, units


if __name__ == "__main__":
    ROOT = bc.script_dir(__file__).parent
    read = lambda n: json.loads((ROOT / "data/processed" / n).read_text(encoding="utf-8"))
    sc, units = build(read("city.json"), read("street.json"),
                      json.loads((ROOT / "data/street_overrides.json").read_text(encoding="utf-8")))
    if bpy.context.window:
        bpy.context.window.scene = sc
    faces = sum(len(o.data.polygons) for o in sc.objects if o.type == "MESH")
    print(f"Street: {units} shop units, {len(sc.objects)} objects, {faces} faces")
    if "--" in sys.argv:
        bc.save_scene(sc, sys.argv[sys.argv.index("--") + 1])
