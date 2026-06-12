import pandas as pd

df = pd.read_csv("bls_krp_all_occs.csv")
df["major"] = df["soc"].str[:2]

# SOC major groups typically accessible with AA/certificate
cc_majors = ["11","13","15","21","25","29","31","33","35","37","39","41","43","47","49","51","53"]
cc = df[df["major"].isin(cc_majors) & (df["wage"] <= 160000)].sort_values("wage", ascending=False)

print(f"CC-accessible occupations with local BLS data: {len(cc)}\n")
print(f"{'SOC':<10} {'Occupation':<56} {'Wage':>10}")
print("-" * 78)
for _, r in cc.iterrows():
    print(f"{r['soc']:<10} {r['title'][:56]:<56} ${r['wage']:>9,}")
