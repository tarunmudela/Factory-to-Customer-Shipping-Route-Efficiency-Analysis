"""Shared data preparation for the Nassau Candy shipping-route project."""
import pandas as pd, numpy as np

FACTORIES = {
    "Lot's O' Nuts":   (32.881893, -111.768036),
    "Wicked Choccy's": (32.076176, -81.088371),
    "Sugar Shack":     (48.11914,  -96.18115),
    "Secret Factory":  (41.446333, -90.565487),
    "The Other Factory": (35.1175, -89.971107),
}
PRODUCT_FACTORY = {
    "Wonka Bar - Nutty Crunch Surprise": "Lot's O' Nuts",
    "Wonka Bar - Fudge Mallows": "Lot's O' Nuts",
    "Wonka Bar -Scrumdiddlyumptious": "Lot's O' Nuts",
    "Wonka Bar - Milk Chocolate": "Wicked Choccy's",
    "Wonka Bar - Triple Dazzle Caramel": "Wicked Choccy's",
    "Laffy Taffy": "Sugar Shack", "SweeTARTS": "Sugar Shack", "Nerds": "Sugar Shack",
    "Fun Dip": "Sugar Shack", "Fizzy Lifting Drinks": "Sugar Shack",
    "Everlasting Gobstopper": "Secret Factory", "Lickable Wallpaper": "Secret Factory",
    "Wonka Gum": "Secret Factory", "Hair Toffee": "The Other Factory",
    "Kazookles": "The Other Factory",
}
ABBR = {'Alabama':'AL','Arizona':'AZ','Arkansas':'AR','California':'CA','Colorado':'CO','Connecticut':'CT',
 'Delaware':'DE','District of Columbia':'DC','Florida':'FL','Georgia':'GA','Idaho':'ID','Illinois':'IL',
 'Indiana':'IN','Iowa':'IA','Kansas':'KS','Kentucky':'KY','Louisiana':'LA','Maine':'ME','Maryland':'MD',
 'Massachusetts':'MA','Michigan':'MI','Minnesota':'MN','Mississippi':'MS','Missouri':'MO','Montana':'MT',
 'Nebraska':'NE','Nevada':'NV','New Hampshire':'NH','New Jersey':'NJ','New Mexico':'NM','New York':'NY',
 'North Carolina':'NC','North Dakota':'ND','Ohio':'OH','Oklahoma':'OK','Oregon':'OR','Pennsylvania':'PA',
 'Rhode Island':'RI','South Carolina':'SC','South Dakota':'SD','Tennessee':'TN','Texas':'TX','Utah':'UT',
 'Vermont':'VT','Virginia':'VA','Washington':'WA','West Virginia':'WV','Wisconsin':'WI','Wyoming':'WY'}
DIVISION_BRIEF = {"Wonka Bar - Nutty Crunch Surprise":"Chocolate","Wonka Bar - Fudge Mallows":"Chocolate","Wonka Bar -Scrumdiddlyumptious":"Chocolate",
 "Wonka Bar - Milk Chocolate":"Chocolate","Wonka Bar - Triple Dazzle Caramel":"Chocolate","Laffy Taffy":"Sugar","SweeTARTS":"Sugar","Nerds":"Sugar",
 "Fun Dip":"Sugar","Fizzy Lifting Drinks":"Other","Everlasting Gobstopper":"Sugar","Hair Toffee":"Sugar","Lickable Wallpaper":"Other",
 "Wonka Gum":"Other","Kazookles":"Other"}
MODE_ORDER = ["Same Day", "First Class", "Second Class", "Standard Class"]

def load(path="Nassau_Candy_Distributor.csv", basis="calibrated"):
    """Load + clean. basis='calibrated' (default) removes the date-shift artefact; 'raw' keeps Ship Date - Order Date as given."""
    if hasattr(path, "seek"): path.seek(0)          # uploaded file objects: rewind before every read
    df = pd.read_csv(path)
    log = {"rows_in": len(df)}
    # --- cleaning -------------------------------------------------------
    for c in ["Country/Region","City","State/Province","Region","Ship Mode","Division","Product Name"]:
        df[c] = df[c].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    # US ZIP codes lost their leading zero (e.g. 2108 -> 02108): restore to 5 digits; Canadian codes stay as given.
    df["Postal Code"] = df["Postal Code"].astype(str).str.strip()
    us = df["Country/Region"] == "United States"
    log["zip_padded"] = int((us & (df["Postal Code"].str.len() < 5)).sum())
    df.loc[us, "Postal Code"] = df.loc[us, "Postal Code"].str.zfill(5)
    log["division_mismatch"] = int((df["Product Name"].map(DIVISION_BRIEF) != df["Division"]).sum())
    df["Order Date"] = pd.to_datetime(df["Order Date"], format="%d-%m-%Y", errors="coerce")
    df["Ship Date"]  = pd.to_datetime(df["Ship Date"],  format="%d-%m-%Y", errors="coerce")
    n = len(df); df = df.dropna(subset=["Order Date","Ship Date"]); log["bad_dates"] = n - len(df)
    n = len(df); df = df.drop_duplicates(); log["duplicates"] = n - len(df)
    df["Raw Lead Time"] = (df["Ship Date"] - df["Order Date"]).dt.days
    # --- calibration of the Ship Date offset ----------------------------
    # Raw lead times sit in bands ~365 days apart (904-915, 1269-1277, 1634-1642): a date-shift artefact.
    # The shift is constant within an Order-ID year cohort, so for each cohort we subtract the median raw lead
    # of its Same Day shipments (true Same Day lead ~ 0). Using the median (not the minimum) avoids a leap-year
    # one-day bias in the 2024 cohort.
    df["Cohort"] = df["Order ID"].str.extract(r"^[A-Z]{2}-(\d{4})")[0]
    df["Cohort"] = df["Cohort"].fillna(df["Order Date"].dt.year.astype(str))
    sd = df[df["Ship Mode"] == "Same Day"].groupby("Cohort")["Raw Lead Time"].median()
    fallback = df.groupby("Cohort")["Raw Lead Time"].min()
    base = df["Cohort"].map(sd).fillna(df["Cohort"].map(fallback))
    df["Offset"] = base
    if basis == "calibrated":
        df["Lead Time"] = df["Raw Lead Time"] - base
    else:
        df["Lead Time"] = df["Raw Lead Time"]
    n = len(df); df = df[df["Lead Time"] >= 0].copy(); log["negative_lead"] = n - len(df)
    log["rows_out"] = len(df); log["basis"] = basis
    # --- features -------------------------------------------------------
    df["Adj Ship Date"] = df["Order Date"] + pd.to_timedelta(df["Lead Time"], unit="D")
    df["Factory"] = df["Product Name"].map(PRODUCT_FACTORY)
    df["Abbr"] = df["State/Province"].map(ABBR)
    df["Route (Region)"] = df["Factory"] + " → " + df["Region"]
    df["Route (State)"]  = df["Factory"] + " → " + df["State/Province"]
    df["Mode Group"] = np.where(df["Ship Mode"] == "Standard Class", "Standard", "Expedited")
    df["Cost per Unit"] = df["Cost"] / df["Units"]
    df["Margin %"] = df["Gross Profit"] / df["Sales"] * 100
    df["Order Month"] = df["Order Date"].dt.to_period("M").dt.to_timestamp()
    df.attrs["log"] = log
    return df

def haversine(lat1, lon1, lat2, lon2):
    p = np.pi/180
    a = np.sin((lat2-lat1)*p/2)**2 + np.cos(lat1*p)*np.cos(lat2*p)*np.sin((lon2-lon1)*p/2)**2
    return 12742*np.arcsin(np.sqrt(a))

def route_table(df, level="Route (Region)", threshold=None):
    thr = threshold if threshold is not None else df["Lead Time"].quantile(0.75)
    g = df.groupby(level).agg(
        Shipments=("Row ID","count"), Orders=("Order ID","nunique"), Avg_Lead=("Lead Time","mean"), Std_Lead=("Lead Time","std"),
        Median_Lead=("Lead Time","median"), Sales=("Sales","sum"), Profit=("Gross Profit","sum"),
        Delay_Pct=("Lead Time", lambda s: (s > thr).mean()*100)).reset_index()
    g["Std_Lead"] = g["Std_Lead"].fillna(0)
    lo, hi = g["Avg_Lead"].min(), g["Avg_Lead"].max()
    g["Efficiency"] = 100 * (1 - (g["Avg_Lead"]-lo)/(hi-lo)) if hi > lo else 100.0
    g = g.sort_values("Avg_Lead").reset_index(drop=True)
    g["Rank"] = g.index + 1
    return g


def rescale_efficiency(g):
    """Re-normalise the efficiency score over exactly the routes in g (100 = fastest shown, 0 = slowest shown)."""
    g = g.copy(); lo, hi = g["Avg_Lead"].min(), g["Avg_Lead"].max()
    g["Efficiency"] = 100 * (1 - (g["Avg_Lead"] - lo) / (hi - lo)) if hi > lo else 100.0
    return g
