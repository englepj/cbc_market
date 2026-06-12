# CBC Market Area Census Dashboard

Streamlit app that pulls ACS 5-Year Estimates from the U.S. Census Bureau and visualizes demographic data for Columbia Basin College's primary market (Benton + Franklin Counties, WA) and surrounding border counties.

## Running the app

```
streamlit run app.py --server.port 8502
```

Requires `CENSUS_API_KEY` environment variable (already set in this environment). Without it the app shows an error and stops.

Dependencies: `pip install -r requirements.txt` (streamlit, pandas, plotly, requests).

## What it shows

- **Age Pipeline** — population by age bucket, highlighting the 15–17 high school cohort as CBC's near-term enrollment pipeline
- **Education Attainment** — % of adults 25+ by credential level (Less than HS → Grad/Professional)
- **Race & Ethnicity** — B03002 breakdown
- **Workforce & Economics** — unemployment rate, poverty rate, median household income
- **Raw Data** — full Census variable table

KPI cards at the top summarize the primary market (Benton + Franklin combined).

## Counties

| County | State | Role |
|---|---|---|
| Benton | WA | Primary (always shown) |
| Franklin | WA | Primary (always shown) |
| Adams, Grant, Klickitat, Walla Walla, Yakima | WA | Border (toggleable) |
| Umatilla | OR | Border (toggleable) |

Note: Yakima County (~260k population) is larger than either primary-market county — that is correct data, not an error.

## Known bugs fixed (2026-05-27)

### B15003 Educational Attainment variable codes were wrong

The Census Bureau's B15003 table has **25 variables** (`_001`–`_025`) because grades 1–8 are each a separate row. The original code assumed 20 variables, putting every post-secondary code 5 slots too early. This caused Grad/Professional to be drawn from "Some college" rows and appear higher than Bachelor's — which is impossible.

**Correct codes (all years 2019–2023):**

| Code | Label |
|---|---|
| B15003_017E | HS diploma |
| B15003_018E | GED |
| B15003_019E | Some college <1yr |
| B15003_020E | Some college 1+yr |
| B15003_021E | Associate's |
| B15003_022E | Bachelor's |
| B15003_023E | Master's |
| B15003_024E | Professional school degree |
| B15003_025E | Doctorate |

The old code comment claiming a "2020+ layout shift" was incorrect — the table structure is identical across all five ACS years the app supports.

## Debug scripts (safe to delete)

- `check_educ.py` — quick sanity-check against Census API for B15003 Benton/Franklin
- `check_vars.py` — lists all B15003 variable labels from the Census API metadata endpoint

## Next steps (meeting with Stephanie, ~June 2026)

No specific items captured yet — app is stable and data is now correct.
