import requests

api = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'

# Test national-level with specific occupations (to confirm occ code format works)
# Then try WA state, then different metro area code formats
candidates = {
    'National all-occs':     'OEUN000000000000000000004',
    'National RN':           'OEUN000000000000029114104',
    'WA state all-occs A':   'OEUS530000000000000000004',
    'WA state all-occs B':   'OEUS530000000000000000001',  # employment
    'WA state all-occs C':   'OEUS000053000000000000004',  # area embedded differently
    # Try KR-P with bare CBSA (no leading zeros)
    'KR-P bare CBSA all':    'OEUM284200000000000000004',
    # Try 6-digit area code
    'KR-P 6-digit area':     'OEUM028420000000000000004',
    # Try with M = state code 53, county-style
    'KR-P alt format 1':     'OEUM000000284200000000004',
}

r = requests.post(api, json={'seriesid': list(candidates.values()), 'startyear': '2020', 'endyear': '2023'}, timeout=20)
d = r.json()

for s in d['Results']['series']:
    sid   = s['seriesID']
    name  = next((n for n, v in candidates.items() if v == sid), sid)
    rows  = s.get('data', [])
    msg   = [m for m in d.get('message', []) if sid in m]
    status = f"data={rows[0]['value']} ({rows[0]['year']})" if rows else f"no data | {msg[0][:60] if msg else ''}"
    print(f"  {name:30}  {status}")
