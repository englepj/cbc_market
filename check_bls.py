import requests

api = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'

def make_oes(cbsa, soc='000000', datatype='04'):
    area = str(cbsa).zfill(7)
    occ  = soc.replace('-', '').replace(' ', '')
    return f'OEUM{area}000000{occ}{datatype}'

# All occupations - find available years
sid_all = make_oes(28420)
r = requests.post(api, json={'seriesid': [sid_all], 'startyear': '2018', 'endyear': '2024'}, timeout=15)
d = r.json()
series = d['Results']['series'][0]
print('All-occs series:', sid_all)
print('Years with data:', [row['year'] for row in series.get('data', [])])

# Test key CBC-related occupations (annual mean wage, datatype 04)
occ_tests = {
    'RN':             '29-1141',
    'Software Dev':   '15-1252',
    'Welder':         '51-4121',
    'Truck Driver':   '53-3032',
    'Accountant':     '13-2011',
    'Teacher (elem)': '25-2021',
    'Med Assistant':  '31-9092',
    'Const. Laborer': '47-2061',
}
test_sids = {name: make_oes(28420, soc) for name, soc in occ_tests.items()}
r2 = requests.post(api, json={'seriesid': list(test_sids.values()), 'startyear': '2021', 'endyear': '2024'}, timeout=15)
d2 = r2.json()
print()
print('Occupation wage results (mean annual, KR-P MSA):')
for s in d2['Results']['series']:
    sid  = s['seriesID']
    name = next((n for n, v in test_sids.items() if v == sid), sid)
    rows = s.get('data', [])
    latest = rows[0] if rows else None
    val = latest['value'] if latest else 'N/A'
    yr  = latest['year']  if latest else '?'
    print(f'  {name:18}  {sid}  {yr}: ${val}')
