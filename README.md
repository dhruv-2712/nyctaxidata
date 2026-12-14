# NYC Yellow Taxi Analysis (January 2024)

An end-to-end analysis of NYC TLC Yellow Taxi trips for **January 2024**, delivered as a
**Power BI project**, a standalone **HTML dashboard**, and a presentation/report.

## Data

- Source: [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) (`yellow_tripdata_2024-01.parquet`) and the TLC taxi zone lookup/shapefile.
- Raw trips: **2,964,624** -> cleaned trips: **2,722,726**.
- Cleaning rules: fare between 0 and 200, distance between 0 and 50 miles, passengers 1-6, pickup date within Jan 2024. The gap between raw and cleaned counts comes from these filters.
- Tips are analysed on **card payments only** (`PaymentCode = 1`), because cash tips are not recorded in the data.

## Contents

| Path | What it is |
|---|---|
| `NYCTaxi/NYCTaxi.pbip` | Power BI Project (TMDL semantic model + PBIR report, 6 pages) |
| `dashboard.html` | Standalone interactive dashboard (built from `dashboard.template.html`) |
| `NYC_Taxi_Project.pptx`, `NYC_Taxi_Presentation.pptx` | Presentation slides |
| `NYC_Taxi_Project_Report.docx` | Written project report |
| `build_trips_clean.py` | Cleans the raw parquet into `data/trips_clean.parquet` for Power BI |
| `build_zones_geo.py` | Builds zone centroids (lat/long) into `data/zones_geo.csv` |
| `build_data.py` | Aggregates trips into `data/dashboard.json` for the HTML dashboard |
| `build_page.py` | Injects the JSON into the template to produce `dashboard.html` |
| `build_pbip.py` | Generates the Power BI project (measures, pages, visuals) |
| `allgraphs.py` | Draws bar, pie, line, histogram, box, scatter and heatmap charts with matplotlib |

## How to reproduce

1. Install: `pip install pandas numpy pyarrow pyshp pyproj matplotlib seaborn`
2. Download `yellow_tripdata_2024-01.parquet` into `data/`, plus the taxi zone lookup CSV and zone shapefile (`data/zones_shp/taxi_zones/`) from the TLC site. (The large raw/cleaned files are not stored in this repo.)
3. Run, from the repo root:
   ```
   python build_trips_clean.py
   python build_zones_geo.py
   python build_data.py
   python build_page.py        # -> dashboard.html
   python build_pbip.py        # -> NYCTaxi/ (close Power BI Desktop first)
   ```
4. Open `NYCTaxi/NYCTaxi.pbip` in Power BI Desktop and click **Refresh**.
   `build_pbip.py` points at `C:\dvproj\data\`; change `DATA_DIR` if your path differs.
