import requests, os

key = os.environ['CENSUS_API_KEY']
vars = 'B15003_001E,B15003_022E,B15003_023E,B15003_024E,B15003_025E'
r = requests.get('https://api.census.gov/data/2023/acs/acs5',
    params={'get': f'NAME,{vars}', 'for': 'county:005,021', 'in': 'state:53', 'key': key})
rows = r.json()
headers = rows[0]
for row in rows[1:]:
    d = dict(zip(headers, row))
    total = int(d['B15003_001E'])
    bach  = int(d['B15003_022E'])
    mast  = int(d['B15003_023E'])
    prof  = int(d['B15003_024E'])
    doct  = int(d['B15003_025E'])
    grad  = mast + prof + doct
    print(d['NAME'])
    print(f"  Total 25+:  {total:,}")
    print(f"  Bachelor's: {bach:,}  = {bach/total*100:.1f}%")
    print(f"  Grad/Prof:  {grad:,}  = {grad/total*100:.1f}%  (M:{mast:,} P:{prof:,} D:{doct:,})")
    print()
