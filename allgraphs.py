"""
All-in-one graph script for NYC Taxi Trip data.
Draws: bar, horizontal bar, pie, line, area, histogram, box, scatter, heatmap.

Usage:
    pip install pandas matplotlib seaborn pyarrow numpy
    python all_graphs.py

If DATA_FILE is not found, it generates sample data so the script
still runs and you can see every graph type working.
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

DATA_FILE = "yellow_tripdata_2024-01.parquet"   # change to your file (.parquet or .csv)

# ---------------------------------------------------------
# 1. Load data (real file if present, else sample data)
# ---------------------------------------------------------
if os.path.exists(DATA_FILE):
    if DATA_FILE.endswith(".parquet"):
        df = pd.read_parquet(DATA_FILE)
    else:
        df = pd.read_csv(DATA_FILE, parse_dates=["tpep_pickup_datetime"])
    print("Loaded real dataset:", len(df), "rows")
else:
    print(f"'{DATA_FILE}' not found -> using generated sample data")
    rng = np.random.default_rng(42)
    n = 50000
    start = pd.Timestamp("2024-01-01")
    df = pd.DataFrame({
        "tpep_pickup_datetime": start + pd.to_timedelta(rng.integers(0, 31 * 24 * 3600, n), unit="s"),
        "trip_distance": rng.gamma(2, 1.5, n),
        "passenger_count": rng.choice([1, 2, 3, 4, 5, 6], n, p=[.7, .15, .05, .04, .04, .02]),
        "payment_type": rng.choice([1, 2, 3, 4], n, p=[.75, .22, .02, .01]),
        "PULocationID": rng.integers(1, 264, n),
    })
    df["fare_amount"] = 3 + df["trip_distance"] * 2.8 + rng.normal(0, 2, n)

# ---------------------------------------------------------
# 2. Clean + prepare columns
# ---------------------------------------------------------
df = df[(df["fare_amount"] > 0) & (df["fare_amount"] < 200)]
df = df[(df["trip_distance"] > 0) & (df["trip_distance"] < 50)]

# sample for slow plots (scatter) so they stay fast on millions of rows
sample = df.sample(min(len(df), 20000), random_state=1)

df["tpep_pickup_datetime"] = pd.to_datetime(df["tpep_pickup_datetime"])
df["hour"] = df["tpep_pickup_datetime"].dt.hour
df["day"] = df["tpep_pickup_datetime"].dt.day_name()
df["date"] = df["tpep_pickup_datetime"].dt.date

day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
pay_map = {1: "Credit card", 2: "Cash", 3: "No charge", 4: "Dispute"}
sample = df.loc[sample.index]


def finish(title, xlabel="", ylabel="", filename=None):
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.tight_layout()
    if filename:
        plt.savefig(filename, dpi=150)


# ---------------------------------------------------------
# 3. Graphs
# ---------------------------------------------------------

# BAR CHART - trips per hour
plt.figure(figsize=(10, 5))
df["hour"].value_counts().sort_index().plot(kind="bar", color="steelblue")
finish("Trips by Hour of Day", "Hour", "Trips", "1_bar_hour.png")

# HORIZONTAL BAR - top 10 pickup zones
plt.figure(figsize=(9, 5))
df["PULocationID"].value_counts().head(10).sort_values().plot(kind="barh", color="coral")
finish("Top 10 Pickup Zones", "Trips", "Zone ID", "2_barh_zones.png")

# PIE CHART - payment type
plt.figure(figsize=(6, 6))
pay = df["payment_type"].map(pay_map).value_counts()
plt.pie(pay, labels=pay.index, autopct="%1.1f%%", startangle=90)
finish("Payment Type Share", filename="3_pie_payment.png")

# LINE CHART - trips per day
plt.figure(figsize=(11, 5))
df.groupby("date").size().plot(kind="line", marker="o", color="green")
finish("Daily Trip Volume", "Date", "Trips", "4_line_daily.png")

# AREA CHART - trips by day of week
plt.figure(figsize=(9, 5))
df["day"].value_counts().reindex(day_order).plot(kind="area", alpha=0.5, color="purple")
finish("Trips by Day of Week", "Day", "Trips", "5_area_weekday.png")

# HISTOGRAM - fare distribution
plt.figure(figsize=(9, 5))
plt.hist(df["fare_amount"], bins=40, color="seagreen", edgecolor="black")
finish("Fare Distribution", "Fare ($)", "Frequency", "6_hist_fare.png")

# BOX PLOT - fare by passenger count
plt.figure(figsize=(9, 5))
sns.boxplot(data=sample, x="passenger_count", y="fare_amount")
finish("Fare by Passenger Count", "Passengers", "Fare ($)", "7_box_fare.png")

# SCATTER PLOT - distance vs fare
plt.figure(figsize=(8, 6))
plt.scatter(sample["trip_distance"], sample["fare_amount"], alpha=0.15, s=6)
finish("Trip Distance vs Fare", "Distance (miles)", "Fare ($)", "8_scatter.png")

# HEATMAP - hour x day of week
plt.figure(figsize=(11, 5))
pivot = df.pivot_table(index="day", columns="hour", values="fare_amount", aggfunc="count").reindex(day_order)
sns.heatmap(pivot, cmap="YlOrRd")
finish("Trip Heatmap: Day vs Hour", "Hour", "Day", "9_heatmap.png")

print("Done. 9 graphs saved as PNG files in this folder.")
plt.show()