# Bản đồ offline Nghệ An theo xã/phường

Gói bản đồ cho công cụ **Khảo sát quy hoạch trạm** (bản điện thoại) dùng khi mất sóng di động.
Mỗi xã/phường (130 đơn vị sau sắp xếp 2025) có 2 gói PMTiles:

| Gói | Nội dung | Nguồn / giấy phép |
|---|---|---|
| `osm/<mã>_<tên>.pmtiles` | Đường, nhà, sông suối, địa danh (vector, zoom 0–15) | © OpenStreetMap contributors, ODbL – qua bản build của [Protomaps](https://protomaps.com) |
| `sat/<mã>_<tên>.pmtiles` | Ảnh vệ tinh 10 m (zoom 8–14) | Sentinel-2 cloudless 2016 – https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016 & 2017), CC BY 4.0 |

`index.json` liệt kê các gói; `xa.geojson` là ranh giới xã (nguồn: [vietnamese-provinces-database](https://github.com/ThangLeQuoc/vietnamese-provinces-database), MIT).

Repo này **chỉ chứa dữ liệu bản đồ công khai** – không có dữ liệu trạm. Workflow `build.yml` tự dựng lại hằng tháng và đăng lên GitHub Pages.
