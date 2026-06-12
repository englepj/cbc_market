import requests

api = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'

# Seattle left-pad format confirmed to exist. Try every data type (01-15) to find one with data.
# Also try without year range (returns latest available).
seattle_base = 'OEUM004266000000000000'

# Try all data type codes 01-15
type_tests = {f'dtype_{t:02d}': f'{seattle_base}{t:02d}' for t in range(1, 16)}

r = requests.post(api, json={'seriesid': list(type_tests.values())}, timeout=20)
d = r.json()
print("Seattle - testing all data types (no year filter):")
for s in d['Results']['series']:
    sid   = s['seriesID']
    dtype = sid[-2:]
    rows  = s.get('data', [])
    msgs  = [m for m in d.get('message', []) if sid in m]
    if rows:
        print(f"  datatype={dtype}  DATA: {rows[0]['value']} ({rows[0]['year']}), {len(rows)} rows total")
    else:
        exists = not any("does not exist" in m.lower() for m in msgs)
        print(f"  datatype={dtype}  {'exists-no-data' if exists else 'DNE'}")

# Also try: maybe we need an API key or the API just doesn't serve OES metro data
print()
print("Checking if API key makes a difference for national series:")
r2 = requests.post(api, json={'seriesid': ['OEUN000000000000000000004']}, timeout=15)
d2 = r2.json()
s2 = d2['Results']['series'][0]
print(f"  National all-occs (no key): {len(s2.get('data',[]))} rows, msgs: {d2.get('message', [])[:2]}")
