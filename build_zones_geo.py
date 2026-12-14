"""Zone lookup + latitude/longitude of each taxi zone centroid -> data/zones_geo.csv"""
import numpy as np
import pandas as pd
import shapefile
from pyproj import Transformer

sf = shapefile.Reader("data/zones_shp/taxi_zones/taxi_zones.shp")
fields = [f[0] for f in sf.fields[1:]]
to_ll = Transformer.from_crs(open("data/zones_shp/taxi_zones/taxi_zones.prj").read(), "EPSG:4326", always_xy=True)


def centroid(shape):
    pts = np.array(shape.points)
    parts = list(shape.parts) + [len(pts)]
    best, best_a = None, -1
    for a, b in zip(parts[:-1], parts[1:]):
        p = pts[a:b]
        x, y = p[:, 0], p[:, 1]
        cross = x[:-1] * y[1:] - x[1:] * y[:-1]
        area = cross.sum() / 2
        if abs(area) > best_a and area != 0:
            cx = ((x[:-1] + x[1:]) * cross).sum() / (6 * area)
            cy = ((y[:-1] + y[1:]) * cross).sum() / (6 * area)
            best, best_a = (cx, cy), abs(area)
    return best if best else tuple(pts.mean(axis=0))


rows = []
for sr in sf.shapeRecords():
    rec = dict(zip(fields, sr.record))
    lon, lat = to_ll.transform(*centroid(sr.shape))
    rows.append((int(rec["LocationID"]), lat, lon))
geo = pd.DataFrame(rows, columns=["LocationID", "Latitude", "Longitude"]).groupby("LocationID").mean().reset_index()

z = pd.read_csv("data/taxi_zone_lookup.csv")
z = z.merge(geo, on="LocationID", how="left")
# unknown / N/A zones (264, 265) have no shape: leave blank so they do not plot
z.to_csv("data/zones_geo.csv", index=False, encoding="utf-8")
print(z.head(3).to_string(), "\nwith coords:", z.Latitude.notna().sum(), "of", len(z))
print(z.Latitude.describe()[["min", "max"]].to_dict(), z.Longitude.describe()[["min", "max"]].to_dict())
