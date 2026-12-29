"""วาดผังถนนพร้อมหมายเลขตึก: python scripts/street_plan.py  -> docs/street_plan.png (ต้องมี matplotlib และฟอนต์ไทย)"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from pyproj import Transformer

from build_layers import CFG, ROOT

st = json.loads((ROOT / "data/processed/street.json").read_text(encoding="utf-8"))
ox, oy = json.loads((ROOT / "data/processed/city.json").read_text(encoding="utf-8"))["origin_utm"]
back = Transformer.from_crs(CFG["crs"], "EPSG:4326", always_xy=True)
thai = [f.name for f in font_manager.fontManager.ttflist if any(k in f.name for k in ("Thai", "Loma", "Garuda", "Sarabun", "Waree"))]
plt.rcParams["font.family"] = [*sorted(set(thai))[:1], "DejaVu Sans"]


def lonlat(u):
    x, y = (st["origin"][i] + st["dir"][i] * u for i in (0, 1))
    return back.transform(x + ox, y + oy)


half = st["length"] / 2
fig, axes = plt.subplots(2, 1, figsize=(10, 13))
for ax, (a, b) in zip(axes, ((-8, half + 4), (half - 4, st["length"] + 8))):
    ax.axhspan(-st["edge"], st["edge"], color="#cfcdc6")
    ax.axhspan(-st["road_half"], st["road_half"], color="#55565a")
    for side, gaps in st["gaps"].items():
        for g0, g1 in gaps:
            y = sorted((int(side) * st["road_half"], int(side) * 24))
            ax.fill_between([g0, g1], *y, color="#55565a")
            if a < (g0 + g1) / 2 < b:
                ax.text((g0 + g1) / 2, int(side) * 15, "ซอย", color="white", ha="center", va="center", rotation=90, fontsize=13)
    for r in st["front"]:
        lo, hi = max(r["u0"], a), min(r["u1"], b)
        if hi - lo < 2:
            continue
        y0, y1 = sorted((r["side"] * r["front"], r["side"] * min(r["back"], 24)))
        ax.fill_between([r["u0"], r["u1"]], y0, y1, color="#e9b872" if r["side"] > 0 else "#8fc1b5", ec="#333", lw=1.5)
        ax.text((lo + hi) / 2, r["side"] * (r["front"] + 6), r["label"], ha="center", va="center", fontsize=20, weight="bold")
        ax.text((lo + hi) / 2, r["side"] * (r["front"] + 10), f"{r['u1'] - r['u0']:.0f} ม.", ha="center", va="center", fontsize=11)
    ax.text((a + b) / 2, 0, f"{st['name']}   →", color="white", ha="center", va="center", fontsize=14)
    ax.text(a + 1, 26, "ฝั่ง L: ด้านแม่น้ำ (ทิศใต้)", fontsize=13, va="center")
    ax.text(a + 1, -26, "ฝั่ง R: ทิศเหนือ", fontsize=13, va="center")
    ax.set(xlim=(a, b), ylim=(-29, 29), aspect="equal", xlabel="ระยะจากจุดเริ่ม (เมตร) เดินไปทางตะวันตก", yticks=[])
    ax.invert_yaxis() if st["normal"][1] > 0 else None
fig.suptitle("ผังหมายเลขตึก: ครึ่งแรก (บน) และครึ่งหลัง (ล่าง)", fontsize=17)
fig.tight_layout()
fig.savefig(ROOT / "docs/street_plan.png", dpi=110)
for u in (0, half, st["length"]):
    lon, lat = lonlat(u)
    print(f"{u:5.0f} m  {lat:.6f},{lon:.6f}")
