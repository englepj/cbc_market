"""
Pull all detail-level occupations with BLS OES wage data for KR-P MSA (CBSA 28420).
BLS API allows 50 series per request; we page through SOC codes in batches.
"""
import requests, time, json

BLS_API  = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
BLS_KEY  = "85f21a12de7341959a1f7ffb2db78d20"
BLS_CBSA = 28420

def sid(soc_digits):
    return f"OEUM{BLS_CBSA:07d}000000{soc_digits}04"

# Load all detail SOC codes from WA ESD file (already downloaded)
import pandas as pd
esd = pd.read_excel("esd_long_proj.xlsx", sheet_name="Washington State", header=4, usecols=range(2))
esd.columns = ["soc", "title"]
esd["soc"] = esd["soc"].astype(str).str.strip()
# detail occupations only
detail = esd[esd["soc"].str.match(r"^\d{2}-\d{4}$") & ~esd["soc"].str.endswith("00")].copy()
detail["soc6"] = detail["soc"].str.replace("-", "")
print(f"Total detail SOC codes to test: {len(detail)}")

# Batch into groups of 50 and query BLS
results = []
batch_size = 50
soc_list = detail[["soc", "soc6", "title"]].values.tolist()

for i in range(0, len(soc_list), batch_size):
    batch = soc_list[i:i+batch_size]
    series_ids = [sid(row[1]) for row in batch]
    payload = {"seriesid": series_ids, "registrationkey": BLS_KEY}
    r = requests.post(BLS_API, json=payload, timeout=30)
    data = r.json().get("Results", {}).get("series", [])
    for s in data:
        rows = s.get("data", [])
        if rows and rows[0].get("value", "").strip() not in ("", "-", "**"):
            occ_digits = s["seriesID"][17:23]
            match = next((row for row in batch if row[1] == occ_digits), None)
            if match:
                results.append({
                    "soc":   match[0],
                    "title": match[2],
                    "wage":  int(rows[0]["value"]),
                    "year":  rows[0]["year"],
                })
    print(f"  batch {i//batch_size + 1}: {len([s for s in data if s.get('data')])} with data")
    time.sleep(0.3)

df = pd.DataFrame(results).sort_values("wage", ascending=False)
print(f"\nOccupations with BLS OES data in KR-P MSA: {len(df)}")
print(df.to_string(index=False))
df.to_csv("bls_krp_all_occs.csv", index=False)
print("\nSaved to bls_krp_all_occs.csv")
