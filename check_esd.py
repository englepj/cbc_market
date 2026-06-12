import pandas as pd

df = pd.read_excel("esd_long_proj.xlsx", sheet_name="Benton-Franklin", header=4, usecols=range(11))
df.columns = ["soc","title","emp_2023","emp_2028","emp_2033",
              "growth_rate_2023_2028","growth_rate_2028_2033",
              "openings_growth_2023_2028","openings_growth_2028_2033",
              "total_openings_2023_2028","total_openings_2028_2033"]
for col in ["emp_2023","total_openings_2023_2028","growth_rate_2023_2028"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df["soc"] = df["soc"].astype(str).str.strip()
df = df[df["soc"].str.match(r"^\d{2}-\d{4}$") & ~df["soc"].str.endswith("00")]
df["growth_pct"] = (df["growth_rate_2023_2028"] * 100).round(2)
df = df.dropna(subset=["emp_2023","total_openings_2023_2028"])

print(f"Detail occupations: {len(df)}")
print(f"Total annual openings: {int(df['total_openings_2023_2028'].sum()):,}")
print()
top = df.nlargest(10, "total_openings_2023_2028")[["soc","title","emp_2023","total_openings_2023_2028","growth_pct"]]
for _, r in top.iterrows():
    print(f"  {r['soc']}  {r['title'][:42]:42}  openings={int(r['total_openings_2023_2028']):5,}  growth={r['growth_pct']:.1f}%")

print()
print("Top 10 fastest-growing (min 100 employed):")
fast = df[df["emp_2023"] >= 100].nlargest(10, "growth_pct")[["soc","title","emp_2023","total_openings_2023_2028","growth_pct"]]
for _, r in fast.iterrows():
    print(f"  {r['soc']}  {r['title'][:42]:42}  emp={int(r['emp_2023']):5,}  growth={r['growth_pct']:.1f}%")
