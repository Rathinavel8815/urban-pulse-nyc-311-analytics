
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# ---------------------------------
# 1. PAGE CONFIGURATION
# ---------------------------------
st.set_page_config(
    page_title="Urban Pulse | NYC 311 Analytics",
    page_icon="🏙️",
    layout="wide"
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "deployment"
    / "nyc311_dashboard_sample.csv"
)

# ---------------------------------
# 2. LOAD DATA
# ---------------------------------
@st.cache_data
def load_data():
    df = pd.read_csv(DATA_PATH, low_memory=False)

    df["created_date"] = pd.to_datetime(
        df["created_date"], errors="coerce"
    )

    df["closed_date"] = pd.to_datetime(
        df["closed_date"], errors="coerce"
    )

    df["resolution_hours"] = pd.to_numeric(
        df["resolution_hours"], errors="coerce"
    )

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    df["is_closed"] = df["closed_date"].notna()

    return df


try:
    df = load_data()
except Exception as e:
    st.error(f"Unable to load dataset: {e}")
    st.stop()

# ---------------------------------
# 3. TITLE
# ---------------------------------
st.title("🏙️ Urban Pulse")
st.subheader("NYC 311 Service Request Analytics")

st.caption(
    "Interactive analysis of a 10,000-record sample "
    "from NYC 311 service requests."
)

# ---------------------------------
# 4. SIDEBAR FILTERS
# ---------------------------------
st.sidebar.header("Dashboard Filters")

valid_dates = df["created_date"].dropna()

if valid_dates.empty:
    st.error("No valid created dates found.")
    st.stop()

min_date = valid_dates.min().date()
max_date = valid_dates.max().date()

date_range = st.sidebar.date_input(
    "Created Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

boroughs = sorted(
    df["borough"].dropna().astype(str).unique()
)

selected_boroughs = st.sidebar.multiselect(
    "Select Borough",
    boroughs,
    default=boroughs
)

complaints = sorted(
    df["complaint_type"].dropna().astype(str).unique()
)

selected_complaints = st.sidebar.multiselect(
    "Select Complaint Type",
    complaints
)

# ---------------------------------
# 5. APPLY FILTERS
# ---------------------------------
filtered = df.copy()

if len(date_range) == 2:
    start_date, end_date = date_range

    filtered = filtered[
        filtered["created_date"].dt.date.between(
            start_date, end_date
        )
    ]

if selected_boroughs:
    filtered = filtered[
        filtered["borough"].astype(str).isin(selected_boroughs)
    ]

if selected_complaints:
    filtered = filtered[
        filtered["complaint_type"].astype(str).isin(
            selected_complaints
        )
    ]

st.sidebar.caption(f"Filtered records: {len(filtered):,}")

if filtered.empty:
    st.warning("No records match the selected filters.")
    st.stop()

# ---------------------------------
# 6. KPI CALCULATIONS
# ---------------------------------
total_requests = filtered["unique_key"].nunique()

closed_requests = filtered[
    filtered["is_closed"]
]

open_requests = filtered[
    ~filtered["is_closed"]
]

closed_percentage = (
    len(closed_requests) / len(filtered) * 100
)

valid_resolution = filtered[
    filtered["resolution_hours"].notna()
    & (filtered["resolution_hours"] >= 0)
]

median_resolution = (
    valid_resolution["resolution_hours"].median()
    if not valid_resolution.empty else 0
)

over_72 = (
    (valid_resolution["resolution_hours"] > 72).mean() * 100
    if not valid_resolution.empty else 0
)

# ---------------------------------
# 7. KPI DISPLAY
# ---------------------------------
st.header("Key Performance Indicators")

c1, c2, c3, c4, c5 = st.columns(5)

c1.metric("Total Requests", f"{total_requests:,}")
c2.metric("Recorded Closure", f"{closed_percentage:.1f}%")
c3.metric("Open Requests", f"{len(open_requests):,}")
c4.metric("Median Resolution", f"{median_resolution:.1f} hrs")
c5.metric("Over 72 Hours", f"{over_72:.1f}%")

st.divider()

# ---------------------------------
# 8. COMPLAINT ANALYSIS
# ---------------------------------
st.header("Complaint Analysis")

complaint_data = (
    filtered["complaint_type"]
    .fillna("Unknown")
    .value_counts()
    .head(10)
    .reset_index()
)

complaint_data.columns = ["Complaint Type", "Requests"]

fig1 = px.bar(
    complaint_data,
    x="Requests",
    y="Complaint Type",
    orientation="h",
    title="Top 10 Complaint Types"
)

st.plotly_chart(fig1, use_container_width=True)

# ---------------------------------
# 9. BOROUGH ANALYSIS
# ---------------------------------
st.header("Borough Analysis")

borough_data = (
    filtered.groupby("borough", dropna=False)
    .size()
    .reset_index(name="Requests")
)

borough_data["borough"] = (
    borough_data["borough"].fillna("Unknown")
)

fig2 = px.bar(
    borough_data,
    x="borough",
    y="Requests",
    title="Requests by Borough"
)

st.plotly_chart(fig2, use_container_width=True)

# ---------------------------------
# 10. AGENCY WORKLOAD
# ---------------------------------
st.header("Agency Workload")

agency_data = (
    filtered.groupby("agency_name", dropna=False)
    .size()
    .reset_index(name="Requests")
    .sort_values("Requests", ascending=False)
    .head(10)
)

agency_data["agency_name"] = (
    agency_data["agency_name"].fillna("Unknown")
)

fig3 = px.bar(
    agency_data,
    x="agency_name",
    y="Requests",
    title="Top 10 Agencies by Request Volume"
)

st.plotly_chart(fig3, use_container_width=True)

# ---------------------------------
# 11. TEMPORAL TRENDS
# ---------------------------------
st.header("Temporal Trends")

temporal_data = (
    filtered.dropna(subset=["created_date"])
    .assign(
        month=lambda x: x["created_date"].dt.to_period("M").astype(str)
    )
    .groupby("month")
    .size()
    .reset_index(name="Requests")
)

fig4 = px.line(
    temporal_data,
    x="month",
    y="Requests",
    markers=True,
    title="Monthly Service Request Trend"
)

st.plotly_chart(fig4, use_container_width=True)

# ---------------------------------
# 12. RESOLUTION ANALYSIS
# ---------------------------------
st.header("Resolution Analysis")

if not valid_resolution.empty:
    fig5 = px.histogram(
        valid_resolution,
        x="resolution_hours",
        nbins=40,
        title="Distribution of Resolution Hours"
    )

    st.plotly_chart(fig5, use_container_width=True)
else:
    st.info("No valid resolution durations available.")

# ---------------------------------
# 13. GEOGRAPHIC ANALYSIS
# ---------------------------------
st.header("Geographic Analysis")

map_data = filtered.dropna(
    subset=["latitude", "longitude"]
)

map_data = map_data[
    map_data["latitude"].between(40, 42)
    & map_data["longitude"].between(-75, -72)
]

if not map_data.empty:
    st.map(
        map_data.rename(
            columns={"latitude": "lat", "longitude": "lon"}
        )[["lat", "lon"]]
    )
else:
    st.info("No valid geographic coordinates available.")

# ---------------------------------
# 14. DATA TABLE
# ---------------------------------
st.header("Request Data")

st.dataframe(
    filtered.head(500),
    use_container_width=True
)

# ---------------------------------
# 15. DOWNLOAD
# ---------------------------------
csv_data = filtered.to_csv(index=False).encode("utf-8")

st.download_button(
    label="Download Filtered Data",
    data=csv_data,
    file_name="urban_pulse_filtered_data.csv",
    mime="text/csv"
)

# ---------------------------------
# 16. FOOTER
# ---------------------------------
st.divider()

st.caption(
    "Data source: NYC Open Data – 311 Service Requests. "
    "This dashboard uses a 10,000-record sample. "
    "Recorded closure does not necessarily indicate customer satisfaction. "
    "The 72-hour threshold is an illustrative analytical threshold, "
    "not an official SLA."
)
