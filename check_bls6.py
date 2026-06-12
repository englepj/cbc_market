import requests

api = 'https://api.bls.gov/publicAPI/v2/timeseries/data/'

def make_oes(cbsa, soc='000000', datatype='04'):
    area = str(cbsa).zfill(7)
    occ  = soc.replace('-', '')
    return f'OEUM{area}000000{occ}{datatype}'

# CBC-relevant occupations (SOC code, label)
OCCS = {
    'All Occupations':         '000000',
    'Registered Nurses':       '29-1141',
    'Software Developers':     '15-1252',
    'Welders':                 '51-4121',
    'Truck Drivers':           '53-3032',
    'Accountants':             '13-2011',
    'Medical Assistants':      '31-9092',
    'Construction Laborers':   '47-2061',
    'Electricians':            '47-2111',
    'HVAC Technicians':        '49-9021',
    'LPN/LVN':                 '29-2061',
    'Business Managers':       '11-1021',
    'IT Support Specialists':  '15-1232',
    'Dental Assistants':       '31-9091',
    'Criminal Justice (PO)':   '33-3051',
}

sids  = {name: make_oes(28420, soc) for name, soc in OCCS.items()}
# No year filter — gets the latest (2025 label = 2024 survey data)
r = requests.post(api, json={'seriesid': list(sids.values())}, timeout=20)
d = r.json()

print(f"{'Occupation':<30} {'SOC':<10} {'Annual Mean Wage':>18}  {'Year'}")
print('-' * 70)
for s in d['Results']['series']:
    sid   = s['seriesID']
    name  = next((n for n, v in sids.items() if v == sid), sid)
    rows  = s.get('data', [])
    if rows:
        row = rows[0]
        print(f"{name:<30} {sid[18:24]:<10} ${int(row['value']):>16,}  {row['year']}")
    else:
        msgs = [m for m in d.get('message', []) if sid in m]
        print(f"{name:<30} {sid[18:24]:<10} {'N/A ('+msgs[0][:30]+')' if msgs else 'no data':>18}")
