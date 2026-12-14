"""Pre-clean the raw TLC file so Power BI only has to read it (no per-row Power Query work)."""
import numpy as np
import pandas as pd

raw = pd.read_parquet("data/yellow_tripdata_2024-01.parquet", columns=[
    "tpep_pickup_datetime", "tpep_dropoff_datetime", "passenger_count", "trip_distance",
    "PULocationID", "DOLocationID", "payment_type", "fare_amount", "tip_amount", "total_amount"])

df = raw[(raw.fare_amount > 0) & (raw.fare_amount < 200) & (raw.trip_distance > 0) & (raw.trip_distance < 50)
         & raw.passenger_count.between(1, 6)
         & (raw.tpep_pickup_datetime >= "2024-01-01") & (raw.tpep_pickup_datetime < "2024-02-01")].copy()

out = pd.DataFrame({
    "PickupTime": df.tpep_pickup_datetime.astype("datetime64[ms]"),
    "DropoffTime": df.tpep_dropoff_datetime.astype("datetime64[ms]"),
    "Passengers": df.passenger_count.astype("int64"),
    "Distance": df.trip_distance.astype("float64"),
    "PULocationID": df.PULocationID.astype("int64"),
    "DOLocationID": df.DOLocationID.astype("int64"),
    "PaymentCode": df.payment_type.astype("int64"),
    "Fare": df.fare_amount.astype("float64"),
    "Tip": df.tip_amount.astype("float64"),
    "Total": df.total_amount.astype("float64"),
})
pu = out.PickupTime
out["Hour"] = pu.dt.hour.astype("int64")
out["DayNum"] = (pu.dt.dayofweek + 1).astype("int64")
out["DayName"] = pu.dt.strftime("%a")
out["TripDate"] = pu.dt.normalize().astype("datetime64[ms]")
out["Payment"] = out.PaymentCode.map({1: "Credit card", 2: "Cash", 3: "No charge", 4: "Dispute"}).fillna("Other")
fo = np.minimum((out.Fare // 5).astype("int64"), 12)
out["FareBandOrder"] = fo
out["FareBand"] = np.where(fo >= 12, "$60+", "$" + (fo * 5).astype(str) + "-" + (fo * 5 + 5).astype(str))
bands = ["0-1 mi", "1-2 mi", "2-3 mi", "3-5 mi", "5-8 mi", "8-12 mi", "12-20 mi", "20+ mi"]
do = np.digitize(out.Distance, [1, 2, 3, 5, 8, 12, 20]).astype("int64")
out["DistanceBandOrder"] = do
out["DistanceBand"] = np.array(bands)[do]
tod = np.select([out.Hour.between(5, 11), out.Hour.between(12, 16), out.Hour.between(17, 21)], [0, 1, 2], default=3)
out["TimeOfDayOrder"] = tod.astype("int64")
out["TimeOfDay"] = np.array(["Morning (5-11)", "Afternoon (12-16)", "Evening (17-21)", "Night (22-4)"])[tod]
out["Duration"] = (out.DropoffTime - out.PickupTime).dt.total_seconds() / 60

out.to_parquet("data/trips_clean.parquet", index=False, coerce_timestamps="ms", allow_truncated_timestamps=True)
print(len(out), "rows;", out.dtypes.to_dict())
