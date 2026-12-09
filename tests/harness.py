"""Mocked end-to-end runs of monitor.py: fake courts API, fake beat-companies
fetch, fake watchlist export endpoint, captured (not sent) emails. Nothing
touches the network or the real cache.

Loaded by the scenario scripts with exec(). By default they test the repo this
tests/ folder sits in; pass another repo path as argv[1] to test that instead.
Each scenario works on a throwaway copy of the repo in a temp directory.
"""
import json, os, re, shutil, sys, tempfile, importlib.util, types

_DEFAULT_REPO = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0])))
REPO = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else _DEFAULT_REPO)
if not os.path.exists(os.path.join(REPO, 'monitor.py')):
    sys.exit(f'Usage: python3 tests/<scenario>.py [/path/to/Court-checker]  (no monitor.py in {REPO})')
WORK = os.path.join(tempfile.mkdtemp(prefix='courts-test-'), 'repo')
shutil.copytree(REPO, WORK, ignore=shutil.ignore_patterns('.git', '__pycache__', 'tests'))

# Claire's old file-era watchlist. The real file was retired once she moved to
# the watchlist page, but the scenarios still exercise the file-to-page
# handover and the export-down fallback, so the copy gets a fixture.
CLAIRE_FILE = os.path.join(WORK, 'clairebrownellcompanies.toml')
if not os.path.exists(CLAIRE_FILE):
    with open(CLAIRE_FILE, 'w') as f:
        f.write('[reporter]\nname = "Claire Brownell"\nemail = "claire.brownell@thelogic.co"\n\n'
                '[[companies]]\nname = "Neo Financial"\nsearches = [{ term = "Neo Financial", type = "contains" }]\n\n'
                '[[companies]]\nname = "Wealthsimple"\nsearches = [{ term = "Wealthsimple", type = "contains" }]\n\n'
                '[[companies]]\nname = "Koho"\nsearches = [{ term = "Koho", type = "contains" }]\n')

TOKEN = 'SECRETTOKEN1234567890abcdef'
EXPORT_URL = 'https://script.google.com/macros/s/EXPORT/exec'

# ---- mock courts data: (uuid, party displayName) --------------------------------
CASES = []
def add_case(uuid, *parties):
    for p in parties: CASES.append((uuid, p))
for i in range(30):  add_case(f'claire-neo-{i}', 'NEO FINANCIAL TECHNOLOGIES INC.')
for i in range(5):   add_case(f'koho-{i}', 'KOHO FINANCIAL INC.')
for i in range(3):   add_case(f'shop-{i}', 'SHOPIFY INC.')
add_case('shop-both', 'SHOPIFY INC.', 'SHOPIFY COMMERCE SINGAPORE PTE. LTD.')
for i in range(2):   add_case(f'shopsg-{i}', 'SHOPIFY COMMERCE SINGAPORE PTE. LTD.')
for i in range(4):   add_case(f'tele-{i}', 'TELESAT CANADA')
for i in range(40):  add_case(f'noise-{i}', 'NEO GLOBAL INC.')      # OR-match bycatch for "Neo Financial"

def search(term, code, page, size):
    t = term.upper()
    if code == '300012':
        rows = [c for c in CASES if c[1].upper() == t]
    else:
        words = [w for w in re.split(r'[^A-Z0-9]+', t) if w]
        rows = [c for c in CASES if any(w in c[1].upper() for w in words)]   # API ORs words
    total = len(rows)
    chunk = rows[page*size:(page+1)*size]
    return {'_embedded': {'results': [{
        'partyHeader': {'partySubType': 'Defendant', 'partyActorInstance': {'displayName': p}},
        'caseHeader': {'caseInstanceUUID': u, 'caseNumber': 'CV-'+u, 'caseTitle': f'X v. {p}',
                       'filedDate': '2026-11-01T00:00:00.000+00:00', 'courtAbbreviation': 'Civil'}}
        for u, p in chunk]},
        'page': {'totalElements': total, 'totalPages': max(1, -(-total//size))}}

BEAT = '''
[[company]]
name = "Telesat"
[company.courts]
searches = [{ term = "Telesat", type = "contains" }]
'''
EXPORT = {'mode': 'ok', 'reporters': []}

class Resp:
    def __init__(s, code=200, js=None, text=''): s.status_code=code; s._js=js; s.text=text or json.dumps(js)
    def json(s): return s._js
    def raise_for_status(s):
        if s.status_code >= 400: raise Exception(f'{s.status_code} Error for url: {s._url}')

def fake_get(url, params=None, headers=None, timeout=None):
    if 'api1.courts' in url:
        return Resp(js=search(params['partyHeader.partyActorInstance.displayName'],
                              params['partyHeader.partyActorInstance.displayNameSearchType'],
                              int(params['page']), int(params['size'])))
    if 'beat-companies' in url:
        return Resp(text=BEAT)
    if url == EXPORT_URL:
        if EXPORT['mode'] == 'down':
            r = Resp(code=500, js={}); r._url = f'{url}?token={params["token"]}'; return r
        if params.get('token') != TOKEN: return Resp(js={'ok': False, 'error': 'forbidden'})
        return Resp(js={'ok': True, 'reporters': EXPORT['reporters']})
    raise AssertionError('unexpected url ' + url)

SENT = []
FAIL_TO = set()   # addresses whose email "fails" to send
def _fake_send(cfg, pw, sender, to, subj, plain, html):
    if to in FAIL_TO: raise OSError('SMTP down (test)')
    SENT.append((to, subj, plain, html))

def run(label, configured=True):
    SENT.clear()
    os.environ['SMTP_PASS'] = 'x'
    if configured:
        os.environ['COURTS_EXPORT_URL'] = EXPORT_URL; os.environ['COURTS_EXPORT_TOKEN'] = TOKEN
    else:
        os.environ.pop('COURTS_EXPORT_URL', None); os.environ.pop('COURTS_EXPORT_TOKEN', None)
    spec = importlib.util.spec_from_file_location('monitor', os.path.join(WORK, 'monitor.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    m.requests = types.SimpleNamespace(get=fake_get)
    m.send_email = _fake_send
    print(f'\n===== {label} =====')
    m.main()
    for to, subj, plain, html in SENT:
        print(f'--> {to} | {subj}')
    return {to: (subj, plain, html) for to, subj, plain, html in SENT}

def cache():
    return json.load(open(os.path.join(WORK, 'cache.json')))
