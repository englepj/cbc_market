import requests

api = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'

# Try large known metros (CBSA codes I'm confident about) with different paddings
# and earlier years to find what actually works
candidates = {
    # Seattle CBSA 42660 - right-pad to 7: 4266000
    'Seattle right-pad':     'OEUM426600000000000000004',
    # Seattle left-pad to 7: 0042660
    'Seattle left-pad':      'OEUM004266000000000000004',
    # NYC CBSA 35620 - right-pad
    'NYC right-pad':         'OEUM356200000000000000004',
    # NYC left-pad
    'NYC left-pad':          'OEUM003562000000000000004',
    # Try without data type padding - maybe datatype is just 1 digit
    'Seattle 1-digit dtype': 'OEUM426600000000000000040',
    # National RN with earlier years
    'National RN 2019':      'OEUN000000000000029114104',
}

# First check 2015-2022 on national to find available years
r0 = requests.post(api, json={
    'seriesid': ['OEUN000000000000000000004'],
    'startyear': '2015', 'endyear': '2022'
}, timeout=15)
nat = r0.json()['Results']['series'][0]
print("National all-occs available years:", [x['year'] for x in nat.get('data', [])])
print()

# Test metro formats with wide year range
r = requests.post(api, json={
    'seriesid': list(candidates.values()),
    'startyear': '2015', 'endyear': '2023'
}, timeout=20)
d = r.json()
for s in d['Results']['series']:
    sid  = s['seriesID']
    name = next((n for n, v in candidates.items() if v == sid), sid)
    rows = s.get('data', [])
    msgs = [m for m in d.get('message', []) if sid in m]
    if rows:
        print(f"  {name:28}  DATA: {rows[0]['value']} ({rows[0]['year']}), {len(rows)} rows")
    else:
        verdict = "DOES NOT EXIST" if any("does not exist" in m.lower() for m in msgs) else "exists, no data"
        print(f"  {name:28}  {verdict}")
