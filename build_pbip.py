"""Generate NYCTaxi.pbip (Power BI Project: TMDL semantic model + PBIR report).

Close Power BI Desktop first (this script rebuilds the NYCTaxi folder),
then run it, open NYCTaxi/NYCTaxi.pbip and click Refresh.
"""
import json
import os
import shutil

ROOT = "NYCTaxi"
SM = f"{ROOT}/NYCTaxi.SemanticModel"
RP = f"{ROOT}/NYCTaxi.Report"
DATA_DIR = "C:\\dvproj\\data\\"
SCH = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
THEME = "NYCTaxiTheme.json"

# Validated categorical palette (fixed order), text inks and surfaces
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
INK, INK2, MUTED, GRID, BORDER, PAGE = "#111827", "#52514e", "#8a8984", "#EEF0F2", "#E3E5E8", "#F3F4F6"
# colour follows the borough everywhere it is used as a series
BOROUGH_COLORS = {"Manhattan": BLUE, "Queens": ORANGE, "Brooklyn": AQUA, "Bronx": YELLOW,
                  "Staten Island": MAGENTA, "EWR": VIOLET, "Unknown": MUTED}

shutil.rmtree(ROOT, ignore_errors=True)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace("\r", ""))


def wj(path, obj):
    w(path, json.dumps(obj, indent=2))


# ------------------------------------------------------------------ project
wj(f"{ROOT}/NYCTaxi.pbip", {"version": "1.0", "artifacts": [{"report": {"path": "NYCTaxi.Report"}}],
                            "settings": {"enableAutoRecovery": True}})

# ------------------------------------------------------------------ semantic model
wj(f"{SM}/definition.pbism", {"version": "4.2", "settings": {}})
w(f"{SM}/definition/database.tmdl", "database NYCTaxi\n\tcompatibilityLevel: 1600\n")
w(f"{SM}/definition/model.tmdl",
  "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\n"
  "ref table Trips\nref table Zones\nref table DropoffZones\nref expression DataFolder\n")
w(f"{SM}/definition/expressions.tmdl",
  f'expression DataFolder = "{DATA_DIR}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n')
w(f"{SM}/definition/relationships.tmdl",
  "relationship trips_to_zones\n\tfromColumn: Trips.PULocationID\n\ttoColumn: Zones.LocationID\n\n"
  "relationship trips_to_dropoff_zones\n\tfromColumn: Trips.DOLocationID\n\ttoColumn: DropoffZones.LocationID\n")

TRIPS_M = '''let
    Source = Parquet.Document(File.Contents(DataFolder & "trips_clean.parquet")),
    Typed = Table.TransformColumnTypes(Source, {{"PickupTime", type datetime}, {"DropoffTime", type datetime}, {"Passengers", Int64.Type}, {"Distance", type number}, {"PULocationID", Int64.Type}, {"DOLocationID", Int64.Type}, {"PaymentCode", Int64.Type}, {"Fare", type number}, {"Tip", type number}, {"Total", type number}, {"Hour", Int64.Type}, {"DayNum", Int64.Type}, {"DayName", type text}, {"TripDate", type date}, {"Payment", type text}, {"FareBandOrder", Int64.Type}, {"FareBand", type text}, {"DistanceBandOrder", Int64.Type}, {"DistanceBand", type text}, {"TimeOfDayOrder", Int64.Type}, {"TimeOfDay", type text}, {"Duration", type number}})
in
    Typed'''

ZONES_M = '''let
    Source = Csv.Document(File.Contents(DataFolder & "zones_geo.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {{"LocationID", Int64.Type}, {"Borough", type text}, {"Zone", type text}, {"service_zone", type text}, {"Latitude", type number}, {"Longitude", type number}}, "en-US")
in
    Typed'''


def column(name, dtype, fmt=None, summarize="none", sort=None, cat=None):
    s = f"\tcolumn {name}\n\t\tdataType: {dtype}\n"
    if fmt:
        s += f"\t\tformatString: {fmt}\n"
    if cat:
        s += f"\t\tdataCategory: {cat}\n"
    s += f"\t\tsummarizeBy: {summarize}\n\t\tsourceColumn: {name}\n"
    if sort:
        s += f"\t\tsortByColumn: {sort}\n"
    return s + "\n"


def measure(name, dax, fmt):
    q = f"'{name}'" if any(c in name for c in " ()%") else name
    return f"\tmeasure {q} = {dax}\n\t\tformatString: {fmt}\n\n"


VALID_DUR = "Trips[Duration] > 0, Trips[Duration] < 180"
t = "table Trips\n\n"
t += measure("Trip Count", "COUNTROWS(Trips)", "#,0")
t += measure("Total Revenue", "SUM(Trips[Total])", "$#,0")
t += measure("Avg Fare", "AVERAGE(Trips[Fare])", "$#,0.00")
t += measure("Avg Distance", "AVERAGE(Trips[Distance])", "0.00")
t += measure("Avg Tip (Card)", "CALCULATE(AVERAGE(Trips[Tip]), Trips[PaymentCode] = 1)", "$#,0.00")
t += measure("Tip Rate (Card)",
             "DIVIDE(CALCULATE(SUM(Trips[Tip]), Trips[PaymentCode] = 1), CALCULATE(SUM(Trips[Fare]), Trips[PaymentCode] = 1))",
             "0.0%")
t += measure("Avg Passengers", "AVERAGE(Trips[Passengers])", "0.00")
t += measure("Avg Duration (min)", f"CALCULATE(AVERAGE(Trips[Duration]), {VALID_DUR})", "0.0")
t += measure("Avg Speed (mph)",
             f"DIVIDE(CALCULATE(SUM(Trips[Distance]), {VALID_DUR}), CALCULATE(SUM(Trips[Duration]), {VALID_DUR}) / 60)", "0.0")
t += measure("Card Share", "DIVIDE(CALCULATE([Trip Count], Trips[PaymentCode] = 1), [Trip Count])", "0.0%")
t += measure("Fare per Mile", "DIVIDE(SUM(Trips[Fare]), SUM(Trips[Distance]))", "$#,0.00")
t += measure("Revenue per Trip", "DIVIDE([Total Revenue], [Trip Count])", "$#,0.00")
t += measure("Avg Trips per Day", "DIVIDE([Trip Count], DISTINCTCOUNT(Trips[TripDate]))", "#,0")
t += measure("Top10 Zone Trips",
             "VAR r = RANKX(ALLSELECTED(Zones[Zone]), [Trip Count], , DESC, Dense) RETURN IF(r <= 10, [Trip Count])", "#,0")
t += measure("Top10 Dropoff Trips",
             "VAR r = RANKX(ALLSELECTED(DropoffZones[Zone]), [Trip Count], , DESC, Dense) RETURN IF(r <= 10, [Trip Count])", "#,0")
t += measure("Peak Hour", "MAXX(TOPN(1, VALUES(Trips[Hour]), [Trip Count]), Trips[Hour])", "0")
t += measure("Share of All Trips", "DIVIDE([Trip Count], CALCULATE([Trip Count], ALL(Trips)))", "0.0%")
t += column("PickupTime", "dateTime", "dd mmm yyyy hh:nn")
t += column("DropoffTime", "dateTime", "dd mmm yyyy hh:nn")
t += column("Passengers", "int64", "0")
t += column("Distance", "double", "0.00")
t += column("PULocationID", "int64", "0")
t += column("DOLocationID", "int64", "0")
t += column("PaymentCode", "int64", "0")
t += column("Fare", "double", "$#,0.00")
t += column("Tip", "double", "$#,0.00")
t += column("Total", "double", "$#,0.00")
t += column("Hour", "int64", "0")
t += column("DayNum", "int64", "0")
t += column("DayName", "string", sort="DayNum")
t += column("TripDate", "dateTime", "dd mmm")
t += column("Payment", "string")
t += column("FareBandOrder", "int64", "0")
t += column("FareBand", "string", sort="FareBandOrder")
t += column("DistanceBandOrder", "int64", "0")
t += column("DistanceBand", "string", sort="DistanceBandOrder")
t += column("TimeOfDayOrder", "int64", "0")
t += column("TimeOfDay", "string", sort="TimeOfDayOrder")
t += column("Duration", "double", "0.0")
t += "\tpartition Trips = m\n\t\tmode: import\n\t\tsource =\n" + "\n".join("\t\t\t" + l for l in TRIPS_M.split("\n")) + "\n"
w(f"{SM}/definition/tables/Trips.tmdl", t)


def zone_table(name):
    z = f"table {name}\n\n"
    z += column("LocationID", "int64", "0")
    z += column("Borough", "string")
    z += column("Zone", "string")
    z += column("service_zone", "string")
    z += column("Latitude", "double", "0.0000", cat="Latitude")
    z += column("Longitude", "double", "0.0000", cat="Longitude")
    z += f"\tpartition {name} = m\n\t\tmode: import\n\t\tsource =\n" + "\n".join("\t\t\t" + l for l in ZONES_M.split("\n")) + "\n"
    w(f"{SM}/definition/tables/{name}.tmdl", z)


zone_table("Zones")          # pickup zone (PULocationID)
zone_table("DropoffZones")   # drop-off zone (DOLocationID)

# ------------------------------------------------------------------ report scaffolding + theme
wj(f"{RP}/definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": "../NYCTaxi.SemanticModel"}}})
wj(f"{RP}/definition/version.json", {"$schema": f"{SCH}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
RVI = {"visual": "1.8.50", "report": "2.0.50", "page": "1.3.50"}
wj(f"{RP}/definition/report.json", {
    "$schema": f"{SCH}/report/3.0.0/schema.json",
    "themeCollection": {
        "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": RVI, "type": "SharedResources"},
        "customTheme": {"name": THEME, "reportVersionAtImport": RVI, "type": "RegisteredResources"},
    },
    "resourcePackages": [
        {"name": "SharedResources", "type": "SharedResources",
         "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
        {"name": "RegisteredResources", "type": "RegisteredResources",
         "items": [{"name": THEME, "path": THEME, "type": "CustomTheme"}]},
    ],
    "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                 "defaultDrillFilterOtherVisuals": True},
})


def solid(c):
    return {"solid": {"color": c}}


wj(f"{RP}/StaticResources/RegisteredResources/{THEME}", {
    "name": "NYC Taxi",
    "dataColors": [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED],
    "foreground": INK, "foregroundNeutralSecondary": INK2, "foregroundNeutralTertiary": MUTED,
    "background": "#FFFFFF", "backgroundLight": GRID, "backgroundNeutral": BORDER,
    "tableAccent": BLUE, "good": GREEN, "neutral": YELLOW, "bad": RED,
    "maximum": "#1c5cab", "center": "#86b6ef", "minimum": "#EAF2FC",
    "textClasses": {
        "callout": {"fontSize": 24, "fontFace": "Segoe UI Semibold", "color": INK},
        "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
        "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
        "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": INK2},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": solid("#FFFFFF"), "transparency": 0}],
            "border": [{"show": True, "color": solid(BORDER), "radius": 10}],
            "dropShadow": [{"show": True, "preset": "Custom", "position": "Outer", "color": solid("#000000"),
                            "transparency": 93, "shadowSpread": 0, "shadowBlur": 8, "angle": 90, "shadowDistance": 2}],
            "padding": [{"top": 10, "bottom": 10, "left": 14, "right": 14}],
            "title": [{"show": True, "fontSize": 12, "bold": False, "fontFamily": "Segoe UI Semibold",
                       "fontColor": solid(INK), "alignment": "left"}],
            "categoryAxis": [{"gridlineShow": False, "labelColor": solid(INK2), "titleColor": solid(INK2), "showAxisTitle": False}],
            "valueAxis": [{"gridlineShow": True, "gridlineColor": solid(GRID), "gridlineStyle": "solid",
                           "labelColor": solid(MUTED), "showAxisTitle": False}],
            "legend": [{"show": True, "position": "Top", "labelColor": solid(INK2), "fontSize": 9}],
            "labels": [{"color": solid(INK2), "fontSize": 9}],
        }},
        "page": {"*": {
            "background": [{"color": solid(PAGE), "transparency": 0}],
            "outspace": [{"color": solid(PAGE), "transparency": 0}],
        }},
        "textbox": {"*": {
            "background": [{"show": False}], "border": [{"show": False}], "dropShadow": [{"show": False}],
            "title": [{"show": False}],
        }},
        "slicer": {"*": {
            "header": [{"show": True, "fontColor": solid(INK2), "fontSize": 9}],
            "items": [{"fontColor": solid(INK), "fontSize": 10}],
        }},
        "card": {"*": {
            "labels": [{"color": solid(INK), "fontSize": 24, "fontFamily": "Segoe UI Semibold"}],
            "categoryLabels": [{"show": False}],
            "title": [{"show": True, "fontSize": 10, "fontColor": solid(INK2), "fontFamily": "Segoe UI"}],
        }},
        "lineChart": {"*": {"lineStyles": [{"strokeWidth": 2, "showMarker": False}]}},
        "pivotTable": {"*": {
            "grid": [{"gridHorizontal": True, "gridHorizontalColor": solid("#FFFFFF"), "gridVertical": True,
                      "gridVerticalColor": solid("#FFFFFF"), "outlineColor": solid(BORDER), "rowPadding": 3}],
            "columnHeaders": [{"fontColor": solid(INK2), "backColor": solid("#FFFFFF"), "fontSize": 9}],
            "rowHeaders": [{"fontColor": solid(INK2), "backColor": solid("#FFFFFF"), "fontSize": 9}],
            "values": [{"fontSize": 8, "fontColor": solid(INK)}],
        }},
        "tableEx": {"*": {
            "columnHeaders": [{"fontColor": solid(INK), "backColor": solid("#F7F8FA"), "bold": True}],
            "values": [{"fontColorPrimary": solid(INK), "backColorPrimary": solid("#FFFFFF"),
                        "fontColorSecondary": solid(INK), "backColorSecondary": solid("#FAFBFC")}],
            "grid": [{"gridHorizontal": True, "gridHorizontalColor": solid(GRID), "gridVertical": False, "rowPadding": 4}],
        }},
    },
})


# ------------------------------------------------------------------ visual helpers
def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def mea(prop, entity="Trips"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def avg(entity, prop):
    return {"Aggregation": {"Expression": col(entity, prop), "Function": 1}}


def proj(field, display=None):
    if "Aggregation" in field:
        c = field["Aggregation"]["Expression"]["Column"]
        p = {"field": field, "queryRef": f"Avg({c['Expression']['SourceRef']['Entity']}.{c['Property']})"}
    else:
        kind = "Column" if "Column" in field else "Measure"
        f = field[kind]
        p = {"field": field, "queryRef": f"{f['Expression']['SourceRef']['Entity']}.{f['Property']}"}
        if kind == "Column":
            p["active"] = True
    if display:
        p["displayName"] = display
    return p


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def color_lit(c):
    return {"solid": {"color": lit(f"'{c}'")}}


def text_lit(s):
    return lit("'" + s.replace("'", "''") + "'")


def container(ttl=None, subtitle=None):
    o = {}
    if ttl:
        o["title"] = [{"properties": {"show": lit("true"), "text": text_lit(ttl)}}]
    if subtitle:
        o["subTitle"] = [{"properties": {"show": lit("true"), "text": text_lit(subtitle),
                                         "fontColor": color_lit(MUTED), "fontSize": lit("9D")}}]
    return o


def visual(name, vtype, x, y, wd, ht, roles=None, ttl=None, sort=None, objects=None, z=0, sub=None):
    v = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if roles:
        q = {"queryState": {r: {"projections": [proj(*f) if isinstance(f, tuple) else proj(f) for f in fs]}
                            for r, fs in roles.items()}}
        if sort:
            q["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": True}
        v["query"] = q
    vco = container(ttl, sub)
    if vco:
        v["visualContainerObjects"] = vco
    if objects:
        v["objects"] = objects
    return {"$schema": f"{SCH}/visualContainer/2.0.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": z, "height": ht, "width": wd, "tabOrder": z}, "visual": v}


def page(pid, name, visuals):
    wj(f"{RP}/definition/pages/{pid}/page.json", {
        "$schema": f"{SCH}/page/2.0.0/schema.json", "name": pid, "displayName": name,
        "displayOption": "FitToPage", "height": 720, "width": 1280})
    for i, v in enumerate(visuals):
        v["position"]["z"] = v["position"]["tabOrder"] = i * 1000
        wj(f"{RP}/definition/pages/{pid}/visuals/{v['name']}/visual.json", v)


TC = mea("Trip Count")
LABELS = {"labels": [{"properties": {"show": lit("true")}}]}


def single_color(c):
    return {"dataPoint": [{"properties": {"fill": color_lit(c)}}]}


def per_value_colors(entity, prop, mapping):
    out = []
    for value, c in mapping.items():
        out.append({"properties": {"fill": color_lit(c)},
                    "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
                                 "Left": col(entity, prop), "Right": {"Literal": {"Value": f"'{value}'"}}}}}]}})
    return {"dataPoint": out}


def merge(*objs):
    out = {}
    for o in objs:
        for k, v in o.items():
            out.setdefault(k, []).extend(v)
    return out


def header(name, title_text, subtitle):
    para = lambda text, size, color, bold: {"textRuns": [{"value": text, "textStyle": {
        "fontSize": f"{size}pt", "color": color, **({"fontWeight": "bold"} if bold else {})}}]}
    return visual(name, "textbox", 10, 6, 540, 62, objects={"general": [{"properties": {"paragraphs": [
        para(title_text, 18, INK, True), para(subtitle, 10, INK2, False)]}}]})


def slicer(name, field, x, wd, ttl, mode="Dropdown"):
    return visual(name, "slicer", x, 8, wd, 60, {"Values": [field]}, ttl,
                  objects={"data": [{"properties": {"mode": lit(f"'{mode}'")}}],
                           "header": [{"properties": {"show": lit("false")}}]})


def slicer_row(prefix):
    return [
        slicer(f"{prefix}_s_date", col("Trips", "TripDate"), 560, 270, "Date range", "Between"),
        slicer(f"{prefix}_s_bor", col("Zones", "Borough"), 840, 210, "Pickup borough"),
        slicer(f"{prefix}_s_pay", col("Trips", "Payment"), 1060, 210, "Payment type"),
    ]


def card(name, measure_name, x, y, wd, ht, ttl, units=None):
    # units: None = leave Power BI's auto-rounding (3M); 1 = show the full number; 1000000 = millions
    objs = None
    if units:
        objs = {"labels": [{"properties": {"labelDisplayUnits": lit(f"{units}D")}}]}
    return visual(name, "card", x, y, wd, ht, {"Values": [mea(measure_name)]}, ttl, objects=objs)


def heat_fill(measure_name, lo="#F4F8FD", hi="#5598e7"):
    return {"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
        "Input": mea(measure_name),
        "FillRule": {"linearGradient2": {
            "min": {"color": lit(f"'{lo}'")["expr"]}, "max": {"color": lit(f"'{hi}'")["expr"]},
            "nullColoringStrategy": {"strategy": lit("'asZero'")["expr"]}}}}}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"Trips.{measure_name}"}}]}


def nyc_only_filters():
    # zones without coordinates (Unknown / Outside of NYC) are dropped so nothing is plotted far away
    def bound(prop, kind, val):
        return {"Condition": {"Comparison": {"ComparisonKind": kind,
                "Left": {"Column": {"Expression": {"SourceRef": {"Source": "z"}}, "Property": prop}},
                "Right": {"Literal": {"Value": val}}}}}

    def f(name, prop, lo, hi):
        return {"name": name, "field": col("Zones", prop), "type": "Advanced", "filter": {
            "Version": 2, "From": [{"Name": "z", "Entity": "Zones", "Type": 0}],
            "Where": [bound(prop, 2, lo), bound(prop, 4, hi)]}}

    return {"filters": [f("nyc_lat", "Latitude", "40.45D", "40.95D"), f("nyc_lon", "Longitude", "-74.30D", "-73.65D")]}


def pickup_map(name, x, y, wd, ht):
    # Map roles: Category = location label, Series = legend, Y = latitude, X = longitude, Size = bubble size.
    # Latitude/longitude MUST be in Y/X (aggregated) - otherwise Power BI geocodes the zone *name*
    # ("Chinatown", "Bloomfield", ...) and drops bubbles all over the world.
    v = visual(name, "map", x, y, wd, ht,
               {"Category": [col("Zones", "Zone")], "Series": [col("Zones", "Borough")],
                "Y": [(avg("Zones", "Latitude"), "Latitude")], "X": [(avg("Zones", "Longitude"), "Longitude")],
                "Size": [TC]},
               "Where trips start", sub="Bubble size = pickups per taxi zone - colour = borough",
               objects=merge(
                   {"mapControls": [{"properties": {"autoZoom": lit("true"), "showZoomButtons": lit("true")}}],
                    "mapStyles": [{"properties": {"mapTheme": lit("'grayscale'")}}],
                    "legend": [{"properties": {"show": lit("true"), "position": lit("'Top'")}}],
                    "bubbles": [{"properties": {"bubbleSize": lit("-8L")}}]},
                   per_value_colors("Zones", "Borough", BOROUGH_COLORS)))
    v["filterConfig"] = nyc_only_filters()
    return v


# ================================================================== pages
# ---- 1. Overview
KW, KG = 202, 10.8  # KPI card width / gap (6 across)
kpis = [("Trip Count", "Trips"), ("Total Revenue", "Revenue"), ("Avg Fare", "Average fare"),
        ("Avg Distance", "Average miles"), ("Avg Duration (min)", "Average minutes"), ("Avg Tip (Card)", "Average tip (card)")]
page("p1overview", "Overview", [
    header("hdr", "NYC Yellow Taxi - January 2024", "2.72M cleaned trips - pickups, fares and timing at a glance"),
    *slicer_row("p1"),
    *[card(f"k{i}", m, round(10 + i * (KW + KG)), 76, KW, 84, ttl,
           units={"Trip Count": 1, "Total Revenue": 1000000}.get(m)) for i, (m, ttl) in enumerate(kpis)],
    pickup_map("map", 10, 170, 760, 540),
    visual("daily", "lineChart", 780, 170, 490, 265, {"Category": [col("Trips", "TripDate")], "Y": [TC]},
           "Trips per day", sub="Quietest days: Sun 7 Jan, New Year's Day and MLK Day (15 Jan)"),
    visual("bor", "barChart", 780, 445, 490, 265, {"Category": [col("Zones", "Borough")], "Y": [TC]},
           "Pickups by borough", sort=(TC, "Descending"), objects=LABELS),
])

# ---- 2. When people ride
page("p2when", "When", [
    header("hdr", "When people ride", "Hour-of-day and weekday rhythm of demand"),
    *slicer_row("p2"),
    visual("hour", "columnChart", 10, 76, 620, 300, {"Category": [col("Trips", "Hour")], "Y": [TC]},
           "Trips by hour of day", sub="Pickup hour, 0 = midnight"),
    visual("dow", "columnChart", 640, 76, 630, 300, {"Category": [col("Trips", "DayName")], "Y": [mea("Avg Trips per Day")]},
           "Average trips per day, by weekday", sub="Averaged so 5-day weekdays in January are not over-counted",
           objects=LABELS),
    visual("heat", "pivotTable", 10, 386, 830, 324,
           {"Rows": [col("Trips", "DayName")], "Columns": [col("Trips", "Hour")], "Values": [TC]},
           "Trips by weekday and hour", sub="Darker = busier", objects=heat_fill("Trip Count")),
    visual("tod", "barChart", 850, 386, 420, 159, {"Category": [col("Trips", "TimeOfDay")], "Y": [TC]},
           "Trips by time of day", objects=LABELS),
    visual("speed", "lineChart", 850, 551, 420, 159, {"Category": [col("Trips", "Hour")], "Y": [mea("Avg Speed (mph)")]},
           "Average speed by hour (mph)", objects=single_color(ORANGE)),
])

# ---- 3. Where trips go
page("p3where", "Where", [
    header("hdr", "Where trips go", "Busiest pickup and drop-off zones and borough-to-borough flows"),
    *slicer_row("p3"),
    visual("zones", "barChart", 10, 76, 410, 634, {"Category": [col("Zones", "Zone")], "Y": [mea("Top10 Zone Trips")]},
           "Top 10 pickup zones", sort=(mea("Top10 Zone Trips"), "Descending"), objects=LABELS),
    visual("dozones", "barChart", 430, 76, 410, 634,
           {"Category": [col("DropoffZones", "Zone")], "Y": [mea("Top10 Dropoff Trips")]},
           "Top 10 drop-off zones", sort=(mea("Top10 Dropoff Trips"), "Descending"),
           objects=merge(LABELS, single_color(AQUA))),
    visual("flow", "pivotTable", 850, 76, 420, 300,
           {"Rows": [(col("Zones", "Borough"), "From")], "Columns": [(col("DropoffZones", "Borough"), "To")], "Values": [TC]},
           "Borough-to-borough trips", sub="Rows = pickup, columns = drop-off", objects=heat_fill("Trip Count")),
    visual("svc", "barChart", 850, 386, 420, 324,
           {"Category": [(col("Zones", "service_zone"), "Service zone")], "Y": [mea("Avg Fare")]},
           "Average fare by pickup service zone", sub="Airport pickups average ~$54 vs ~$15 in the Yellow Zone",
           sort=(mea("Avg Fare"), "Descending"), objects=LABELS),
])

# ---- 4. Fares, tips & distance
page("p4fares", "Fares & tips", [
    header("hdr", "Fares, tips and distance", "What a typical ride costs and how riders pay"),
    *slicer_row("p4"),
    visual("fare", "columnChart", 10, 76, 410, 310, {"Category": [col("Trips", "FareBand")], "Y": [TC]},
           "Trips by fare band"),
    visual("dist", "columnChart", 430, 76, 410, 310, {"Category": [col("Trips", "DistanceBand")], "Y": [TC]},
           "Trips by distance band", objects=single_color(AQUA)),
    visual("pay", "barChart", 850, 76, 420, 310, {"Category": [col("Trips", "Payment")], "Y": [TC]},
           "Trips by payment type", sort=(TC, "Descending"), objects=LABELS),
    visual("hfare", "lineChart", 10, 396, 410, 314, {"Category": [col("Trips", "Hour")], "Y": [mea("Avg Fare")]},
           "Average fare by hour"),
    visual("tiprate", "lineChart", 430, 396, 410, 314, {"Category": [col("Trips", "Hour")], "Y": [mea("Tip Rate (Card)")]},
           "Tip rate by hour (card payments)", sub="Tips as a share of fare", objects=single_color(ORANGE)),
    visual("fpm", "columnChart", 850, 396, 420, 314, {"Category": [col("Trips", "DistanceBand")], "Y": [mea("Fare per Mile")]},
           "Fare per mile by distance band", sub="Short hops cost the most per mile", objects=merge(LABELS, single_color(VIOLET))),
])

# ---- 5. Zone economics
page("p5zones", "Zone economics", [
    header("hdr", "Zone economics", "How distance, fare and volume relate across pickup zones"),
    *slicer_row("p5"),
    visual("bubble", "scatterChart", 10, 76, 830, 634,
           {"Category": [col("Zones", "Zone")], "X": [mea("Avg Distance")], "Y": [mea("Avg Fare")], "Size": [TC]},
           "Average distance vs. average fare by pickup zone", sub="Bubble size = trips; airports sit top-right"),
    card("z_rpt", "Revenue per Trip", 850, 76, 205, 84, "Revenue per trip"),
    card("z_fpm", "Fare per Mile", 1065, 76, 205, 84, "Fare per mile"),
    card("z_spd", "Avg Speed (mph)", 850, 170, 205, 84, "Average speed (mph)"),
    card("z_tip", "Avg Tip (Card)", 1065, 170, 205, 84, "Average tip (card)"),
    visual("pax", "columnChart", 850, 264, 420, 220, {"Category": [col("Trips", "Passengers")], "Y": [TC]},
           "Trips by passenger count", objects=LABELS),
    visual("paxfare", "columnChart", 850, 494, 420, 216, {"Category": [col("Trips", "Passengers")], "Y": [mea("Avg Fare")]},
           "Average fare by passenger count", objects=single_color(AQUA)),
])

# ---- 6. Dataset
page("p6dataset", "Trip records", [
    header("hdr", "Trip records", "Row-level data after cleaning (fare $0-200, 0-50 mi, 1-6 passengers, Jan 2024)"),
    *slicer_row("p6"),
    card("k_rows", "Trip Count", 10, 76, 300, 84, "Rows after cleaning", units=1),
    card("k_pass", "Avg Passengers", 320, 76, 300, 84, "Average passengers"),
    card("k_card", "Card Share", 630, 76, 300, 84, "Paid by card"),
    card("k_fpm", "Fare per Mile", 940, 76, 330, 84, "Fare per mile"),
    visual("tbl", "tableEx", 10, 170, 1260, 540,
           {"Values": [(col("Trips", "PickupTime"), "Pickup"), (col("Trips", "DropoffTime"), "Drop-off"),
                       (col("Trips", "Passengers"), "Pax"), (col("Trips", "Distance"), "Miles"),
                       (col("Zones", "Zone"), "From"), (col("DropoffZones", "Zone"), "To"),
                       (col("Trips", "Payment"), "Payment"), (col("Trips", "Fare"), "Fare"),
                       (col("Trips", "Tip"), "Tip"), (col("Trips", "Total"), "Total")]},
           "Trip records"),
])

ORDER = ["p1overview", "p2when", "p3where", "p4fares", "p5zones", "p6dataset"]
wj(f"{RP}/definition/pages/pages.json", {
    "$schema": f"{SCH}/pagesMetadata/1.0.0/schema.json", "pageOrder": ORDER, "activePageName": ORDER[0]})

# validate every json file parses
n = 0
for d, _, fs in os.walk(ROOT):
    for f in fs:
        if f.endswith((".json", ".pbip", ".pbir", ".pbism")):
            json.load(open(os.path.join(d, f), encoding="utf-8"))
            n += 1
print("OK, wrote", n, "json files under", ROOT)
