
import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from pathlib import Path
from dotenv import load_dotenv
import os
from urllib.parse import quote_plus

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Urban Pulse | NYC 311 Analytics",
    page_icon="🏙️",
    layout="wide"
)

# --------------------------------------------------
# 2. DATABASE CONNECTION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "urban_pulse")

@st.cache_resource
def get_engine():
    if not DB_USER or not DB_PASSWORD:
        raise ValueError(
            "DB_USER or DB_PASSWORD is missing in your .env file."
        )

    password = quote_plus(DB_PASSWORD)

    connection_string = (
        f"mysql+pymysql://{DB_USER}:{password}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )

    return create_engine(connection_string)

# --------------------------------------------------
# 3. LOAD DATA FROM MYSQL
# --------------------------------------------------

@st.cache_data(ttl=300)
def load_data():
    engine = get_engine()

    query = "SELECT * FROM nyc311_requests"

    with engine.connect() as connection:
        df = pd.read_sql(text(query), connection)

    return df

try:
    df = load_data()

except Exception as e:
    st.error("Unable to connect to MySQL or load the table.")
    st.code(str(e))
    st.info(
        "Check your .env settings, MySQL server, "
        "database name and table name."
    )
    st.stop()

if df.empty:
    st.warning("The MySQL table contains no records.")
    st.stop()

# --------------------------------------------------
# 4. DATA PREPARATION
# --------------------------------------------------

required_columns = [
    "unique_key",
    "created_date",
    "closed_date",
    "agency",
    "complaint_type",
    "borough",
    "latitude",
    "longitude"
]

missing_columns = [
    col for col in required_columns if col not in df.columns
]

if missing_columns:
    st.error(f"Missing required columns: {missing_columns}")
    st.stop()

df["created_date"] = pd.to_datetime(
    df["created_date"], errors="coerce"
)

df["closed_date"] = pd.to_datetime(
    df["closed_date"], errors="coerce"
)

df["latitude"] = pd.to_numeric(
    df["latitude"], errors="coerce"
)

df["longitude"] = pd.to_numeric(
    df["longitude"], errors="coerce"
)

if "resolution_hours" in df.columns:
    df["resolution_hours"] = pd.to_numeric(
        df["resolution_hours"], errors="coerce"
    )
else:
    df["resolution_hours"] = (
        df["closed_date"] - df["created_date"]
    ).dt.total_seconds() / 3600

df["is_closed"] = df["closed_date"].notna()

# Remove invalid or negative resolution durations
df.loc[
    df["resolution_hours"] < 0,
    "resolution_hours"
] = None

df["created_date_only"] = df["created_date"].dt.date

# --------------------------------------------------
# 5. DASHBOARD TITLE
# --------------------------------------------------

st.title("🏙️ Urban Pulse")
st.subheader("NYC 311 Service Request Analytics")

st.markdown(
    "An interactive analysis of New York City "
    "311 service requests using Python, MySQL and Streamlit."
)

st.caption(
    f"Data loaded from MySQL | Records available: {len(df):,}"
)

# --------------------------------------------------
# 6. SIDEBAR FILTERS
# --------------------------------------------------

st.sidebar.title("Dashboard Filters")

valid_dates = df["created_date"].dropna()

if valid_dates.empty:
    st.error("No valid request creation dates are available.")
    st.stop()

min_date = valid_dates.min().date()
max_date = valid_dates.max().date()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

borough_options = sorted(
    df["borough"].dropna().astype(str).unique()
)

selected_boroughs = st.sidebar.multiselect(
    "Select Borough",
    borough_options,
    default=borough_options
)

complaint_options = sorted(
    df["complaint_type"].dropna().astype(str).unique()
)

selected_complaints = st.sidebar.multiselect(
    "Select Complaint Type",
    complaint_options
)

# --------------------------------------------------
# 7. APPLY FILTERS
# --------------------------------------------------

filtered_df = df.copy()

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range

    filtered_df = filtered_df[
        filtered_df["created_date_only"].notna()
        & (filtered_df["created_date_only"] >= start_date)
        & (filtered_df["created_date_only"] <= end_date)
    ]

if selected_boroughs:
    filtered_df = filtered_df[
        filtered_df["borough"].astype(str).isin(
            selected_boroughs
        )
    ]
else:
    filtered_df = filtered_df.iloc[0:0]

if selected_complaints:
    filtered_df = filtered_df[
        filtered_df["complaint_type"].astype(str).isin(
            selected_complaints
        )
    ]

if filtered_df.empty:
    st.warning("No records match your selected filters.")
    st.stop()

# --------------------------------------------------
# 8. FIVE MAIN KPIs
# --------------------------------------------------

total_requests = filtered_df["unique_key"].nunique()

closed_mask = filtered_df["is_closed"]

closed_percentage = closed_mask.mean() * 100

open_requests = (~closed_mask).sum()

valid_resolution = filtered_df[
    "resolution_hours"
].dropna()

median_resolution = (
    valid_resolution.median()
    if not valid_resolution.empty
    else None
)

over_72_percentage = (
    (valid_resolution > 72).mean() * 100
    if not valid_resolution.empty
    else None
)

st.divider()
st.header("📊 Key Performance Indicators")

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric(
    "Total Requests",
    f"{total_requests:,}"
)

col2.metric(
    "Recorded Closure",
    f"{closed_percentage:.1f}%"
)

col3.metric(
    "Open Requests",
    f"{open_requests:,}"
)

col4.metric(
    "Median Resolution",
    (
        f"{median_resolution:.1f} hrs"
        if median_resolution is not None
        else "N/A"
    )
)

col5.metric(
    "Over 72 Hours",
    (
        f"{over_72_percentage:.1f}%"
        if over_72_percentage is not None
        else "N/A"
    )
)

st.divider()

# --------------------------------------------------
# 9. NAVIGATION
# --------------------------------------------------

page = st.sidebar.radio(
    "Choose Analysis",
    [
        "Overview",
        "Complaint Analysis",
        "Borough Analysis",
        "Agency Workload",
        "Temporal Trends",
        "Resolution Analysis",
        "Geographic Analysis"
    ]
)

# --------------------------------------------------
# 10. OVERVIEW
# --------------------------------------------------

if page == "Overview":

    st.header("📈 Overall Service Request Overview")

    left, right = st.columns(2)

    with left:
        st.subheader("Top 10 Complaint Types")

        complaint_data = (
            filtered_df["complaint_type"]
            .value_counts()
            .head(10)
            .reset_index()
        )

        complaint_data.columns = [
            "Complaint Type", "Requests"
        ]

        fig = px.bar(
            complaint_data,
            x="Requests",
            y="Complaint Type",
            orientation="h",
            title="Most Reported Complaints"
        )

        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Requests by Borough")

        borough_data = (
            filtered_df["borough"]
            .value_counts()
            .reset_index()
        )

        borough_data.columns = ["Borough", "Requests"]

        fig = px.pie(
            borough_data,
            names="Borough",
            values="Requests",
            title="Borough-wise Distribution"
        )

        st.plotly_chart(fig, use_container_width=True)

# --------------------------------------------------
# 11. COMPLAINT ANALYSIS
# --------------------------------------------------

elif page == "Complaint Analysis":

    st.header("📋 Complaint Analysis")

    complaint_data = (
        filtered_df["complaint_type"]
        .value_counts()
        .head(15)
        .reset_index()
    )

    complaint_data.columns = [
        "Complaint Type", "Requests"
    ]

    fig = px.bar(
        complaint_data,
        x="Complaint Type",
        y="Requests",
        title="Top 15 Complaint Categories"
    )

    fig.update_layout(xaxis_tickangle=-45)

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Complaint Details")
    st.dataframe(complaint_data, use_container_width=True)

# --------------------------------------------------
# 12. BOROUGH ANALYSIS
# --------------------------------------------------

elif page == "Borough Analysis":

    st.header("🗽 Borough Analysis")

    borough_data = (
        filtered_df.groupby("borough")
        .size()
        .reset_index(name="Requests")
        .sort_values("Requests", ascending=False)
    )

    fig = px.bar(
        borough_data,
        x="borough",
        y="Requests",
        title="Requests Across NYC Boroughs"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Borough Statistics")
    st.dataframe(borough_data, use_container_width=True)

# --------------------------------------------------
# 13. AGENCY WORKLOAD
# --------------------------------------------------

elif page == "Agency Workload":

    st.header("🏢 Agency Workload Analysis")

    agency_data = (
        filtered_df.groupby("agency")
        .size()
        .reset_index(name="Requests")
        .sort_values("Requests", ascending=False)
    )

    fig = px.bar(
        agency_data,
        x="agency",
        y="Requests",
        title="Requests Handled by Each Agency"
    )

    st.plotly_chart(fig, use_container_width=True)

    closure_data = (
        filtered_df.groupby("agency")
        .agg(
            Total_Requests=("unique_key", "count"),
            Closed_Requests=("is_closed", "sum")
        )
        .reset_index()
    )

    closure_data["Closure_Percentage"] = (
        closure_data["Closed_Requests"]
        / closure_data["Total_Requests"] * 100
    )

    st.subheader("Agency Closure Statistics")
    st.dataframe(closure_data, use_container_width=True)

# --------------------------------------------------
# 14. TEMPORAL TRENDS
# --------------------------------------------------

elif page == "Temporal Trends":

    st.header("⏰ Temporal Trends Analysis")

    temporal_df = filtered_df.dropna(
        subset=["created_date"]
    ).copy()

    temporal_df["Month"] = (
        temporal_df["created_date"].dt.to_period("M").astype(str)
    )

    monthly_data = (
        temporal_df.groupby("Month")
        .size()
        .reset_index(name="Requests")
    )

    fig = px.line(
        monthly_data,
        x="Month",
        y="Requests",
        markers=True,
        title="Monthly Request Trends"
    )

    st.plotly_chart(fig, use_container_width=True)

    temporal_df["Weekday"] = (
        temporal_df["created_date"].dt.day_name()
    )

    weekday_order = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ]

    weekday_data = (
        temporal_df["Weekday"]
        .value_counts()
        .reindex(weekday_order, fill_value=0)
        .rename_axis("Weekday")
        .reset_index(name="Requests")
    )

    fig = px.bar(
        weekday_data,
        x="Weekday",
        y="Requests",
        title="Requests by Day of Week"
    )

    st.plotly_chart(fig, use_container_width=True)

    temporal_df["Hour"] = (
        temporal_df["created_date"].dt.hour
    )

    hourly_data = (
        temporal_df.groupby("Hour")
        .size()
        .reset_index(name="Requests")
    )

    fig = px.line(
        hourly_data,
        x="Hour",
        y="Requests",
        markers=True,
        title="Requests by Hour of Day"
    )

    st.plotly_chart(fig, use_container_width=True)

# --------------------------------------------------
# 15. RESOLUTION ANALYSIS
# --------------------------------------------------

elif page == "Resolution Analysis":

    st.header("⏳ Resolution Time Analysis")

    resolution_df = filtered_df.dropna(
        subset=["resolution_hours"]
    )

    if resolution_df.empty:
        st.warning("No valid resolution durations are available.")
    else:
        fig = px.histogram(
            resolution_df,
            x="resolution_hours",
            nbins=40,
            title="Distribution of Resolution Hours"
        )

        st.plotly_chart(fig, use_container_width=True)

        agency_resolution = (
            resolution_df.groupby("agency")
            ["resolution_hours"]
            .median()
            .reset_index()
            .rename(
                columns={
                    "resolution_hours": "Median Hours"
                }
            )
            .sort_values("Median Hours", ascending=False)
        )

        fig = px.bar(
            agency_resolution,
            x="agency",
            y="Median Hours",
            title="Median Resolution Time by Agency"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Requests Taking More Than 72 Hours")

        slow_requests = resolution_df[
            resolution_df["resolution_hours"] > 72
        ]

        st.metric(
            "Requests Over 72 Hours",
            f"{len(slow_requests):,}"
        )

        st.dataframe(
            slow_requests[
                [
                    "unique_key",
                    "agency",
                    "complaint_type",
                    "borough",
                    "resolution_hours"
                ]
            ].head(100),
            use_container_width=True
        )

# --------------------------------------------------
# 16. GEOGRAPHIC ANALYSIS
# --------------------------------------------------

elif page == "Geographic Analysis":

    st.header("📍 Geographic Request Analysis")

    map_df = filtered_df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    map_df = map_df[
        map_df["latitude"].between(-90, 90)
        & map_df["longitude"].between(-180, 180)
    ]

    st.write(
        f"Requests with available coordinates: {len(map_df):,}"
    )

    if map_df.empty:
        st.warning("No valid coordinates are available.")
    else:
        st.map(
            map_df.rename(
                columns={
                    "latitude": "lat",
                    "longitude": "lon"
                }
            )[["lat", "lon"]]
        )

# --------------------------------------------------
# 17. DATA PREVIEW
# --------------------------------------------------

st.divider()

st.header("🔎 Filtered Data Preview")

st.write(
    f"Showing up to 100 records from "
    f"{len(filtered_df):,} filtered rows."
)

st.dataframe(
    filtered_df.head(100),
    use_container_width=True
)

# --------------------------------------------------
# 18. FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Urban Pulse | NYC 311 Service Request Analytics "
    "| Python • MySQL • Streamlit"
)

st.caption(
    "Note: Recorded closure does not establish customer "
    "satisfaction or verified resolution. The 72-hour "
    "threshold is an illustrative project benchmark, "
    "not an official SLA."
)
