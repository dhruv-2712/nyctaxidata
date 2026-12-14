"""Aggregate the NYC yellow taxi file into a small JSON used by the dashboard."""
import json
import numpy as np
import pandas as pd

RAW = "data/yellow_tripdata_2024-01.parquet"
ZONES = "data/taxi_zone_lookup.csv"

raw = pd.read_parquet(RAW)
zones = pd.read_csv(ZONES).set_index("LocationID")
n_raw = len(raw)

df = raw[(raw.fare_amount > 0) & (raw.fare_amount < 200)
         & (raw.trip_distance > 0) & (raw.trip_distance < 50)
         & raw.passenger_count.between(1, 6)
         & (raw.tpep_pickup_datetime >= "2024-01-01")
         & (raw.tpep_pickup_datetime < "2024-02-01")].copy()

pu = df.tpep_pickup_datetime
df["hour"] = pu.dt.hour
df["dow"] = pu.dt.dayofweek
df["date"] = pu.dt.strftime("%Y-%m-%d")
df["mins"] = (df.tpep_dropoff_datetime - pu).dt.total_seconds() / 60

out = {}
out["rows_raw"] = int(n_raw)
out["rows_clean"] = int(len(df))
out["columns"] = [[c, str(t)] for c, t in raw.dtypes.items()]
out["kpi"] = {
    "trips": int(len(df)),
    "revenue": float(df.total_amount.sum()),
    "avg_fare": float(df.fare_amount.mean()),
    "avg_dist": float(df.trip_distance.mean()),
    "avg_pass": float(df.passenger_count.mean()),
    "avg_tip": float(df.tip_amount[df.payment_type == 1].mean()),
}
out["hour_trips"] = df.groupby("hour").size().reindex(range(24), fill_value=0).tolist()
out["hour_fare"] = df.groupby("hour").fare_amount.mean().round(2).reindex(range(24)).tolist()
d = df.groupby("date").size()
out["daily"] = [[k, int(v)] for k, v in d.items()]
out["dow_trips"] = df.groupby("dow").size().reindex(range(7)).tolist()
out["dow_fare"] = df.groupby("dow").fare_amount.mean().round(2).reindex(range(7)).tolist()
heat = df.groupby(["dow", "hour"]).size().unstack(fill_value=0).reindex(index=range(7), columns=range(24), fill_value=0)
out["heat"] = heat.values.tolist()

pay = {1: "Credit card", 2: "Cash", 3: "No charge", 4: "Dispute"}
p = df.payment_type.map(pay).fillna("Other").value_counts()
out["payment"] = [[k, int(v)] for k, v in p.items()]
out["passengers"] = df.passenger_count.value_counts().sort_index().astype(int).tolist()

edges = list(range(0, 85, 5))
h, _ = np.histogram(df.fare_amount.clip(upper=79.99), bins=edges)
out["fare_hist"] = {"edges": edges, "counts": h.astype(int).tolist()}
dedges = [0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 50]
dh, _ = np.histogram(df.trip_distance, bins=dedges)
out["dist_hist"] = {"edges": dedges, "counts": dh.astype(int).tolist()}

s = df.sample(1800, random_state=7)
out["scatter"] = [[round(a, 2), round(b, 2)] for a, b in zip(s.trip_distance, s.fare_amount)]
out["corr"] = float(df.trip_distance.corr(df.fare_amount))

def top_zones(col, k=10):
    c = df[col].value_counts().head(k)
    return [[zones.Zone.get(i, f"Zone {i}"), zones.Borough.get(i, ""), int(v)] for i, v in c.items()]

out["top_pu"] = top_zones("PULocationID")
out["top_do"] = top_zones("DOLocationID")
b = df.PULocationID.map(zones.Borough).fillna("Unknown").value_counts()
out["borough"] = [[k, int(v)] for k, v in b.items()]

cols = ["tpep_pickup_datetime", "tpep_dropoff_datetime", "passenger_count", "trip_distance",
        "PULocationID", "DOLocationID", "payment_type", "fare_amount", "tip_amount", "total_amount"]
t = df.sample(14, random_state=3).sort_values("tpep_pickup_datetime")
rows = []
for _, r in t.iterrows():
    rows.append([
        r.tpep_pickup_datetime.strftime("%Y-%m-%d %H:%M"),
        r.tpep_dropoff_datetime.strftime("%H:%M"),
        int(r.passenger_count), round(float(r.trip_distance), 2),
        zones.Zone.get(r.PULocationID, str(r.PULocationID)),
        zones.Zone.get(r.DOLocationID, str(r.DOLocationID)),
        pay.get(r.payment_type, "Other"),
        round(float(r.fare_amount), 2), round(float(r.tip_amount), 2), round(float(r.total_amount), 2),
    ])
out["sample"] = rows
out["sample_cols"] = ["Pickup", "Drop-off", "Pax", "Miles", "From", "To", "Payment", "Fare", "Tip", "Total"]
out["avg_mins"] = float(df.mins[(df.mins > 0) & (df.mins < 180)].mean())

json.dump(out, open("data/dashboard.json", "w"), separators=(",", ":"))
print(out["kpi"], out["rows_raw"], out["rows_clean"], out["corr"])
