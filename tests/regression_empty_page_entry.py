"""Regression test for the Nov 23-Dec 3, 2026 outage: an empty watchlist-page
entry silenced David's file. Usage, from the repo folder: python3 tests/regression_empty_page_entry.py"""
import json, os, sys
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'harness.py')).read())
FAILS = []
def check(c, m):
    print(('  PASS ' if c else '  FAIL ') + m)
    if not c: FAILS.append(m)
# Realistic cache: David's Telesat already reported except one case filed since Nov 22
json.dump({'davidreevelycompanies:company:Telesat': ['tele-0','tele-1','tele-2'],
           'sheet:claire.brownell@thelogic.co:company:Koho': [f'koho-{i}' for i in range(5)]},
          open(os.path.join(WORK, 'cache.json'), 'w'))
claire = {'email':'claire.brownell@thelogic.co','name':'Claire Brownell','paused':False,'new_company_mode':'baseline',
          'companies':[{'name':'Koho','searches':[{'term':'Koho','type':'contains'}]}]}
david_empty = {'email':'david.reevely@thelogic.co','name':'David Reevely','paused':False,'new_company_mode':'baseline','companies':[]}
EXPORT['reporters'] = [claire, david_empty]
out = run('empty David page entry (the bug)')
check('david.reevely@thelogic.co' in out, 'David emailed from his file despite empty page entry')
check(out.get('david.reevely@thelogic.co', ('',))[0] == '[Courts] 1 new case(s)', 'case missed during the gap is reported, nothing older')
check(sum(1 for t in SENT if t[0]=='david.reevely@thelogic.co') == 1, 'David gets exactly one email')
check('claire.brownell@thelogic.co' in out and sum(1 for t in SENT if t[0]=='claire.brownell@thelogic.co') == 1, 'Claire unaffected, one email')
# If David later really does put companies on the page, the page takes over
EXPORT['reporters'] = [claire, dict(david_empty, companies=[{'name':'Shopify','searches':[{'term':'SHOPIFY INC.','type':'exact'}]}])]
out = run('David page entry with companies')
check(sum(1 for t in SENT if t[0]=='david.reevely@thelogic.co') == 1 and 'Shopify' in out['david.reevely@thelogic.co'][1], 'non-empty page entry supersedes the file')
print('FAILURES:', FAILS or 'none')
