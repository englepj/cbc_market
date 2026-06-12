import requests

# Check B15003 structure across years to find when the table changed
for year in [2019, 2020, 2021, 2022, 2023]:
    r = requests.get(f'https://api.census.gov/data/{year}/acs/acs5/variables.json')
    vars_meta = r.json()['variables']
    b15003 = [k for k in vars_meta if k.startswith('B15003_') and k.endswith('E')]
    max_var = max(int(k.split('_')[1].rstrip('E')) for k in b15003)
    # Show a few key labels
    bach = vars_meta.get('B15003_022E', {}).get('label', 'n/a')
    print(f"{year}: max var = _0{max_var:02d}E  |  _022E = {bach}")
