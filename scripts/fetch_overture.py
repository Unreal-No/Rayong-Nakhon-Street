"""ดึงข้อมูลแผนที่จาก Overture Maps (S3 สาธารณะ) เฉพาะกรอบพื้นที่ใน config.json

ใช้: python scripts/fetch_overture.py
ผลลัพธ์: data/raw/<layer>.geojson (WGS84)
"""
import datetime
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import shapely

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
LAYERS = {
    "buildings": ("buildings", "building", ["height", "num_floors", "subtype", "class"]),
    "roads": ("transportation", "segment", ["subtype", "class", "road_surface", "road_flags"]),
    "water": ("base", "water", ["subtype", "class"]),
    "land": ("base", "land", ["subtype", "class"]),
    "land_use": ("base", "land_use", ["subtype", "class"]),
    "land_cover": ("base", "land_cover", ["subtype"]),
    "infrastructure": ("base", "infrastructure", ["subtype", "class", "height"]),
    "places": ("places", "place", ["categories", "confidence"]),
}


def s3():
    kw = dict(anonymous=True, region="us-west-2")
    if os.environ.get("HTTPS_PROXY"):
        kw["proxy_options"] = os.environ["HTTPS_PROXY"]
    if os.environ.get("SSL_CERT_FILE"):
        kw["tls_ca_file_path"] = os.environ["SSL_CERT_FILE"]
    return fs.S3FileSystem(**kw)


def plain(v):
    return v.isoformat() if isinstance(v, (datetime.date, datetime.datetime)) else str(v)


def fetch(name):
    theme, kind, cols = LAYERS[name]
    x0, y0, x1, y1 = CFG["bbox"]
    f = lambda c: pc.field("bbox", c)
    # intersects ไม่ใช่ contained: แม่น้ำ/ทะเล/ถนนที่พาดขอบต้องไม่หาย
    where = (f("xmax") > x0) & (f("xmin") < x1) & (f("ymax") > y0) & (f("ymin") < y1)
    path = f"overturemaps-us-west-2/release/{CFG['overture_release']}/theme={theme}/type={kind}/"
    data = ds.dataset(path, filesystem=s3(), format="parquet")
    have = set(data.schema.names)
    cols = [c for c in cols if c in have]
    names = ["names"] if "names" in have else []
    rows = data.to_table(columns=["id", "geometry", "sources", *names, *cols], filter=where).to_pylist()
    feats = []
    for r in sorted(rows, key=lambda r: r["id"]):
        p = {k: r[k] for k in cols if r[k] is not None}
        p["id"] = r["id"]
        p["source"] = (r["sources"] or [{}])[0].get("dataset")
        if r.get("names"):
            p["name"] = r["names"].get("primary")
        g = shapely.from_wkb(r["geometry"])
        if name not in ("buildings", "places"):
            g = shapely.intersection(shapely.make_valid(g), shapely.box(x0, y0, x1, y1))
            if g.is_empty:
                continue
        g = shapely.set_precision(g, 1e-7, mode="pointwise")
        feats.append({"type": "Feature", "properties": p, "geometry": shapely.geometry.mapping(g)})
    out = ROOT / "data/raw" / f"{name}.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    head = '{"type":"FeatureCollection","features":[\n'
    body = ",\n".join(json.dumps(x, ensure_ascii=False, default=plain, separators=(",", ":")) for x in feats)
    out.write_text(head + body + "\n]}\n", encoding="utf-8")
    return name, len(feats)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as ex:
        for name, n in ex.map(fetch, LAYERS):
            print(f"{name:15} {n}")
