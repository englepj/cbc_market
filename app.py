"""
app.py — CBC Market Area Census Dashboard
Pulls ACS 5-Year Estimates for Benton, Franklin, and border counties.

Run:
    streamlit run app.py
"""

import os
import requests
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

CENSUS_BASE = "https://api.census.gov/data"
CHUNK_SIZE  = 44   # Census API max ≈50 vars per request; leaving headroom for NAME

# ── BLS OES ───────────────────────────────────────────────────────────────────

BLS_API  = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
BLS_CBSA = 28420  # Kennewick-Richland-Pasco MSA

# SOC code → (occupation title, typical entry credential, CBC program label)
CBC_PROGRAMS = {
    "29-1141": ("Registered Nurses",        "Associate's",  "Nursing (ADN)"),
    "29-2061": ("LPN / LVN",               "Certificate",  "Practical Nursing"),
    "31-9092": ("Medical Assistants",       "Certificate",  "Medical Assisting"),
    "31-9091": ("Dental Assistants",        "Certificate",  "Dental Assisting"),
    "15-1252": ("Software Developers",      "Bachelor's",   "Computer Science"),
    "15-1232": ("IT Support Specialists",   "Associate's",  "Information Technology"),
    "13-2011": ("Accountants",              "Bachelor's",   "Accounting / Business"),
    "11-1021": ("General Mgrs / Ops Mgrs",  "Bachelor's",   "Business Administration"),
    "47-2111": ("Electricians",             "Certificate",  "Electrical Technology"),
    "49-9021": ("HVAC Technicians",         "Certificate",  "HVAC Technology"),
    "51-4121": ("Welders",                  "Certificate",  "Welding Technology"),
    "47-2061": ("Construction Laborers",    "Certificate",  "Construction Mgmt"),
    "53-3032": ("Truck Drivers",            "Certificate",  "CDL / Transportation"),
    "33-3051": ("Police Officers",          "Associate's",  "Criminal Justice"),
}

CRED_COLORS = {
    "Certificate":  "#6B9EC7",
    "Associate's":  "#003366",
    "Bachelor's":   "#C5A800",
}

# ── Geography ─────────────────────────────────────────────────────────────────

COUNTIES = {
    "Benton County, WA":      {"state": "53", "county": "005", "primary": True},
    "Franklin County, WA":    {"state": "53", "county": "021", "primary": True},
    "Adams County, WA":       {"state": "53", "county": "001", "primary": False},
    "Grant County, WA":       {"state": "53", "county": "025", "primary": False},
    "Klickitat County, WA":   {"state": "53", "county": "039", "primary": False},
    "Walla Walla County, WA": {"state": "53", "county": "071", "primary": False},
    "Yakima County, WA":      {"state": "53", "county": "077", "primary": False},
    "Umatilla County, OR":    {"state": "41", "county": "059", "primary": False},
}

ACS_YEARS = [2023, 2022, 2021, 2020, 2019]

# ── ACS Variable definitions ──────────────────────────────────────────────────

# B01001: Sex by Age — male (_003–_025) and female (_027–_049)
AGE_M = {
    "B01001_003E": "Under 5",   "B01001_004E": "5–9",    "B01001_005E": "10–14",
    "B01001_006E": "15–17",     "B01001_007E": "18–19",  "B01001_008E": "20",
    "B01001_009E": "21",        "B01001_010E": "22–24",  "B01001_011E": "25–29",
    "B01001_012E": "30–34",     "B01001_013E": "35–39",  "B01001_014E": "40–44",
    "B01001_015E": "45–49",     "B01001_016E": "50–54",  "B01001_017E": "55–59",
    "B01001_018E": "60–61",     "B01001_019E": "62–64",  "B01001_020E": "65–66",
    "B01001_021E": "67–69",     "B01001_022E": "70–74",  "B01001_023E": "75–79",
    "B01001_024E": "80–84",     "B01001_025E": "85+",
}
AGE_F = {
    "B01001_027E": "Under 5",   "B01001_028E": "5–9",    "B01001_029E": "10–14",
    "B01001_030E": "15–17",     "B01001_031E": "18–19",  "B01001_032E": "20",
    "B01001_033E": "21",        "B01001_034E": "22–24",  "B01001_035E": "25–29",
    "B01001_036E": "30–34",     "B01001_037E": "35–39",  "B01001_038E": "40–44",
    "B01001_039E": "45–49",     "B01001_040E": "50–54",  "B01001_041E": "55–59",
    "B01001_042E": "60–61",     "B01001_043E": "62–64",  "B01001_044E": "65–66",
    "B01001_045E": "67–69",     "B01001_046E": "70–74",  "B01001_047E": "75–79",
    "B01001_048E": "80–84",     "B01001_049E": "85+",
}
AGE_BUCKETS = {
    "Under 15":     ["Under 5", "5–9", "10–14"],
    "15–17 (HS)":   ["15–17"],
    "18–24":        ["18–19", "20", "21", "22–24"],
    "25–34":        ["25–29", "30–34"],
    "35–44":        ["35–39", "40–44"],
    "45–54":        ["45–49", "50–54"],
    "55–64":        ["55–59", "60–61", "62–64"],
    "65+":          ["65–66", "67–69", "70–74", "75–79", "80–84", "85+"],
}

# B15003: Educational Attainment (population 25+)
# API table has 25 variables (_001–_025); grades 1–8 are each a separate row.
EDUC_VARS = {
    "B15003_001E": "_total25",
    "B15003_002E": "No schooling",
    "B15003_003E": "Nursery school",  "B15003_004E": "Kindergarten",
    "B15003_005E": "1st grade",       "B15003_006E": "2nd grade",
    "B15003_007E": "3rd grade",       "B15003_008E": "4th grade",
    "B15003_009E": "5th grade",       "B15003_010E": "6th grade",
    "B15003_011E": "7th grade",       "B15003_012E": "8th grade",
    "B15003_013E": "9th grade",       "B15003_014E": "10th grade",
    "B15003_015E": "11th grade",      "B15003_016E": "12th, no diploma",
    "B15003_017E": "HS diploma",      "B15003_018E": "GED",
    "B15003_019E": "Some college <1yr", "B15003_020E": "Some college 1+yr",
    "B15003_021E": "Associate's",     "B15003_022E": "Bachelor's",
    "B15003_023E": "Master's",        "B15003_024E": "Professional",
    "B15003_025E": "Doctorate",
}
EDUC_BUCKETS = {
    "Less than HS":            ["No schooling", "Nursery school", "Kindergarten",
                                "1st grade", "2nd grade", "3rd grade", "4th grade",
                                "5th grade", "6th grade", "7th grade", "8th grade",
                                "9th grade", "10th grade", "11th grade", "12th, no diploma"],
    "HS Diploma / GED":        ["HS diploma", "GED"],
    "Some College, No Degree": ["Some college <1yr", "Some college 1+yr"],
    "Associate's Degree":      ["Associate's"],
    "Bachelor's Degree":       ["Bachelor's"],
    "Grad / Professional":     ["Master's", "Professional", "Doctorate"],
}

# B03002: Hispanic Origin by Race
# _003–_009 = non-Hispanic sub-groups; _012 = Hispanic/Latino
# These seven non-Hispanic groups + Hispanic sum exactly to the total.
RACE_VARS = {
    "B03002_001E": "_total",
    "B03002_003E": "White, non-Hispanic",
    "B03002_004E": "Black / African American",
    "B03002_005E": "Am. Indian / Alaska Native",
    "B03002_006E": "Asian",
    "B03002_007E": "Native Hawaiian / Pac. Islander",
    "B03002_008E": "Some other race",
    "B03002_009E": "Two or more races",
    "B03002_012E": "Hispanic or Latino",
}

# B23025: Employment Status (population 16+)
EMP_VARS = {
    "B23025_001E": "_pop16",
    "B23025_002E": "In labor force",
    "B23025_003E": "Civilian LF",
    "B23025_004E": "Employed",
    "B23025_005E": "Unemployed",
    "B23025_007E": "Not in labor force",
}

# Income, poverty, and total population
MISC_VARS = {
    "B01001_001E": "_total_pop",
    "B19013_001E": "_median_inc",
    "B17001_001E": "_pov_denom",
    "B17001_002E": "_pov_below",
}

# B20004: Median earnings by educational attainment (civilian employed 16+)
# Note: "Some College / Associate's" is a single ACS bucket here (unlike B15003).
EARNINGS_VARS = {
    "B20004_001E": "_earn_total",
    "B20004_002E": "Less than HS",
    "B20004_003E": "HS / GED",
    "B20004_004E": "Some College / Associate's",
    "B20004_005E": "Bachelor's",
    "B20004_006E": "Graduate / Professional",
}
EDUC_EARN_LABELS = [
    "Less than HS",
    "HS / GED",
    "Some College / Associate's",
    "Bachelor's",
    "Graduate / Professional",
]

# ── WA ESD Projections ────────────────────────────────────────────────────────

ESD_PROJ_URL   = "https://esd.wa.gov/media/xlsx/3794/long-occup-proj-alt-2025xlsx"
ESD_CACHE_FILE = "esd_long_proj.xlsx"

ALL_VARS: dict[str, str] = {**AGE_M, **AGE_F, **EDUC_VARS, **RACE_VARS, **EMP_VARS, **MISC_VARS, **EARNINGS_VARS}

# ── Branding ──────────────────────────────────────────────────────────────────

NAVY = "#003366"
GOLD = "#C5A800"

CSS = """
<style>
[data-testid="stAppViewContainer"]   { background-color: #f8f9fc; }
[data-testid="stMainBlockContainer"] { padding-top: 48px !important; }
.cbc-hdr   { display:flex; align-items:center; gap:14px; padding:4px 0 6px;
              border-bottom:3px solid #C5A800; margin-bottom:12px; }
.cbc-hdr h1{ margin:0; font-size:1.35rem; color:#003366; font-weight:700; }
.cbc-hdr p { margin:0; font-size:0.78rem; color:#666; }
.kpi       { background:#fff; border:1px solid #d0d8e8; border-radius:8px;
              padding:14px 16px; text-align:center; }
.kpi-v     { font-size:1.7rem; font-weight:700; color:#003366; line-height:1.1; }
.kpi-l     { font-size:0.72rem; color:#777; text-transform:uppercase; letter-spacing:.06em; }
[data-testid="stSidebar"]                    { background-color: #003366; }
[data-testid="stSidebar"] *                  { color: #e8edf5 !important; }
[data-testid="stSidebar"] .stTextInput input { background: #1a4a7a; border-color: #4a7ab5;
                                               color: #fff !important; }
[data-testid="stSidebar"] hr                 { border-color: #1a4a7a; }
</style>
"""

# ── Census API client ─────────────────────────────────────────────────────────

@st.cache_data(ttl=86_400, show_spinner=False)
def _fetch_chunk(year: int, state: str, counties_str: str,
                 vars_str: str, api_key: str) -> list[list]:
    """Single Census API call; cached 24 h."""
    r = requests.get(
        f"{CENSUS_BASE}/{year}/acs/acs5",
        params={
            "get": f"NAME,{vars_str}",
            "for": f"county:{counties_str}",
            "in":  f"state:{state}",
            "key": api_key,
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def _to_df(raw: list[list]) -> pd.DataFrame:
    df = pd.DataFrame(raw[1:], columns=raw[0])
    for col in df.columns:
        if col not in ("NAME", "state", "county"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].where(df[col] > -1_000_000, other=float("nan"))
    return df


def load_data(selected: dict[str, dict], year: int, api_key: str) -> pd.DataFrame:
    """Fetch all ACS variables for the selected counties (multi-state, chunked)."""
    var_codes = sorted(ALL_VARS.keys())  # sorted = deterministic cache keys
    chunks = [var_codes[i:i + CHUNK_SIZE] for i in range(0, len(var_codes), CHUNK_SIZE)]

    by_state: dict[str, list[str]] = {}
    for info in selected.values():
        by_state.setdefault(info["state"], []).append(info["county"])

    frames = []
    for state, counties in by_state.items():
        county_str = ",".join(sorted(counties))
        key_cols = ["NAME", "state", "county"]
        chunk_dfs = [_to_df(_fetch_chunk(year, state, county_str, ",".join(ch), api_key))
                     for ch in chunks]
        merged = chunk_dfs[0]
        for cdf in chunk_dfs[1:]:
            new_cols = [c for c in cdf.columns if c not in merged.columns]
            merged = merged.merge(cdf[key_cols + new_cols], on=key_cols)
        frames.append(merged)

    df = pd.concat(frames, ignore_index=True)
    df["label"] = df["NAME"].str.split(",").str[0]

    primary_keys = {info["county"] + info["state"]
                    for info in selected.values() if info.get("primary")}
    df["tier"] = df.apply(
        lambda r: "Primary" if (r["county"] + r["state"]) in primary_keys else "Border",
        axis=1,
    )
    return df


# ── Derived summaries ─────────────────────────────────────────────────────────

def _sum_labels(row: pd.Series, var_map: dict[str, str], labels: list[str]) -> float:
    return sum(
        (row.get(code, 0) or 0)
        for code, lbl in var_map.items()
        if lbl in labels
    )


def age_summary(df: pd.DataFrame) -> pd.DataFrame:
    combined = {**AGE_M, **AGE_F}
    rows = []
    for _, row in df.iterrows():
        r = {"county": row["label"], "tier": row["tier"]}
        for bucket, labels in AGE_BUCKETS.items():
            r[bucket] = int(_sum_labels(row, combined, labels))
        rows.append(r)
    return pd.DataFrame(rows)


def educ_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in df.iterrows():
        total = row.get("B15003_001E", 1) or 1
        r = {"county": row["label"], "tier": row["tier"], "_total": int(total)}
        for bucket, labels in EDUC_BUCKETS.items():
            n = int(_sum_labels(row, EDUC_VARS, labels))
            r[bucket] = n
            r[f"{bucket} %"] = round(n / total * 100, 1)
        rows.append(r)
    return pd.DataFrame(rows)


def race_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in df.iterrows():
        total = row.get("B03002_001E", 1) or 1
        r = {"county": row["label"], "tier": row["tier"]}
        for code, lbl in RACE_VARS.items():
            if lbl.startswith("_"):
                continue
            v = row.get(code, 0) or 0
            r[lbl] = int(v)
            r[f"{lbl} %"] = round(v / total * 100, 1)
        rows.append(r)
    return pd.DataFrame(rows)


def earnings_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in df.iterrows():
        r = {"county": row["label"], "tier": row["tier"]}
        for code, lbl in EARNINGS_VARS.items():
            if lbl.startswith("_"):
                continue
            v = row.get(code)
            r[lbl] = int(v) if (v is not None and pd.notna(v) and v > 0) else None
        rows.append(r)
    return pd.DataFrame(rows)


@st.cache_data(ttl=86_400 * 30, show_spinner=False)
def load_esd_projections() -> pd.DataFrame:
    """Load Benton-Franklin WDA detail occupations from WA ESD long-term projections."""
    import os
    if not os.path.exists(ESD_CACHE_FILE):
        r = requests.get(ESD_PROJ_URL, timeout=60)
        r.raise_for_status()
        with open(ESD_CACHE_FILE, "wb") as f:
            f.write(r.content)

    df = pd.read_excel(ESD_CACHE_FILE, sheet_name="Benton-Franklin",
                       header=4, usecols=range(11))
    df.columns = [
        "soc", "title", "emp_2023", "emp_2028", "emp_2033",
        "growth_rate_2023_2028", "growth_rate_2028_2033",
        "openings_growth_2023_2028", "openings_growth_2028_2033",
        "total_openings_2023_2028", "total_openings_2028_2033",
    ]
    for col in ["emp_2023", "emp_2028", "total_openings_2023_2028",
                "growth_rate_2023_2028", "total_openings_2028_2033"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["soc"] = df["soc"].astype(str).str.strip()
    # Keep only detail-level occupations: 6-digit SOC not ending in '00'
    df = df[df["soc"].str.match(r"^\d{2}-\d{4}$") & ~df["soc"].str.endswith("00")]
    df["growth_pct"] = (df["growth_rate_2023_2028"] * 100).round(2)
    df["soc_major"]  = df["soc"].str[:2]
    return df.dropna(subset=["emp_2023", "total_openings_2023_2028"]).reset_index(drop=True)


def workforce_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in df.iterrows():
        pop16   = row.get("B23025_001E", 1) or 1
        clf     = row.get("B23025_003E",  1) or 1
        lf      = row.get("B23025_002E",  0) or 0
        unemp   = row.get("B23025_005E",  0) or 0
        pov_tot = row.get("B17001_001E",  1) or 1
        pov_low = row.get("B17001_002E",  0) or 0
        rows.append({
            "county":               row["label"],
            "tier":                 row["tier"],
            "Median HH Income":     int(row.get("B19013_001E", 0) or 0),
            "Labor Force Part. %":  round(lf    / pop16 * 100, 1),
            "Unemployment Rate %":  round(unemp / clf   * 100, 1) if clf else 0,
            "Poverty Rate %":       round(pov_low / pov_tot * 100, 1),
        })
    return pd.DataFrame(rows)


# ── Charts ────────────────────────────────────────────────────────────────────

_BASE = dict(plot_bgcolor="#f8f9fc", paper_bgcolor="#f8f9fc",
             font_color="#333", margin=dict(t=44, b=0, l=0, r=0))
_COLORS = px.colors.qualitative.Vivid


def fig_age(age_df: pd.DataFrame) -> go.Figure:
    buckets = [b for b in AGE_BUCKETS if b != "Under 15"]
    melted = age_df.melt(id_vars=["county", "tier"], value_vars=buckets,
                         var_name="Age Group", value_name="Population")
    return (px.bar(melted, x="Age Group", y="Population", color="county",
                   barmode="group", title="Population by Age Group",
                   color_discrete_sequence=_COLORS)
            .update_layout(**_BASE))


def fig_educ(educ_df: pd.DataFrame) -> go.Figure:
    pct_cols = [f"{b} %" for b in EDUC_BUCKETS]
    melted = educ_df.melt(id_vars=["county", "tier"], value_vars=pct_cols,
                          var_name="Attainment", value_name="Percent")
    melted["Attainment"] = melted["Attainment"].str.replace(" %", "", regex=False)
    return (px.bar(melted, x="Attainment", y="Percent", color="county",
                   barmode="group", title="Educational Attainment (pop 25+)",
                   labels={"Percent": "% of adults 25+"},
                   color_discrete_sequence=_COLORS)
            .update_layout(**_BASE, xaxis_tickangle=-20))


def fig_race(race_df: pd.DataFrame) -> go.Figure:
    groups = [lbl for lbl in RACE_VARS.values() if not lbl.startswith("_")]
    melted = race_df.melt(id_vars=["county"], value_vars=[f"{g} %" for g in groups],
                          var_name="Group", value_name="Percent")
    melted["Group"] = melted["Group"].str.replace(" %", "", regex=False)
    return (px.bar(melted, x="county", y="Percent", color="Group",
                   title="Race & Ethnicity (% of population)",
                   labels={"Percent": "%", "county": "County"})
            .update_layout(**_BASE))


def fig_econ(wf_df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    rate_cols = ["Unemployment Rate %", "Poverty Rate %"]
    melted = wf_df.melt(id_vars=["county"], value_vars=rate_cols,
                         var_name="Metric", value_name="%")
    fig_rates = (px.bar(melted, x="county", y="%", color="Metric",
                        barmode="group", title="Unemployment & Poverty Rates")
                 .update_layout(**_BASE))
    fig_inc = (px.bar(wf_df, x="county", y="Median HH Income",
                      color="tier",
                      color_discrete_map={"Primary": NAVY, "Border": "#6B9EC7"},
                      title="Median Household Income",
                      labels={"Median HH Income": "$"})
               .update_layout(**_BASE, showlegend=False))
    return fig_rates, fig_inc


@st.cache_data(ttl=86_400 * 30, show_spinner=False)
def load_bls_oes(api_key: str = "") -> pd.DataFrame:
    """Fetch median annual wages for CBC program occupations from BLS OES (KR-P MSA)."""
    def _sid(soc):
        occ = soc.replace("-", "")
        return f"OEUM{BLS_CBSA:07d}000000{occ}04"

    all_sids  = [_sid("000000")] + [_sid(soc) for soc in CBC_PROGRAMS]
    payload   = {"seriesid": all_sids}
    if api_key:
        payload["registrationkey"] = api_key

    r = requests.post(BLS_API, json=payload, timeout=30)
    r.raise_for_status()
    raw = r.json().get("Results", {}).get("series", [])

    rows = []
    soc_lookup = {"000000": ("Regional Median (All Occs)", "—", "—")}
    soc_lookup.update({s.replace("-", ""): (t, c, p) for s, (t, c, p) in CBC_PROGRAMS.items()})

    for s in raw:
        occ_code = s["seriesID"][17:23]   # OEUM(4)+area(7)+industry(6) = 17-char prefix
        data     = s.get("data", [])
        if not data:
            continue
        latest = data[0]
        if latest.get("value", "").strip() in ("", "-", "**"):
            continue
        title, cred, program = soc_lookup.get(occ_code, (occ_code, "—", "—"))
        rows.append({
            "soc":        occ_code,
            "occupation": title,
            "credential": cred,
            "program":    program,
            "wage":       int(latest["value"]),
            "year":       latest["year"],
        })

    if not rows:
        return pd.DataFrame(columns=["soc", "occupation", "credential", "program", "wage", "year"])
    return pd.DataFrame(rows).sort_values("wage", ascending=False)


def fig_oes_wages(oes_df: pd.DataFrame) -> go.Figure:
    median_row = oes_df[oes_df["soc"] == "000000"]
    regional_median = int(median_row["wage"].iloc[0]) if not median_row.empty else None

    plot_df = oes_df[oes_df["soc"] != "000000"].sort_values("wage")
    colors  = [CRED_COLORS.get(c, "#888") for c in plot_df["credential"]]

    fig = go.Figure(go.Bar(
        x=plot_df["wage"],
        y=plot_df["occupation"],
        orientation="h",
        marker_color=colors,
        text=plot_df["wage"].apply(lambda v: f"${v:,.0f}"),
        textposition="outside",
        customdata=plot_df[["credential", "program"]].values,
        hovertemplate="%{y}<br>%{x:$,.0f}/yr<br>Credential: %{customdata[0]}<br>CBC Program: %{customdata[1]}<extra></extra>",
    ))

    if regional_median:
        fig.add_vline(
            x=regional_median, line_dash="dash", line_color="#999",
            annotation_text=f"Regional median ${regional_median:,}",
            annotation_position="top right",
        )

    fig.update_layout(
        **_BASE,
        title="Annual Mean Wages — Kennewick-Richland-Pasco MSA (BLS OES 2025)",
        xaxis_title="Annual Mean Wage ($)",
        height=600,
        showlegend=False,
    )
    fig.update_layout(margin=dict(t=50, b=20, l=260, r=120))
    fig.update_xaxes(tickprefix="$", tickformat=",")
    return fig


def fig_oes_legend() -> go.Figure:
    """Small legend-only figure for credential color key."""
    fig = go.Figure()
    for cred, color in CRED_COLORS.items():
        fig.add_trace(go.Bar(x=[0], y=[cred], orientation="h",
                             marker_color=color, name=cred, showlegend=True))
    fig.update_layout(**_BASE, height=120, showlegend=True,
                      legend=dict(orientation="h", x=0, y=1),
                      xaxis_visible=False, yaxis_visible=False,
                      margin=dict(t=10, b=10, l=10, r=10))
    return fig


def fig_esd_openings(esd_df: pd.DataFrame, n: int = 25) -> go.Figure:
    top = (esd_df[esd_df["emp_2023"] >= 50]
           .nlargest(n, "total_openings_2023_2028")
           .sort_values("total_openings_2023_2028"))
    fig = go.Figure(go.Bar(
        x=top["total_openings_2023_2028"],
        y=top["title"],
        orientation="h",
        marker_color=NAVY,
        text=top["total_openings_2023_2028"].apply(lambda v: f"{int(v):,}"),
        textposition="outside",
    ))
    fig.update_layout(
        **_BASE,
        title=f"Top {n} Occupations by Annual Openings — Benton-Franklin (2023–2028)",
        xaxis_title="Avg. Annual Total Openings",
        height=700,
    )
    fig.update_layout(margin=dict(t=44, b=20, l=320, r=100))
    return fig


def fig_esd_growth(esd_df: pd.DataFrame, n: int = 20, min_emp: int = 100) -> go.Figure:
    top = (esd_df[esd_df["emp_2023"] >= min_emp]
           .nlargest(n, "growth_pct")
           .sort_values("growth_pct"))
    avg_growth = esd_df[esd_df["emp_2023"] >= min_emp]["growth_pct"].median()
    colors = [GOLD if g >= avg_growth else NAVY for g in top["growth_pct"]]
    fig = go.Figure(go.Bar(
        x=top["growth_pct"],
        y=top["title"],
        orientation="h",
        marker_color=colors,
        text=top["growth_pct"].apply(lambda v: f"{v:.1f}%"),
        textposition="outside",
    ))
    fig.update_layout(
        **_BASE,
        title=f"Fastest-Growing Occupations — Benton-Franklin (min {min_emp:,} employed)",
        xaxis_title="Avg. Annual Growth Rate (%)",
        height=600,
    )
    fig.update_layout(margin=dict(t=44, b=20, l=320, r=80))
    return fig


def fig_earnings_ladder(earn_df: pd.DataFrame) -> go.Figure:
    melted = earn_df.melt(
        id_vars=["county", "tier"],
        value_vars=EDUC_EARN_LABELS,
        var_name="Education",
        value_name="Median Annual Earnings",
    )
    melted["Education"] = pd.Categorical(
        melted["Education"], categories=EDUC_EARN_LABELS, ordered=True
    )
    melted = melted.sort_values("Education").dropna(subset=["Median Annual Earnings"])
    return (
        px.bar(
            melted,
            x="Education",
            y="Median Annual Earnings",
            color="county",
            barmode="group",
            title="Median Annual Earnings by Education Level (ACS B20004)",
            color_discrete_sequence=_COLORS,
        )
        .update_layout(**_BASE, xaxis_tickangle=-15)
        .update_yaxes(tickprefix="$", tickformat=",")
    )


def fig_earnings_premium(earn_df: pd.DataFrame) -> go.Figure:
    primary = earn_df[earn_df["tier"] == "Primary"]
    avg = {lbl: primary[lbl].mean() for lbl in EDUC_EARN_LABELS if lbl in primary.columns}
    hs_base = avg.get("HS / GED") or 0
    levels   = [l for l in EDUC_EARN_LABELS if l != "HS / GED"]
    premiums = [((avg.get(l) or 0) - hs_base) for l in levels]

    fig = go.Figure(go.Bar(
        x=levels,
        y=premiums,
        marker_color=[NAVY if p >= 0 else "#cc3333" for p in premiums],
        text=[f"+${p:,.0f}" if p >= 0 else f"${p:,.0f}" for p in premiums],
        textposition="outside",
    ))
    fig.update_layout(
        **_BASE,
        title="Earnings Premium vs. HS Diploma — Primary Market Avg.",
        yaxis_title="Additional $ per year",
        xaxis_tickangle=-15,
    )
    fig.update_yaxes(tickprefix="$", tickformat=",")
    return fig


# ── KPI card ──────────────────────────────────────────────────────────────────

def kpi(col, label: str, value: str):
    col.markdown(
        f'<div class="kpi"><div class="kpi-v">{value}</div>'
        f'<div class="kpi-l">{label}</div></div>',
        unsafe_allow_html=True,
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    _env_key = os.getenv("CENSUS_API_KEY", "")
    st.set_page_config(
        page_title="CBC Market Area Data Aggregation",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="collapsed" if _env_key else "expanded",
    )
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        '<div class="cbc-hdr"><div>'
        '<h1>CBC Market Area Data Aggregation</h1>'
        '<p>ACS 5-Year Estimates &nbsp;&middot;&nbsp; Benton &amp; Franklin Counties + Border Area'
        '&nbsp;&middot;&nbsp; U.S. Census Bureau</p>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    api_key = _env_key

    # ── Sidebar
    with st.sidebar:
        st.markdown("### Settings")
        year = st.selectbox("ACS Year", ACS_YEARS, index=0)
        st.markdown("---")
        st.markdown("**Counties**")
        st.caption("Primary market always included.")
        selected: dict[str, dict] = {}
        for name, info in COUNTIES.items():
            if info["primary"]:
                st.checkbox(name, value=True, disabled=True)
                selected[name] = info
            else:
                if st.checkbox(name, value=True, key=f"cb_{name}"):
                    selected[name] = info
        st.markdown("---")
        st.caption("Source: U.S. Census Bureau ACS 5-Year Estimates")

    if not api_key:
        st.error("CENSUS_API_KEY environment variable not set.")
        st.stop()

    # ── Fetch
    with st.spinner(f"Loading {year} ACS data from Census Bureau…"):
        try:
            df = load_data(selected, year, api_key)
        except requests.exceptions.HTTPError as e:
            st.error(f"Census API error: {e}. Double-check your API key.")
            st.stop()
        except Exception as e:
            st.error(f"Unexpected error: {e}")
            st.stop()

    age_df   = age_summary(df)
    educ_df  = educ_summary(df)
    race_df  = race_summary(df)
    wf_df    = workforce_summary(df)
    earn_df  = earnings_summary(df)

    primary_df   = df[df["tier"] == "Primary"]
    primary_age  = age_df[age_df["tier"] == "Primary"]
    primary_educ = educ_df[educ_df["tier"] == "Primary"]
    primary_wf   = wf_df[wf_df["tier"] == "Primary"]

    # ── KPI row (primary market combined)
    total_pop  = int(primary_df["B01001_001E"].sum())
    pop_1824   = int(primary_age["18–24"].sum())
    pop_hs15   = int(primary_age["15–17 (HS)"].sum())
    inc_vals   = primary_wf["Median HH Income"]
    inc_str    = (f"${inc_vals.iloc[0]:,}" if len(inc_vals) == 1
                  else f"${int(inc_vals.min()):,} – ${int(inc_vals.max()):,}")
    no_bach_n  = primary_educ[
        ["Less than HS", "HS Diploma / GED", "Some College, No Degree", "Associate's Degree"]
    ].sum().sum()
    no_bach_pct = round(no_bach_n / primary_educ["_total"].sum() * 100, 1)

    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, f"Primary Market Population ({year} ACS)", f"{total_pop:,}")
    kpi(c2, "Age 18–24, Primary Market",               f"{pop_1824:,}")
    kpi(c3, "Median HH Income (Primary)",               inc_str)
    kpi(c4, "Without Bachelor's Degree (25+)",          f"{no_bach_pct}%")

    st.markdown("---")

    # ── Tabs
    tab_age, tab_educ, tab_race, tab_work, tab_labor, tab_oes, tab_raw = st.tabs([
        "📊 Age Pipeline",
        "🎓 Education Attainment",
        "👥 Race & Ethnicity",
        "💼 Workforce & Economics",
        "📈 Labor Market Value",
        "💰 Occupation Wages",
        "🗃 Raw Data",
    ])

    with tab_age:
        st.markdown(
            f"The **15–17 cohort** (current high schoolers) in Benton + Franklin: "
            f"**{pop_hs15:,}** — CBC's near-term traditional enrollment pipeline."
        )
        col1, col2 = st.columns([2.2, 1])
        with col1:
            st.plotly_chart(fig_age(age_df), use_container_width=True)
        with col2:
            show_buckets = [b for b in AGE_BUCKETS if b != "Under 15"]
            st.dataframe(age_df.set_index("county")[show_buckets], use_container_width=True)

    with tab_educ:
        st.markdown(
            f"**{no_bach_pct}%** of primary-market adults (25+) hold less than a bachelor's degree — "
            f"the core addressable market for CBC credentials and transfer pathways."
        )
        st.plotly_chart(fig_educ(educ_df), use_container_width=True)
        pct_cols = [f"{b} %" for b in EDUC_BUCKETS]
        st.dataframe(
            educ_df[["county", "tier"] + pct_cols].set_index("county"),
            use_container_width=True,
        )

    with tab_race:
        groups   = [lbl for lbl in RACE_VARS.values() if not lbl.startswith("_")]
        pct_cols = [f"{g} %" for g in groups]
        st.plotly_chart(fig_race(race_df), use_container_width=True)
        st.dataframe(
            race_df[["county", "tier"] + pct_cols].set_index("county"),
            use_container_width=True,
        )

    with tab_work:
        fig_rates, fig_inc = fig_econ(wf_df)
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(fig_rates, use_container_width=True)
        with col2:
            st.plotly_chart(fig_inc, use_container_width=True)
        st.dataframe(wf_df.set_index("county"), use_container_width=True)

    with tab_labor:
        primary_earn = earn_df[earn_df["tier"] == "Primary"]
        hs_avg   = primary_earn["HS / GED"].mean()
        assoc_avg = primary_earn["Some College / Associate's"].mean()
        bach_avg = primary_earn["Bachelor's"].mean()

        assoc_premium = int(assoc_avg - hs_avg) if (assoc_avg and hs_avg) else None
        bach_premium  = int(bach_avg  - hs_avg) if (bach_avg  and hs_avg) else None

        assoc_str = f"Associate's adds **+${assoc_premium:,}/yr** over HS; " if assoc_premium else ""
        bach_str  = f"Bachelor's adds **+${bach_premium:,}/yr**" if bach_premium else ""
        st.markdown(
            f"Median annual earnings for **full-time civilian workers** in the primary market "
            f"({assoc_str}{bach_str}). "
            f"Source: ACS {year} B20004. *'Some College / Associate\\'s' is a single ACS bucket.*"
        )

        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(fig_earnings_ladder(earn_df), use_container_width=True)
        with col2:
            st.plotly_chart(fig_earnings_premium(earn_df), use_container_width=True)

        disp = earn_df[["county", "tier"] + EDUC_EARN_LABELS].copy()
        for lbl in EDUC_EARN_LABELS:
            disp[lbl] = disp[lbl].apply(
                lambda v: f"${v:,}" if pd.notna(v) and v else "N/A"
            )
        st.dataframe(disp.set_index("county"), use_container_width=True)

        st.markdown("---")
        st.subheader("Local Job Demand — Benton-Franklin WDA")
        st.caption(
            "Source: WA Employment Security Department · "
            "2023–2033 Long-Term Occupational Projections (July 2025) · "
            "Detail-level occupations only (6-digit SOC)"
        )

        with st.spinner("Loading WA ESD projections…"):
            try:
                esd_df = load_esd_projections()
                total_openings_yr = int(esd_df["total_openings_2023_2028"].sum())
                top_occ = esd_df.nlargest(1, "total_openings_2023_2028").iloc[0]
                st.markdown(
                    f"**{len(esd_df):,}** detail occupations tracked in Benton-Franklin, "
                    f"totaling **{total_openings_yr:,}** projected annual job openings (2023–2028). "
                    f"Largest single demand: **{top_occ['title']}** "
                    f"({int(top_occ['total_openings_2023_2028']):,} openings/yr)."
                )
                col1, col2 = st.columns(2)
                with col1:
                    st.plotly_chart(fig_esd_openings(esd_df), use_container_width=True)
                with col2:
                    st.plotly_chart(fig_esd_growth(esd_df), use_container_width=True)

                show = esd_df[["soc", "title", "emp_2023",
                               "total_openings_2023_2028", "growth_pct"]].copy()
                show.columns = ["SOC", "Occupation", "Employed 2023",
                                 "Annual Openings (avg)", "Growth % /yr"]
                show["Employed 2023"] = show["Employed 2023"].apply(lambda v: f"{int(v):,}")
                show["Annual Openings (avg)"] = show["Annual Openings (avg)"].apply(
                    lambda v: f"{int(v):,}"
                )
                show = show.sort_values("Annual Openings (avg)", ascending=False)
                st.dataframe(show.set_index("SOC"), use_container_width=True)

            except Exception as e:
                st.error(f"Could not load WA ESD projections: {e}")

    with tab_oes:
        bls_key = os.getenv("BLS_API_KEY", "")
        st.caption(
            "Source: BLS Occupational Employment and Wage Statistics (OES), "
            "Kennewick-Richland-Pasco MSA · Annual mean wages · Latest release (2025). "
            "Colors indicate typical entry-level credential."
        )

        with st.spinner("Loading BLS OES wage data…"):
            try:
                oes_df = load_bls_oes(bls_key)

                if oes_df.empty:
                    st.warning(
                        "No BLS OES data returned. The API may be rate-limited "
                        "(25 requests/day without a key). Register for a free BLS API key at "
                        "https://data.bls.gov/registrationEngine/registerNow.do and set "
                        "BLS_API_KEY in your environment to increase the limit."
                    )
                    st.stop()

                year      = oes_df["year"].iloc[0]
                med_row   = oes_df[oes_df["soc"] == "000000"]
                prog_df   = oes_df[oes_df["soc"] != "000000"]
                reg_med   = int(med_row["wage"].iloc[0]) if not med_row.empty else None
                top_row   = prog_df.iloc[0] if not prog_df.empty else None

                c1, c2, c3 = st.columns(3)
                kpi(c1, f"Regional Median Wage ({year} OES)", f"${reg_med:,}" if reg_med else "N/A")
                kpi(c2, "Highest-Paid CBC Program Occ.",      f"${top_row['wage']:,}" if top_row is not None else "N/A")
                kpi(c3, "Occupation",                          top_row["occupation"] if top_row is not None else "—")

                st.markdown("---")

                col1, col2 = st.columns([3, 1])
                with col1:
                    st.plotly_chart(fig_oes_wages(oes_df), use_container_width=True)
                with col2:
                    st.markdown("**Credential key**")
                    for cred, color in CRED_COLORS.items():
                        st.markdown(
                            f'<span style="display:inline-block;width:14px;height:14px;'
                            f'background:{color};border-radius:2px;margin-right:6px;'
                            f'vertical-align:middle;"></span>{cred}',
                            unsafe_allow_html=True,
                        )
                    st.markdown("---")
                    st.markdown(
                        "Bars to the **right of the dashed line** earn above the "
                        "regional median for all workers."
                    )

                st.markdown("---")
                disp = oes_df[oes_df["soc"] != "000000"][
                    ["occupation", "credential", "program", "wage", "year"]
                ].copy()
                disp["wage"] = disp["wage"].apply(lambda v: f"${v:,}")
                disp.columns = ["Occupation", "Typical Credential", "CBC Program", "Mean Annual Wage", "Year"]
                st.dataframe(disp.set_index("Occupation"), use_container_width=True)

            except Exception as e:
                st.error(f"Could not load BLS OES data: {e}")

    with tab_raw:
        st.caption(
            f"ACS 5-Year Estimates, {year}. One row per county; "
            "Census variable codes preserved for cross-referencing."
        )
        st.dataframe(df, use_container_width=True)


if __name__ == "__main__":
    main()
