import requests, json

api = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'

# Get the national series WITHOUT year restriction to see what's actually in it
r = requests.post(api, json={'seriesid': ['OEUN000000000000000000004']}, timeout=15)
d = r.json()
s = d['Results']['series'][0]
print("National all-occs, no year filter:")
print("  rows:", len(s.get('data', [])))
print("  data:", s.get('data', []))
print("  messages:", d.get('message', []))
print()

# Also try the OE survey catalog to see if there's a way to list series
r2 = requests.get('https://api.bls.gov/publicAPI/v2/surveys/OE', timeout=10)
print("OE survey info:")
print(json.dumps(r2.json(), indent=2)[:800])
