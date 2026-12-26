#!/usr/bin/env python3
"""Tạo gói bản đồ offline theo từng xã/phường Nghệ An.
  - OSM (Protomaps basemap, ODbL): cắt từ file nghean.pmtiles bằng `pmtiles extract --region`.
  - Ảnh vệ tinh Sentinel-2 cloudless 2016 (EOX, CC BY 4.0): tải tile z8–14 phủ xã → mbtiles → pmtiles.
Kết quả: site/osm/<slug>.pmtiles, site/sat/<slug>.pmtiles, site/index.json, site/xa.geojson"""
import json, math, os, sqlite3, subprocess, sys, time, urllib.request, concurrent.futures as cf
from shapely.geometry import shape, box

SRC, OUT = sys.argv[1], sys.argv[2]           # nghean.pmtiles, thư mục site
BUILD = os.environ.get('PM_BUILD', '')
SAT_URL = os.environ.get('SAT_URL', 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg')
SAT_Z = (8, 14)
UA = 'nghean-offline-map/1.0 (Viettel Nghe An field survey tool; github.com/dungbbctel-ops/nghean-offline-map)'
os.makedirs(f'{OUT}/osm', exist_ok=True); os.makedirs(f'{OUT}/sat', exist_ok=True); os.makedirs('cache/sat', exist_ok=True); os.makedirs('tmp', exist_ok=True)
xa = json.load(open('data/xa_nghean.geojson', encoding='utf8'))

def tiles_for(geom, z):
    n = 2 ** z; b = geom.bounds
    def tx(lon): return int((lon + 180) / 360 * n)
    def ty(lat): r = math.radians(lat); return int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n)
    out = []
    for x in range(tx(b[0]), tx(b[2]) + 1):
        for y in range(ty(b[3]), ty(b[1]) + 1):
            lon0 = x / n * 360 - 180; lon1 = (x + 1) / n * 360 - 180
            lat0 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n)))); lat1 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
            if geom.intersects(box(lon0, lat0, lon1, lat1)): out.append((z, x, y))
    return out

SAT_OK = True
def get_tile(t):
    z, x, y = t; p = f'cache/sat/{z}_{x}_{y}.jpg'
    if os.path.exists(p): return t, open(p, 'rb').read()
    for k in range(4):
        try:
            rq = urllib.request.Request(SAT_URL.format(z=z, x=x, y=y), headers={'User-Agent': UA})
            with urllib.request.urlopen(rq, timeout=30) as r: d = r.read()
            open(p, 'wb').write(d); time.sleep(0.05); return t, d
        except Exception as e:
            err = e; time.sleep(1 + k * 2)
    print('  ! tile lỗi', t, err); return t, None

# kiểm tra nguồn ảnh vệ tinh trước
try: _, d = get_tile((8, 202, 112)); SAT_OK = bool(d)
except Exception: SAT_OK = False
print('Sentinel-2:', 'OK' if SAT_OK else 'KHÔNG TẢI ĐƯỢC – bỏ qua ảnh vệ tinh')

idx = []
for i, f in enumerate(xa['features']):
    p = f['properties']; g = shape(f['geometry']); slug = p['slug']
    reg = f'tmp/{slug}.geojson'; json.dump({'type': 'FeatureCollection', 'features': [f]}, open(reg, 'w'))
    o = f'{OUT}/osm/{slug}.pmtiles'
    subprocess.run(['pmtiles', 'extract', SRC, o, f'--region={reg}', '--maxzoom=15'], check=True, capture_output=True)
    it = {'code': p['code'], 'name': p['name'], 'full': p['full'], 'slug': slug, 'km2': p.get('km2'), 'bbox': p['bbox'],
          'osm': {'f': f'osm/{slug}.pmtiles', 's': os.path.getsize(o)}}
    if SAT_OK:
        ts = [t for z in range(SAT_Z[0], SAT_Z[1] + 1) for t in tiles_for(g, z)]
        mb = f'tmp/{slug}.mbtiles'
        if os.path.exists(mb): os.remove(mb)
        db = sqlite3.connect(mb); db.execute('create table metadata(name text, value text)'); db.execute('create table tiles(zoom_level int, tile_column int, tile_row int, tile_data blob)')
        b = g.bounds
        for k, v in {'name': slug, 'format': 'jpg', 'type': 'baselayer', 'minzoom': str(SAT_Z[0]), 'maxzoom': str(SAT_Z[1]), 'bounds': f'{b[0]},{b[1]},{b[2]},{b[3]}',
                     'attribution': 'Sentinel-2 cloudless 2016 by EOX IT Services GmbH (CC BY 4.0; contains modified Copernicus Sentinel data 2016 & 2017)'}.items():
            db.execute('insert into metadata values(?,?)', (k, v))
        n = 0
        with cf.ThreadPoolExecutor(4) as ex:
            for (z, x, y), d in ex.map(get_tile, ts):
                if d: db.execute('insert into tiles values(?,?,?,?)', (z, x, 2 ** z - 1 - y, d)); n += 1
        db.commit(); db.close()
        so = f'{OUT}/sat/{slug}.pmtiles'
        if os.path.exists(so): os.remove(so)
        subprocess.run(['pmtiles', 'convert', mb, so], check=True, capture_output=True)
        it['sat'] = {'f': f'sat/{slug}.pmtiles', 's': os.path.getsize(so), 'n': n}
    idx.append(it)
    print(f'[{i + 1}/{len(xa["features"])}] {p["full"]}: OSM {it["osm"]["s"] // 1024} KB' + (f', vệ tinh {it["sat"]["s"] // 1024} KB ({it["sat"]["n"]} tile)' if 'sat' in it else ''), flush=True)

json.dump({'v': 1, 'built': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'osm_build': BUILD, 'osm_maxzoom': 15, 'sat_maxzoom': SAT_Z[1] if SAT_OK else None,
           'attr': {'osm': '© OpenStreetMap contributors (ODbL) · Protomaps', 'sat': 'Sentinel-2 cloudless 2016 – https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016 & 2017), CC BY 4.0'},
           'xa': idx}, open(f'{OUT}/index.json', 'w', encoding='utf8'), ensure_ascii=False)
os.system(f'cp data/xa_nghean.geojson {OUT}/xa.geojson')
tot = sum(x['osm']['s'] + x.get('sat', {}).get('s', 0) for x in idx)
print(f'XONG: {len(idx)} xã, tổng {tot / 1048576:.1f} MB')
