"""Main scenario suite (31 checks). Usage, from the repo folder: python3 tests/scenarios.py"""
import json, os, sys
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'harness.py')).read())

def write_cache(c): json.dump(c, open(os.path.join(WORK, 'cache.json'), 'w'))
def check(cond, msg):
    print(('  PASS ' if cond else '  FAIL ') + msg)
    if not cond: FAILS.append(msg)
FAILS = []

# Starting state: David and Claire both already have everything reported (file era).
write_cache({
    'davidreevelycompanies:company:Telesat': [f'tele-{i}' for i in range(4)],
    'clairebrownellcompanies:company:Neo Financial': [f'claire-neo-{i}' for i in range(30)],
    'clairebrownellcompanies:company:Koho': [f'koho-{i}' for i in range(5)],
    'clairebrownellcompanies:company:Wealthsimple': [],
})

# 1. Page not configured: behaves exactly as before.
out = run('1. not configured', configured=False)
check(set(out) == {'david.reevely@thelogic.co', 'claire.brownell@thelogic.co'}, 'both file reporters emailed')
check(all(s == '[Courts] Nothing new' for s, _, _ in out.values()), 'nothing re-reported (phrase filter drops NEO GLOBAL bycatch)')
check('davidreevelycompanies:terms:Telesat' in cache(), 'terms record created for legacy company')

# 2. Page configured: Claire migrated (baseline), Jane new (baseline), Pat new (full), Sam paused.
EXPORT['reporters'] = [
    {'email': 'claire.brownell@thelogic.co', 'name': 'Claire Brownell', 'paused': False, 'new_company_mode': 'baseline',
     'companies': [{'name': 'Neo Financial', 'searches': [{'term': 'Neo Financial', 'type': 'contains'}]},
                   {'name': 'koho', 'searches': [{'term': 'Koho', 'type': 'contains'}]},   # retyped lower-case
                   {'name': 'Wealthsimple', 'searches': [{'term': 'Wealthsimple', 'type': 'contains'}]}]},
    {'email': 'jane.jones@thelogic.co', 'name': 'Jane Jones', 'paused': False, 'new_company_mode': 'baseline',
     'companies': [{'name': '<b>Shopify</b>', 'searches': [{'term': 'SHOPIFY INC.', 'type': 'exact'}]}]},
    {'email': 'pat.p@thelogic.co', 'name': 'Pat', 'paused': False, 'new_company_mode': 'full',
     'companies': [{'name': 'Shopify', 'searches': [{'term': 'Shopify', 'type': 'contains'}]}]},
    {'email': 'sam.s@thelogic.co', 'name': 'Sam', 'paused': True, 'new_company_mode': 'baseline',
     'companies': [{'name': 'Shopify', 'searches': [{'term': 'Shopify', 'type': 'contains'}]}]},
    {'email': 'empty@thelogic.co', 'name': 'Empty', 'paused': False, 'new_company_mode': 'baseline', 'companies': []},
]
out = run('2. page live')
check(sum(1 for t in SENT if t[0] == 'claire.brownell@thelogic.co') == 1, 'Claire gets exactly one digest (file superseded)')
check(out['claire.brownell@thelogic.co'][0] == '[Courts] Nothing new', 'Claire: migrated cache, nothing re-reported')
import tomllib
page_url = tomllib.load(open(os.path.join(WORK, 'config.toml'), 'rb'))['watchlist_sheet']['page_url']
check(bool(page_url) and f"Modify your watchlist or pause your daily emails here: {page_url}" in out['jane.jones@thelogic.co'][1],
      'page users get the edit link (page_url is set)')
check("Modify your watchlist" not in out['david.reevely@thelogic.co'][1], 'file reporters get no edit link')
s, plain, html = out['jane.jones@thelogic.co']
check(s == '[Courts] Watchlist updated', 'Jane (baseline): no flood, subject "Watchlist updated"')
check('4 open cases already on file' in plain, 'Jane: note counts 4 existing cases')
check('<b>' not in html and '&lt;b&gt;Shopify' in html, 'Jane: company name HTML-escaped')
s, plain, _ = out['pat.p@thelogic.co']
check(s == '[Courts] 6 new case(s)', 'Pat (full): all 6 existing Shopify cases reported')
check('sam.s@thelogic.co' not in out and 'empty@thelogic.co' not in out, 'paused and empty reporters not emailed')
check('david.reevely@thelogic.co' in out, 'David still runs from beat-companies')

# 3. Next day: a new filing appears; Jane adds a new term to her existing company.
add_case('shop-new', 'SHOPIFY INC.')
EXPORT['reporters'][1]['companies'][0]['searches'].append({'term': 'SHOPIFY COMMERCE SINGAPORE PTE. LTD.', 'type': 'exact'})
out = run('3. next day')
s, plain, _ = out['jane.jones@thelogic.co']
check(s == '[Courts] 1 new case(s)' and 'CV-shop-new' in plain, 'Jane: genuine new filing reported')
check('shopsg-' not in plain and 'New search terms for <b>Shopify</b>: 2 open cases' in plain,
      'Jane: new term backlog (2 cases only under it) baselined, not reported; shop-both already known')
check(out['pat.p@thelogic.co'][0] == '[Courts] 1 new case(s)', 'Pat: only the new filing')
check(out['claire.brownell@thelogic.co'][0] == '[Courts] Nothing new', 'Claire: still quiet')
_, jplain, jhtml = out['jane.jones@thelogic.co']
check('Statement of Claim' in jplain and 'CSD.SCJRecords@ontario.ca with the case number' in jplain
      and "<a href='mailto:CSD.SCJRecords@ontario.ca'>CSD.SCJRecords@ontario.ca</a>" in jhtml,
      'new-case email explains how to get documents, with a mailto link')
check('CSD.SCJRecords' not in out['claire.brownell@thelogic.co'][1], 'nothing-new email has no documents note')

# 4. Third day: a case that matches both an old and a new term at once is a genuine filing.
add_case('shop-new2', 'SHOPIFY INC.', 'SHOPIFY COMMERCE SINGAPORE PTE. LTD.')
EXPORT['reporters'][1]['companies'].append({'name': 'Telesat', 'searches': [{'term': 'Telesat', 'type': 'contains'}]})
out = run('4. third day')
s, plain, _ = out['jane.jones@thelogic.co']
check('CV-shop-new2' in plain and 'Now watching Telesat: 4 open cases' in plain, 'Jane: new filing reported + new company baselined in same email')

# 5. Export endpoint down: alert to admin, file reporters (incl. Claire fallback) still run, token never leaks.
EXPORT['mode'] = 'down'
out = run('5. export down')
check('[Courts] Watchlist fetch failed' in [t[1] for t in SENT], 'admin alert sent')
check('claire.brownell@thelogic.co' in out, 'Claire falls back to her file')
check(out['claire.brownell@thelogic.co'][0] == '[Courts] Nothing new', 'fallback does not re-report')
check(all(TOKEN not in t[2] and TOKEN not in t[3] for t in SENT), 'token never appears in any email')

# 6. Jane's email fails to send: her new case must not be recorded, and goes out next run.
EXPORT['mode'] = 'ok'
add_case('shop-new3', 'SHOPIFY INC.')
FAIL_TO.add('jane.jones@thelogic.co')
out = run('6. Jane send fails')
check('jane.jones@thelogic.co' not in out and 'shop-new3' not in cache()['sheet:jane.jones@thelogic.co:company:<b>Shopify</b>'],
      'failed send: case not marked as reported')
check('shop-new3' in cache()['sheet:pat.p@thelogic.co:company:Shopify'], 'failed send: other reporters still recorded')
FAIL_TO.clear()
out = run('6b. Jane send works again')
check('CV-shop-new3' in out['jane.jones@thelogic.co'][1], 'case from the failed send is reported on the next run')

# 7. Pat renames Shopify (same search term): history carries over, nothing re-reported.
EXPORT['reporters'][2]['companies'][0]['name'] = 'Shopify (renamed)'
out = run('7. Pat renames a company')
check(out['pat.p@thelogic.co'][0] == '[Courts] Nothing new', 'renamed company does not re-report its open cases')
check('sheet:pat.p@thelogic.co:company:Shopify (renamed)' in cache(), 'renamed company gets its own cache entry')

# 8. Whole-word phrase match: "AIR CANADA" must not catch "FAIR CANADA LTD.".
add_case('ac-1', 'AIR CANADA')
add_case('fair-1', 'FAIR CANADA LTD.')
EXPORT['reporters'][2]['companies'].append({'name': 'Air Canada', 'searches': [{'term': 'Air Canada', 'type': 'contains'}]})
out = run('8. whole-word matching')
s, plain, _ = out['pat.p@thelogic.co']
check('CV-ac-1' in plain and 'CV-fair-1' not in plain, 'phrase matches whole words only')

# 9. One reporter's bad data crashes their check: everyone else still gets a digest.
with open(os.path.join(WORK, 'badcompanies.toml'), 'w') as f:
    f.write('[reporter]\nname = "Bad"\nemail = "bad@thelogic.co"\n\n[[companies]]\nname = "Broken"\nsearches = [{ term = 5, type = "contains" }]\n')
try:
    out = run('9. one reporter crashes'); crashed = False
except Exception:
    crashed = True
check(not crashed and 'bad@thelogic.co' not in out and {'jane.jones@thelogic.co', 'pat.p@thelogic.co', 'david.reevely@thelogic.co'} <= set(out),
      'a crash in one reporter does not stop the others')
os.remove(os.path.join(WORK, 'badcompanies.toml'))

print()
print('FAILURES:', FAILS if FAILS else 'none')
