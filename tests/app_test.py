"""Browser tests with made-up numbers. Run: python3 tests/app_test.py  (needs playwright and Chrome)"""
import json, os, re, sys, datetime, tempfile
from playwright.sync_api import sync_playwright
PAGE = 'file://' + os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'index.html'))
html = open(PAGE[7:], encoding='utf-8').read()
setup = json.loads(re.search(r'const EXAMPLE=(\{.*?\});\nfunction loadProfile', html, re.S).group(1)); setup['example'] = False
SETUP = 'wealth-plan-private-setup-v1'
saved = {'wealth-plan-card-breakdown-v2': {'cardA': 900, 'cardB': 0}, 'wealth-plan-credit-card-snapshot-v1': {'balance': 900, 'date': '2026-12-20', 'phase': 'after'},
  'wealth-plan-loan-snapshot-v2': {'date': '2026-12-20', 'mortgage': 299000, 'bmw': 14000, 'ev': 9000}, 'wealth-plan-personal-buffer-snapshot-v1': {'balance': 200, 'date': '2026-12-20', 'phase': 'after'},
  'wealth-plan-pearlReserve-snapshot-v1': {'balance': 100, 'date': '2026-12-20', 'phase': 'after'}, 'wealth-plan-commercialFund-snapshot-v1': {'balance': 50, 'date': '2026-12-20', 'phase': 'after'},
  'wealth-plan-paycheck-income-by-date-v1': {'2026-09-01': 2500, '2026-10-13': 2500, '2026-10-27': 2500, '2027-01-05': 4000},
  'deal-analyzer-v1': {'props': [{'id': 'old', 'n': 'Old saved deal', 'units': 4, 'price': 200000, 'rent': 1000, 'rehab': 5000}], 'sel': 'old', 'own': {'income': 9000}, 'a': {'rVA': .065}}}
saved = {k: json.dumps(v) for k, v in saved.items()}
P, F = 0, 0
def ok(name, c, info=''):
    global P, F
    if c: P += 1
    else: F += 1; print('FAIL', name, info)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    errs = []
    def page(store, when, w=390):
        c = b.new_context(viewport={'width': w, 'height': 844}, is_mobile=True, has_touch=True, accept_downloads=True); c.route('**/*', lambda r: r.abort() if r.request.url.startswith('http') else r.continue_())
        g = c.new_page(); g.on('pageerror', lambda e: errs.append(str(e))); g.clock.install(time=datetime.datetime.fromisoformat(when)); g.goto(PAGE)
        if store is not None: g.evaluate('s=>{localStorage.clear();for(const k in s)localStorage.setItem(k,s[k])}', store); g.reload()
        return g
    dump = lambda g: g.evaluate('({...localStorage})')
    bal = lambda g: g.evaluate('(()=>{const r=actualBalanceRow();return{cards:r["Credit Cards Balance"],buffer:r["Personal Buffer Balance"],pres:r["Pearl Reserve Balance"],fund:r["Multifamily Acquisition Fund Balance"],mort:r["Mortgage Balance"],bmw:r["Car Balance"],ev:r["EV Balance"]}})()')
    tab = lambda g, t: g.click(f'.nav-btn[data-tab={t}]')
    # 1 no setup file
    g = page(saved, '2026-12-23T12:00:00-05:00')
    ok('setup card shows', g.is_visible('#setupGate')); ok('tabs hidden until restored', not g.is_visible('#dashboardTab')); ok('nothing saved is touched without a setup', dump(g) == saved, set(dump(g)) ^ set(saved))
    # 2 restore keeps balances
    f = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump({'version': 2, 'storage': {SETUP: json.dumps(setup)}}, f); f.close()
    g.set_input_files('#backupFile', f.name); g.wait_for_selector('#dashboardTab', state='visible'); d = dump(g)
    ok('setup restored', not g.is_visible('#setupGate') and SETUP in d); ok('every saved value survives the restore', set(saved) <= set(d) and all(json.loads(d.get(k) or 'null') == json.loads(v) for k, v in saved.items()), [(k, v, d.get(k)) for k, v in saved.items() if d.get(k) != v])
    ok('actual balances are the saved ones', bal(g) == {'cards': 900, 'buffer': 200, 'pres': 100, 'fund': 50, 'mort': 299000, 'bmw': 14000, 'ev': 9000}, bal(g))
    ok('paycheck override shows for its date', g.evaluate('liveInputs.nextPaycheck') == 4000 and g.evaluate('PLAN.find(r=>r.Date==="2027-01-05"&&r.Source.startsWith("Paycheck")).Income') == 4000)
    ok('saved property is still there', g.evaluate('__deal.state.props.map(p=>p.n)') == ['Old saved deal'] and g.evaluate('__deal.state.own.income') == 9000)
    # restoring twice, and restoring a broken file, change nothing
    one = dump(g); g.set_input_files('#backupFile', f.name); g.wait_for_timeout(500); ok('restoring the setup again changes nothing', dump(g) == one, [k for k in one if dump(g).get(k) != one[k]])
    bad = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); bad.write('{"version":2,"stor'); bad.close(); tab(g, 'inputsTab'); g.set_input_files('#backupFile', bad.name); g.wait_for_timeout(300); ok('a broken file changes nothing', dump(g) == one and 'Could not restore' in g.inner_text('#backupStatus'))
    # 3 dates pass, nothing confirmed
    store = d; store['wealth-plan-actual-tracking-start-v1'] = '2026-12-23'
    g = page(store, '2027-01-06T12:00:00-05:00')
    ok('passing dates change no actual balance', bal(g) == {'cards': 900, 'buffer': 200, 'pres': 100, 'fund': 50, 'mort': 299000, 'bmw': 14000, 'ev': 9000}, bal(g))
    t = g.inner_text('#cashSafety'); ok('dashboard asks for confirmation', 'not confirmed' in t and 'Mortgage $2,600' in t and 'EV payment $200' in t, t)
    first = g.evaluate('(()=>{const n=new Date();const r=PLAN.find(r=>Number(r.Income)>0&&cutoff4PM(r.Date)>n&&!r._isActualSnapshot);const i=PLAN.indexOf(r);let k=i-0;return [r.Date,r["Credit Cards Balance"]+ (r["Credit Cards"]||0),r["Personal Buffer Balance"]-(r["Personal Buffer"]||0),r["Multifamily Acquisition Fund Balance"]-(r["Multifamily Acquisition Fund"]||0)]})()')
    ok('projection restarts from actual balances', abs(first[1] - 900) < .01 and abs(first[2] - 200) < .01 and abs(first[3] - 50) < .01, first)
    # 4 confirm a payday
    tab(g, 'paydayTab'); row = g.evaluate('(()=>{const r=PLAN.find(r=>r.Date==="2027-01-05"&&r.Source.startsWith("Paycheck"));return{n:r._sheetRow,m:rowMoves(r)}})()')
    ok('test payday moves money', sum(row['m'].values()) > 0, row)
    g.click(f'#paydayList .check-row[data-row="{row["n"]}"]'); x = bal(g); m = row['m']
    ok('confirmed moves count exactly once', abs(x['cards'] - (900 - m['cards'])) < .01 and abs(x['buffer'] - (200 + m['buffer'])) < .01 and abs(x['fund'] - (50 + m['commercialFund'])) < .01, (x, m))
    g.reload(); ok('confirmation survives reload', bal(g) == x)
    # 5 entering a new balance replaces, never double counts; marks stay on their payday
    g.evaluate('(()=>{creditCards.cardA=333;creditCardSnapshot={balance:333,date:todayISO(),phase:"before"};saveCreditCardSnapshot();recalculatePlan()})()')
    ok('new card balance is final', bal(g)['cards'] == 333); ok('mark stays on its payday', g.evaluate('PLAN.filter(isDone).map(r=>r.Date)') == ['2027-01-05'])
    # 6 bills and loans
    tab(g, 'billsTab'); g.click('[data-bill="2027-01-01|car"]'); ok('paid car bill lowers the loan by principal', abs(bal(g)['bmw'] - (14000 - (350 - 14000 * .06 / 12))) < .02, bal(g)); g.click('[data-bill="2027-01-01|car"]'); ok('undo restores it', bal(g)['bmw'] == 14000)
    # 7 future rows cannot be confirmed early
    g.evaluate('toggleDone(PLAN.find(r=>r.Date>todayISO()&&r.Income>0))'); ok('future payday cannot be marked', g.evaluate('PLAN.filter(isDone).length') == 1)
    # 8 plan inputs are editable on the device
    tab(g, 'inputsTab'); g.fill('[data-plan-input="Utilities"]', '333'); g.dispatch_event('[data-plan-input="Utilities"]', 'change'); g.reload(); ok('edited plan input persists', g.evaluate('inputNumber("Utilities",0)') == 333)
    # 9 backup to a new device
    tab(g, 'inputsTab')
    with g.expect_download() as dl: g.click('#exportBackup')
    path = dl.value.path(); before = bal(g); n = page({}, '2027-01-06T12:00:00-05:00'); n.set_input_files('#backupFile', path); n.wait_for_selector('#dashboardTab', state='visible')
    ok('backup carries balances and confirmations to a new device', bal(n) == before, (bal(n), before)); ok('backup carries setup', n.evaluate('inputNumber("Utilities",0)') == 333)
    # 10 old checkmarks move from row numbers to dates
    num = page(dict(store), '2026-12-23T12:00:00-05:00').evaluate('PLAN.find(r=>r.Date==="2026-12-22"&&r.Source.startsWith("Paycheck"))._sheetRow'); s2 = dict(store); s2.pop('wealth-plan-done-moves-v2', None); s2[f'sheet-row-{num}'] = '1'
    ok('old checkmark lands on the right payday', page(s2, '2026-12-23T12:00:00-05:00').evaluate('PLAN.filter(isDone).map(r=>r.Date)') == ['2026-12-22'])
    # financing preferences
    fs = dict(store); da = json.loads(fs['deal-analyzer-v1']); da['props'].append({'id': 'two', 'n': 'Second deal', 'units': 2, 'price': 150000, 'rent': 950, 'rehab': 0}); da['props'].append({'id': 'big', 'n': 'Too big', 'units': 4, 'price': 900000, 'rent': 900, 'rehab': 0}); da['own'].update(closeDate='2026-07-15', closeOK=1); fs['deal-analyzer-v1'] = json.dumps(da)
    g = page(fs, '2026-12-23T12:00:00-05:00'); was = dump(g); tab(g, 'dealTab'); ks = lambda i, s='base': g.evaluate(f'__deal.evalP(__deal.state.props[{i}],"{s}").list.map(l=>l.k)'); full = lambda i, s: g.evaluate(f'__deal.evalP(__deal.state.props[{i}],"{s}").list.map(l=>[l.k,l.eligible,l.works,l.safe,l.r.reqCash,l.r.dti,l.r.gain5])')
    used = lambda: g.evaluate('(()=>{const o=new Set();for(const p of __deal.state.props)for(const s of ["cons","base","opt"]){__deal.evalP(p,s).list.forEach(l=>o.add(l.k));__deal.pays(p,s).forEach(x=>[x.ek,x.wk,x.sk,x.k].forEach(k=>k&&o.add(k)));__deal.strat(p,s).forEach(x=>[x.ek,x.wk,x.sk].forEach(k=>k&&o.add(k)))}return [...o].sort()})()')
    ok('default is VA, FHA and owner-occupied conventional', ks(0) == ['VA', 'FHA', 'CONV', 'HOME']); ok('looking changes no saved data', dump(g) == was)
    ok('no table in any scenario uses a loan that is off', set(used()) <= {'VA', 'FHA', 'CONV', 'HOME'}, used())
    for i in ('cmp', 'when', 'strat', 'pay', 'q', 'c', 'w', 'f', 'm', 'p'): g.click(f'details[data-did={i}] summary'); g.wait_for_timeout(60)
    body = ' '.join(g.inner_text(f'details[data-did={i}]') for i in ('cmp', 'when', 'strat', 'pay', 'q', 'c', 'w', 'f', 'm', 'p')); body = re.sub(r'Not considered, by your choice: [^.]*\.', '', body); ok('off loans never appear as an option', 'DSCR loan' not in body and 'Investor conv' not in body)
    b4 = {(i, s): full(i, s) for i in (0, 1, 2) for s in ('cons', 'base', 'opt')}; g.click('[data-who=all][data-fin=INV]'); g.click('[data-who=all][data-fin=DSCR]')
    ok('investor and DSCR appear once enabled', ks(0) == ['VA', 'FHA', 'CONV', 'HOME', 'INV', 'DSCR']); ok('turning loans on changes no other loan', all([x for x in full(i, s) if x[0] not in ('INV', 'DSCR')] == v for (i, s), v in b4.items()))
    g.click('[data-who=all][data-fin=INV]'); g.click('[data-who=all][data-fin=DSCR]'); ok('turning them off restores every result', all(full(i, s) == v for (i, s), v in b4.items()))
    g.click('[data-sel=two]'); g.click('details[data-did=fin] summary'); g.wait_for_timeout(80)
    for k in ('VA', 'FHA', 'CONV'): g.click(f'[data-who=two][data-fin={k}]') if k != 'CONV' else None
    ok('one property can differ', ks(1) == ['CONV', 'HOME'] and ks(0) == ['VA', 'FHA', 'CONV', 'HOME']); g.click('[data-who=two][data-fin=CONV]'); ok('the last loan cannot be turned off', ks(1) == ['CONV', 'HOME'] and 'at least one' in g.inner_text('#finmsgp'))
    g.click('[data-who=all][data-fin=FHA]'); ok('global change leaves the custom property alone', ks(1) == ['CONV', 'HOME'] and ks(0) == ['VA', 'CONV', 'HOME'])
    g.click('details[data-did=x] summary'); g.wait_for_timeout(80); g.fill('#de_price', '151000'); g.dispatch_event('#de_price', 'change'); ok('editing a property keeps its financing', ks(1) == ['CONV', 'HOME'] and g.evaluate('__deal.state.props[1].price') == 151000)
    g.reload(); tab(g, 'dealTab'); ok('choices survive reload', ks(1) == ['CONV', 'HOME'] and ks(0) == ['VA', 'CONV', 'HOME']); aft = dump(g); ok('only the Deal Analyzer key changed', [k for k in was if aft.get(k) != was[k]] == ['deal-analyzer-v1'])
    g.click('details[data-did=fin] summary') if g.get_attribute('details[data-did=fin]', 'open') is None else None; g.wait_for_timeout(80); g.click('#dfinreset'); ok('back to default works', ks(1) == ['VA', 'CONV', 'HOME'] and 'fin' not in g.evaluate('__deal.state.props[1]')); g.click('[data-who=all][data-fin=FHA]')
    # four cash figures
    for k in ('VA', 'CONV'):
        for s in ('cons', 'base', 'opt'):
            c = g.evaluate(f'__deal.cash(__deal.state.props[0],"{k}","{s}")'); fund = g.evaluate(f'__deal.fund("{s}")'); hit = next((d for d, v in fund if v >= c['need'] - .5), None)
            ok(f'cash adds up {k} {s}', abs(c['need'] - c['closing'] - c['reserves']) < .01 and c['have'] == 50 and abs(c['left'] - (c['need'] - 50)) < .01 and c['ready'] == hit, (c, hit))
    # nothing preferred qualifies
    g.click('[data-sel=big]'); g.wait_for_timeout(80); t = g.inner_text('#dealTab'); n = t[t.upper().index('NONE OF YOUR PREFERRED LOANS QUALIFY'):t.index('Financing for this property')]
    ok('explains each preferred loan', all(x in n for x in ('VA', 'FHA', 'Conventional')) and n.count('Why.') >= 3 and n.count('Why.') == n.count('To fix.')); ok('no substitute is offered', 'DSCR loan' not in n and 'Investor conv' not in n and 'Not considered, by your choice: Investor, DSCR' in n); ok('no date is invented', all(not x[1] for x in full(2, 'base')))
    # 11 Deal Analyzer: old saved deal, new fields, every section, three widths
    for w in (375, 390, 430):
        g = page(store, '2026-12-23T12:00:00-05:00', w); tab(g, 'dealTab'); ok(f'old deal loads {w}', 'Old saved deal' in g.inner_text('#dealTab'))
        ok('old lender income and rate kept', '$9,000' in (g.evaluate('__deal.evalP(__deal.state.props[0]).list[0].r.elig.items.map(x=>x.msg).join()')) and g.evaluate('__deal.evalP(__deal.state.props[0]).list[0].r.rate') == .065)
        ok('no closing date: owner loans give no date', g.evaluate('__deal.evalP(__deal.state.props[0]).list.filter(l=>l.r.owner).every(l=>!l.eligible)'))
        for i in ('add', 'when', 'strat', 'pay', 'q', 'c', 'w', 'f', 'm', 'p', 'x', 'src', 'lend', 'asm'):
            g.click(f'details[data-did={i}] summary'); g.wait_for_timeout(80); ok(f'section {i} renders', len(g.inner_text(f'details[data-did={i}] .din')) > 40)
        g.fill('#do_closeDate', '2026-07-15'); g.dispatch_event('#do_closeDate', 'change')
        ok('closing date is not used before you confirm it', g.is_visible('#dclose') and g.evaluate('__deal.evalP(__deal.state.props[0]).list.filter(l=>l.r.owner).every(l=>!l.eligible)')); g.click('#dclose'); ok('confirm card goes away', not g.is_visible('#dclose')); ds = g.evaluate('__deal.evalP(__deal.state.props[0]).list.map(l=>[l.r.owner,l.eligible,l.safe])')
        ok('owner dates never precede the 12-month mark', all((not o) or (e is None) or e >= '2027-07-15' for o, e, s in ds), ds); ok('safe never precedes eligible', all(s is None or (e and s >= e) for o, e, s in ds), ds)
        ok('safe always means the conservative case is safe too', g.evaluate('(()=>{const p=__deal.state.props[0],c=__deal.evalP(p,"cons").list;return ["base","opt"].every(s=>__deal.evalP(p,s).list.every((l,i)=>!l.safe||(c[i].safe&&l.safe>=c[i].safe)))})()'))
        rent = lambda: g.evaluate('PLAN.filter(r=>r.Source==="Pearl rent"&&r.Date>="2027-01-05").map(r=>[r.Date,r.Income])')
        same = lambda: g.evaluate('PLAN.filter(r=>r.Source==="Pearl rent"&&r.Date>="2027-01-05").every(r=>{const s=__deal.split(r.Date,"base");return Math.abs(s.tenant+s.unit-r.Income)<.01})')
        ok('Payday Plan and Deal Analyzer use the same rent on every rent day', same() and len(rent()) == 36)
        tab(g, 'inputsTab')
        for l, v in (('Pearl unit 1 rent', 800), ('Pearl unit 2 rent', 700), ('Pearl unit 3 rent', 650), ('My Pearl unit, target rent', 950)): g.fill(f'[data-pearl-input="{l}"]', str(v)); g.dispatch_event(f'[data-pearl-input="{l}"]', 'change')
        g.fill('[data-pearl-input="My Pearl unit, rental start"]', '2027-10-12'); g.dispatch_event('[data-pearl-input="My Pearl unit, rental start"]', 'change'); r = rent()
        ok('three rents now, all four from the first 5th after the start date', all(x == (2150 if d < '2027-10-12' else 3100) for d, x in r) and dict(map(tuple, r))['2027-10-05'] == 2150 and dict(map(tuple, r))['2027-11-05'] == 3100, r); ok('Deal Analyzer follows the edit', same())
        ok('totals are worked out, not typed', '$2,150' in g.inner_text('#inputList') and '$3,100' in g.inner_text('#inputList') and not g.query_selector('[data-plan-input="Future rent"]')); g.reload(); ok('rents and start date survive reload', rent() == r and same())
        tab(g, 'dealTab')
        plan0 = g.evaluate('JSON.stringify([PLAN,INPUTS,SUMMARY,DATA.derived,liveInputs])'); keep = dump(g); py = g.evaluate('__deal.pays(__deal.state.props[0],"base")')
        ok('paycheck comparison leaves the real plan and storage alone', g.evaluate('JSON.stringify([PLAN,INPUTS,SUMMARY,DATA.derived,liveInputs])') == plan0 and dump(g) == keep); ok('five paychecks', [x['pay'] for x in py] == [3000, 3500, 4000, 4500, 5000])
        g.click('details[data-did=pay] summary') if g.get_attribute('details[data-did=pay]', 'open') is None else None; g.wait_for_timeout(80); cells = g.eval_on_selector_all('details[data-did=pay] tbody tr', 'e=>e.map(r=>[...r.cells].slice(1,4).map(c=>c.innerText.trim()))')
        ok('every purchase date names its loan', all(c == 'no' or re.match(r'^[A-Z][a-z]{2} 20\d\d\s+(VA|FHA|Conventional|HomeReady|Investor conv\.|DSCR loan)$', c) for r in cells for c in r) and any(c != 'no' for r in cells for c in r), cells)
        ok('bigger paychecks save more and are never later', all(a['y29'] < c['y29'] and a['y28'] <= c['y28'] and (c['elig'] or '9') <= (a['elig'] or '9') and (c['safe'] or '9') <= (a['safe'] or '9') for a, c in zip(py, py[1:])), py)
        ok('dated paycheck override beats the what-if amount', g.evaluate('planForPaycheck(5000).find(r=>r.Date==="2027-01-05"&&r.Source.startsWith("Paycheck")).Income') == 4000)
        dates = [g.evaluate(f'(()=>{{const l=__deal.evalP(__deal.state.props[0],"{k}").list.find(l=>l.k==="VA");return l.eligible||"9999"}})()') for k in ('opt', 'base', 'cons')]; ok('optimistic <= base <= conservative', dates == sorted(dates), dates)
        g.evaluate('(()=>{const s=__deal.state;s.sc={cons:{pearlHit:10}};__deal.render()})()'); ok('a conservative shortfall removes every safe date, base view too', g.evaluate('["base","opt","cons"].every(s=>__deal.evalP(__deal.state.props[0],s).list.every(l=>!l.safe))') and all(not x['safe'] for x in g.evaluate('__deal.pays(__deal.state.props[0],"base")'))); g.evaluate('(()=>{__deal.state.sc={};__deal.render()})()')
        g.click('details[data-did=x] summary'); g.wait_for_timeout(80)
        g.fill('#de_r2', '1200'); g.dispatch_event('#de_r2', 'change'); ok('unit rent saved', g.evaluate('__deal.state.props[0].rents[1]') == 1200)
        for t in ('dashboardTab', 'paydayTab', 'billsTab', 'inputsTab', 'dealTab'): tab(g, t); ok(f'no sideways scroll {t} {w}', not g.evaluate('document.documentElement.scrollWidth>innerWidth'))
    ok('no script errors', not errs, errs); b.close()
print(P, 'passed,', F, 'failed'); sys.exit(1 if F else 0)
