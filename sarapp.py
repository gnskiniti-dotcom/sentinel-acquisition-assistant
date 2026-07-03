import streamlit as st
import folium
from streamlit_folium import st_folium
from folium.plugins import Draw
import requests
from pathlib import Path
import pandas as pd

# --- page config ---
st.set_page_config(
    page_title="Sentinel Acquisition Assistant",
    page_icon="🛰️",
    layout="wide"
)

st.title("🛰️ Sentinel Acquisition Assistant")
st.markdown("Download Sentinel-1, Sentinel-2 and Sentinel-3 data for any area of interest.")

# --- session state init ---
for key, default in [
    ("token", None),
    ("scenes", []),
    ("username", ""),
    ("password", ""),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# ============================================================
# STEP 1 — CHOOSE SATELLITE
# ============================================================
st.header("Step 1 — Choose Satellite")

satellite = st.selectbox(
    "Which satellite do you want to download data from?",
    [
        "Sentinel-1 (SAR — radar, works in any weather)",
        "Sentinel-2 (Optical — multispectral, 10m resolution)",
        "Sentinel-3 (Optical/Thermal — 300m, large scale)",
    ],
)

# show description based on selection
if "Sentinel-1" in satellite:
    st.info(
        "Sentinel-1 is a radar satellite — it sees through clouds and works day and night. "
        "Ideal for snow detection using backscatter and coherence."
    )
elif "Sentinel-2" in satellite:
    st.info(
        "Sentinel-2 is an optical satellite with 10m resolution. "
        "Ideal for NDSI (snow index) labels to train your ML model. "
        "Affected by cloud cover."
    )
else:
    st.info(
        "Sentinel-3 provides wide-area optical and thermal coverage at 300m. "
        "Ideal for large-scale snow extent monitoring."
    )

# ============================================================
# STEP 2 — CREDENTIALS
# ============================================================
st.header("Step 2 — Copernicus Credentials")

with st.expander(
    "Enter your Copernicus Data Space credentials",
    expanded=st.session_state.token is None
):
    username = st.text_input("Email", placeholder="your@email.com")
    password = st.text_input("Password", type="password")

    if st.button("Connect"):
        if username and password:
            with st.spinner("Connecting..."):
                try:
                    r = requests.post(
                        "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token",
                        data={
                            "client_id": "cdse-public",
                            "username": username,
                            "password": password,
                            "grant_type": "password",
                        },
                    )
                    r.raise_for_status()
                    st.session_state.token = r.json()["access_token"]
                    st.session_state.username = username
                    st.session_state.password = password
                    st.success("Connected successfully!")
                except Exception as e:
                    st.error(f"Connection failed: {e}")
        else:
            st.warning("Please enter both email and password.")

if st.session_state.token:
    st.success(f"Connected as {st.session_state.username}")

# ============================================================
# STEP 3 — AOI
# ============================================================
st.header("Step 3 — Define Area of Interest")

aoi_method = st.radio(
    "How do you want to define your AOI?",
    ["Draw on map", "Enter coordinates manually"],
    horizontal=True,
)

aoi_coords = None

if aoi_method == "Draw on map":
    st.markdown("Use the rectangle tool (top left of the map) to draw your area.")
    m = folium.Map(location=[35.22, 24.69], zoom_start=5)
    folium.TileLayer("OpenStreetMap").add_to(m)
    Draw(
        draw_options={
            "rectangle": True,
            "polygon": False,
            "circle": False,
            "marker": False,
            "circlemarker": False,
            "polyline": False,
        },
        edit_options={"edit": False},
    ).add_to(m)
    map_output = st_folium(m, width=700, height=450)

    if map_output and map_output.get("last_active_drawing"):
        coords = map_output["last_active_drawing"]["geometry"]["coordinates"][0]
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        aoi_coords = {
            "lon_min": min(lons),
            "lat_min": min(lats),
            "lon_max": max(lons),
            "lat_max": max(lats),
        }
        st.success(
            f"AOI: lon {aoi_coords['lon_min']:.3f} → {aoi_coords['lon_max']:.3f} "
            f"| lat {aoi_coords['lat_min']:.3f} → {aoi_coords['lat_max']:.3f}"
        )
else:
    col1, col2 = st.columns(2)
    with col1:
        lon_min = st.number_input("Longitude min", value=24.50, format="%.4f")
        lat_min = st.number_input("Latitude min", value=35.08, format="%.4f")
    with col2:
        lon_max = st.number_input("Longitude max", value=24.90, format="%.4f")
        lat_max = st.number_input("Latitude max", value=35.36, format="%.4f")

    aoi_coords = {
        "lon_min": lon_min,
        "lat_min": lat_min,
        "lon_max": lon_max,
        "lat_max": lat_max,
    }

    center_lat = (lat_min + lat_max) / 2
    center_lon = (lon_min + lon_max) / 2
    m = folium.Map(location=[center_lat, center_lon], zoom_start=8)
    folium.Rectangle(
        bounds=[[lat_min, lon_min], [lat_max, lon_max]],
        color="#1D9E75",
        fill=True,
        fill_opacity=0.2,
    ).add_to(m)
    st_folium(m, width=700, height=350)

# ============================================================
# STEP 4 — SATELLITE-SPECIFIC OPTIONS
# ============================================================
st.header("Step 4 — Product Options")

if "Sentinel-1" in satellite:
    st.subheader("Sentinel-1 options")
    col1, col2 = st.columns(2)
    with col1:
        s1_product = st.selectbox(
            "Product type",
            ["GRD (analysis ready)", "SLC (interferometry)"]
        )
    with col2:
        s1_polarisation = st.selectbox(
            "Polarisation",
            ["VV VH (dual-pol)", "VV", "VH"]
        )
    s1_orbit = st.selectbox(
        "Orbit direction",
        ["Any", "Ascending", "Descending"]
    )
    winter_only = st.checkbox("Winter only (Oct–Apr)", value=True)

elif "Sentinel-2" in satellite:
    st.subheader("Sentinel-2 options")
    col1, col2 = st.columns(2)
    with col1:
        s2_level = st.multiselect(
            "Product level",
            ["L1C (top of atmosphere)", "L2A (surface reflectance)"],
            default=["L2A (surface reflectance)"],
        )
    with col2:
        cloud_cover = st.slider(
            "Maximum cloud cover %",
            min_value=0,
            max_value=100,
            value=30,
            step=5,
        )
    winter_only = st.checkbox("Winter only (Oct–Apr)", value=True)

else:
    st.subheader("Sentinel-3 options")
    s3_product = st.multiselect(
        "Product type",
        [
            "OLCI (optical, 300m — snow extent)",
            "SLSTR (thermal — surface temperature)",
        ],
        default=["OLCI (optical, 300m — snow extent)"],
    )
    winter_only = st.checkbox("Winter only (Oct–Apr)", value=True)

# ============================================================
# STEP 5 — DATE RANGE
# ============================================================
st.header("Step 5 — Date Range")

col1, col2 = st.columns(2)
with col1:
    start_date = st.date_input("Start date", value=pd.Timestamp("2023-10-01"))
with col2:
    end_date = st.date_input("End date", value=pd.Timestamp("2024-04-30"))

# ============================================================
# STEP 6 — QUERY
# ============================================================
st.header("Step 6 — Query Available Scenes")

def refresh_token():
    r = requests.post(
        "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token",
        data={
            "client_id": "cdse-public",
            "username": st.session_state.username,
            "password": st.session_state.password,
            "grant_type": "password",
        },
    )
    r.raise_for_status()
    return r.json()["access_token"]

def build_filter(collection, extra_filters, aoi_wkt, start_str, end_str):
    return (
        f"Collection/Name eq '{collection}' "
        f"and OData.CSC.Intersects(area=geography'SRID=4326;{aoi_wkt}') "
        f"{extra_filters}"
        f"and ContentDate/Start gt {start_str}T00:00:00.000Z "
        f"and ContentDate/Start lt {end_str}T00:00:00.000Z"
    )

def run_query(filter_str, token):
    all_scenes = []
    skip = 0
    while True:
        params = {
            "$filter": filter_str,
            "$top": 100,
            "$skip": skip,
            "$orderby": "ContentDate/Start asc",
        }
        headers = {"Authorization": f"Bearer {token}"}
        r = requests.get(
            "https://catalogue.dataspace.copernicus.eu/odata/v1/Products",
            params=params,
            headers=headers,
        )
        r.raise_for_status()
        batch = r.json()["value"]
        if not batch:
            break
        all_scenes.extend(batch)
        if len(batch) < 100:
            break
        skip += 100
    return all_scenes

if st.button("🔍 Query Copernicus", disabled=st.session_state.token is None):
    if aoi_coords is None:
        st.error("Please define your AOI first.")
    else:
        aoi_wkt = (
            f"POLYGON(("
            f"{aoi_coords['lon_min']} {aoi_coords['lat_min']}, "
            f"{aoi_coords['lon_max']} {aoi_coords['lat_min']}, "
            f"{aoi_coords['lon_max']} {aoi_coords['lat_max']}, "
            f"{aoi_coords['lon_min']} {aoi_coords['lat_max']}, "
            f"{aoi_coords['lon_min']} {aoi_coords['lat_min']}"
            f"))"
        )
        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")

        with st.spinner("Querying Copernicus..."):
            try:
                token = refresh_token()
                all_scenes = []

                if "Sentinel-1" in satellite:
                    product_type = "GRD" if "GRD" in s1_product else "SLC"
                    pol = s1_polarisation.split(" (")[0].replace(" ", "&")
                    extra = (
                        f"and Attributes/OData.CSC.StringAttribute/any("
                        f"att:att/Name eq 'productType' "
                        f"and att/OData.CSC.StringAttribute/Value eq '{product_type}') "
                        f"and Attributes/OData.CSC.StringAttribute/any("
                        f"att:att/Name eq 'polarisationChannels' "
                        f"and att/OData.CSC.StringAttribute/Value eq '{pol}') "
                    )
                    f = build_filter("SENTINEL-1", extra, aoi_wkt, start_str, end_str)
                    all_scenes = run_query(f, token)

                elif "Sentinel-2" in satellite:
                    for level in s2_level:
                        product_type = "S2MSI1C" if "L1C" in level else "S2MSI2A"
                        extra = (
                            f"and Attributes/OData.CSC.StringAttribute/any("
                            f"att:att/Name eq 'productType' "
                            f"and att/OData.CSC.StringAttribute/Value eq '{product_type}') "
                            f"and Attributes/OData.CSC.DoubleAttribute/any("
                            f"att:att/Name eq 'cloudCover' "
                            f"and att/OData.CSC.DoubleAttribute/Value le {cloud_cover}.00) "
                        )
                        f = build_filter("SENTINEL-2", extra, aoi_wkt, start_str, end_str)
                        scenes = run_query(f, token)
                        all_scenes.extend(scenes)

                else:
                    for product in s3_product:
                        if "OLCI" in product:
                            product_type = "OL_2_LFR___"
                        else:
                            product_type = "SL_2_LST___"
                        extra = (
                            f"and Attributes/OData.CSC.StringAttribute/any("
                            f"att:att/Name eq 'productType' "
                            f"and att/OData.CSC.StringAttribute/Value eq '{product_type}') "
                        )
                        f = build_filter("SENTINEL-3", extra, aoi_wkt, start_str, end_str)
                        scenes = run_query(f, token)
                        all_scenes.extend(scenes)

                # parse results
                rows = []
                for s in all_scenes:
                    try:
                        date = s["ContentDate"]["Start"][:10]
                        month = int(date[5:7])
                        if winter_only and month not in [10, 11, 12, 1, 2, 3, 4]:
                            continue
                        row = {
                            "date": date,
                            "name": s["Name"],
                            "size_gb": round(s["ContentLength"] / 1e9, 2),
                            "id": s["Id"],
                        }
                        if "Sentinel-1" in satellite:
                            parts = s["Name"].split("_")
                            abs_orbit = int(parts[6])
                            rel_orbit = ((abs_orbit - 73) % 175) + 1
                            hour = int(parts[4][9:11])
                            row["relative_orbit"] = rel_orbit
                            row["pass"] = "afternoon" if hour >= 12 else "morning"
                        rows.append(row)
                    except Exception:
                        continue

                st.session_state.scenes = rows
                st.success(f"Found {len(rows)} scenes.")

            except Exception as e:
                st.error(f"Query failed: {e}")

# ============================================================
# STEP 7 — RESULTS & DOWNLOAD
# ============================================================
if st.session_state.scenes:
    df = pd.DataFrame(st.session_state.scenes)

    st.header("Step 7 — Select & Download")

    if "Sentinel-1" in satellite:
        st.subheader("Available orbits")
        orbit_summary = (
            df.groupby(["relative_orbit", "pass"])
            .agg(
                scenes=("date", "count"),
                total_gb=("size_gb", "sum"),
                first_date=("date", "min"),
                last_date=("date", "max"),
            )
            .reset_index()
            .sort_values("scenes", ascending=False)
        )
        orbit_summary["total_gb"] = orbit_summary["total_gb"].round(1)
        st.dataframe(orbit_summary, use_container_width=True)

        orbit_options = sorted(df["relative_orbit"].unique().tolist())
        selected_orbit = st.selectbox("Select relative orbit to download", orbit_options)
        filtered_df = df[df["relative_orbit"] == selected_orbit].copy()
    else:
        st.subheader("Available scenes")
        st.dataframe(df[["date", "name", "size_gb"]], use_container_width=True)
        filtered_df = df.copy()

    total_gb = filtered_df["size_gb"].sum()
    st.info(f"{len(filtered_df)} scenes — ~{total_gb:.1f} GB total")

    download_dir = st.text_input(
        "Download folder",
        value=str(Path.home() / "sentinel_downloads"),
    )

    if st.button("⬇️ Start Download"):
        download_path = Path(download_dir)
        download_path.mkdir(parents=True, exist_ok=True)

        progress_bar = st.progress(0)
        status_text = st.empty()
        scenes_list = filtered_df.to_dict("records")
        token = refresh_token()

        for i, scene in enumerate(scenes_list):
            output_path = download_path / f"{scene['name']}.zip"

            if output_path.exists():
                status_text.text(f"Scene {i+1}/{len(scenes_list)}: already exists, skipping")
            else:
                status_text.text(f"Scene {i+1}/{len(scenes_list)}: downloading {scene['name'][-30:]}")
                try:
                    url = f"https://zipper.dataspace.copernicus.eu/odata/v1/Products({scene['id']})/$value"
                    r = requests.get(
                        url,
                        headers={"Authorization": f"Bearer {token}"},
                        stream=True,
                    )
                    r.raise_for_status()
                    with open(output_path, "wb") as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)
                    status_text.text(f"Scene {i+1}/{len(scenes_list)}: done ✓")
                except Exception as e:
                    status_text.text(f"Scene {i+1}/{len(scenes_list)}: failed — {e}")

            if (i + 1) % 5 == 0:
                token = refresh_token()

            progress_bar.progress((i + 1) / len(scenes_list))

        st.success(f"Download complete! Files saved to {download_dir}")