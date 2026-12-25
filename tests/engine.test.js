// Run: node tests/engine.test.js   (no dependencies). All numbers are made up. Expected values are worked out by hand, not copied from the app.
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const m = { exports: {} }; new Function('module', html.match(/<script id="acq-engine">([\s\S]*?)<\/script>/)[1])(m); const A = m.exports;
let pass = 0, fail = 0;
const ok = (name, c, info) => { if (c) pass++; else { fail++; console.log('FAIL', name, info === undefined ? '' : info); } };
const near = (name, a, b, t) => ok(name, Math.abs(a - b) <= (t || .01), a + ' expected ' + b);
const gate = (r, id) => r.elig.items.concat(r.dates.items, r.ready.items, r.safe.items).find(g => g.id === id);
function cfg(o) {
  const c = { date: '2028-02-01', units: 4, rents: [1000, 1000, 1000, 1000], liveIn: 0, rehab: 0, taxYr: 4800, insYr: 2400, utilMo: 200, apprRent: 0, apprVac: 0, valueAfter: 0,
    rVA: .06, rFHA: .06, rCONV: .06, rINV: .06, rDSCR: .06, pmi: .01, vac: .05, maint: .05, capex: .05, mgmt: 0, taxRate: .02, insPerUnit: 600, util: 200, closePct: .03, sellPct: 0, prefDSCR: 1.2, prefCoC: .06, prefRet5: .1, startResPerUnit: 1000, vaExempt: true, amiLimit: 80000, taxShare: .2,
    scn: { vac: .05, repairs: 1, tax: 1, ins: 1, ot: 1, rate: 0 },
    inc: { wage: 40, hours: 40, ot: 600, otMonths: 24, otNeed: 24, va: 1000, gross: { VA: .15, FHA: .15, CONV: .25 }, override: 0 }, taxesMo: 1500, region: 'Midwest', household: 2, liveSqft: 1000, score: 0,
    debts: { car: { bal: 20000, pmt: 500 }, ev: { bal: 0, pmt: 0 }, student: 100, cardBal: 0, cardMin: 0, other: 0 },
    pearl: { tenantRent: 2400, unitRent: 800, pitia: 2500, bal: 250000, experienced: true, schE: {}, treat: {} },
    coe: 65000, coeKnown: true, countyOverride: 0, fhaOut: false, dates: { moveOut: '2027-07-31', moveOutSet: true, seasoning: { VA: '2027-08-01', FHA: '2027-08-01', CONV: '2027-08-01', INV: '2027-08-01' } },
    lend: { dtiVA: .45, dtiFHA: .5, dtiCONV: .45, vaDown: 0, convDown: .05, dscrDown: .25, dscrMin: 1.1, dscrRes: 6, extraRes: 0, pearlRes: 0, score: 0 },
    cash: { acq: 60000, lenderElig: 0, pearlReserve: 6000, buffer: 1500, bufferTarget: 1500, pearlTarget: 6000, countProtected: false }, house: { surplus: 1500, unit: 0 } };
  return Object.assign(c, o || {});
}
const P = 300000;
// ---- item 2: income
const inc = A.income(cfg().inc, 'VA', 1);
near('base = 40 x 40 x 52 / 12', inc.base, 6933.33); near('VA-loan income adds overtime and 15% gross-up', inc.dti, 6933.33 + 600 + 1150); near('conventional gross-up 25%', A.income(cfg().inc, 'CONV', 1).dti, 6933.33 + 600 + 1250);
near('overtime under 24 months is not counted', A.income(Object.assign({}, cfg().inc, { otMonths: 18 }), 'VA', 1).dti, 6933.33 + 1150);
near('conservative scenario drops overtime', A.income(cfg().inc, 'VA', 0).dti, 6933.33 + 1150);
const noInc = A.analyze(cfg({ inc: Object.assign({}, cfg().inc, { wage: 0 }) }), 'VA', P);
ok('no wage: no guess, not eligible', !noInc.elig.ok && !gate(noInc, 'income').ok);
// ---- item 3: VA entitlement and residual income
ok('2026 and 2027 limits', A.countyLimit('2026-12-31') === 832750 && A.countyLimit('2027-01-01') === 855400 && A.countyLimit('2029-05-01') === 855400);
near('remaining = 25% x 855,400 - 65,000', A.vaRemaining('2027-09-01', 65000), 148850); near('VA.gov worked example (832,750, 75,000 used)', A.vaRemaining('2026-06-01', 75000), 133187.5); near('county override', A.vaRemaining('2027-09-01', 65000, 1000000), 185000);
let v = A.analyze(cfg(), 'VA', P); near('zero down when 25% of price is covered', v.down, 0);
v = A.analyze(cfg(), 'VA', 700000); near('down fills the gap: 175,000 - 148,850', v.down, 26150, .5);
ok('residual table', A.residualNeed('Midwest', 1) === 441 && A.residualNeed('West', 4) === 1117 && A.residualNeed('South', 7) === 1199);
v = A.analyze(cfg(), 'VA', P);
const pi = 300000 * .005 / (1 - Math.pow(1.005, -360)), pitia = pi + 400 + 200;                                          // 1,798.65 + 600
near('payment', v.pitia, 2398.65); near('residual', v.residual, 6933.33 + 600 + 1000 + .75 * 3000 - 1500 - pitia - (2500 - 1800) - 600 - 140, .05);
near('VA debt-to-income', v.dti, (600 + 700 + pitia) / (8683.33 + 2250), 1e-6);
ok('over 41% asks for 20% more residual', (() => { const r = A.analyze(cfg({ inc: Object.assign({}, cfg().inc, { wage: 28 }) }), 'VA', P); return r.dti > .41 && gate(r, 'residual20') && Math.abs(r.residualReq - 738 * 1.2) < .01; })());
ok('lender cap is labelled Lender, residual Agency', gate(v, 'dti').src === 'Lender' && gate(v, 'residual').src === 'Agency');
// ---- items 1 and 7: reserves and buckets
near('VA reserves: 6 months of the new payment only', v.resReq, 6 * pitia, .05);
near('lender can add Pearl months', A.analyze(cfg({ lend: Object.assign({}, cfg().lend, { pearlRes: 3 }) }), 'VA', P).resReq, 6 * pitia + 7500, .05);
near('fund needed = closing + reserves', v.reqCash, 9000 + 6 * pitia, .05);
const tight = (acq, extra) => A.analyze(cfg({ cash: Object.assign({}, cfg().cash, { acq }, extra || {}) }), 'VA', P);
ok('buffer and Pearl reserve never pay for closing', !tight(9000 + 6 * pitia - 100).ready.ok && tight(9000 + 6 * pitia + 1).ready.ok);
ok('protected cash counts as reserves only when switched on', tight(9000 + 6 * pitia - 7000, { countProtected: true }).ready.ok && !tight(9000 + 6 * pitia - 7000).ready.ok);
ok('protected cash can never cover closing itself', !tight(8900, { countProtected: true, pearlReserve: 90000 }).ready.ok);
near('other eligible reserves reduce what the fund holds', tight(60000, { lenderElig: 5000 }).resFromAcq, 6 * pitia - 5000, .05);
ok('safe needs buffer and Pearl reserve whole', !tight(60000, { buffer: 1000 }).safe.ok && !tight(60000, { pearlReserve: 5000 }).safe.ok && tight(60000).safe.ok);
const cv = A.analyze(cfg(), 'CONV', P); near('conventional: 6 months + 2% of Pearl loan', cv.resReq, 6 * cv.pitia + 5000, .05);
const cvNew = A.analyze(cfg({ pearl: Object.assign({}, cfg().pearl, { experienced: false }) }), 'CONV', P); near('under 12 months as landlord adds 6 months of Pearl', cvNew.resReq, 6 * cv.pitia + 5000 + 15000, .05);
near('one-unit conventional home: no 6-month rule', A.analyze(cfg({ units: 1, rents: [1500] }), 'CONV', 150000).resReq, 5000, .05);
const iv = A.analyze(cfg({ cash: Object.assign({}, cfg().cash, { acq: 200000 }) }), 'INV', P); near('investor loan: 6 months, Pearl is still your home', iv.resReq, 6 * iv.pitia, .05);
// ---- item 7: FHA
const f = A.analyze(cfg(), 'FHA', P), fb = 300000 * .965, fpi = fb * 1.0175 * .005 / (1 - Math.pow(1.005, -360)), fp = fpi + fb * .0055 / 12 + 600;
near('FHA payment includes monthly and financed mortgage insurance', f.pitia, fp, .05);
near('self-sufficiency uses all four units less 25%', f.selfNet, 3000); near('appraiser vacancy above 25% wins', A.analyze(cfg({ apprVac: .3, apprRent: 4200 }), 'FHA', P).selfNet, 2940);
ok('self-sufficiency fails when 75% of rent is short', !gate(A.analyze(cfg({ rents: [700, 700, 700, 700] }), 'FHA', P), 'selfsuff').ok);
ok('duplex has no self-sufficiency test', !gate(A.analyze(cfg({ units: 2, rents: [900, 900] }), 'FHA', 200000), 'selfsuff'));
near('FHA counts no rent from the home you leave', f.dti, (600 + 2500 + fp) / (8683.33 + 2250), 1e-5);
near('FHA with lender counting Pearl tenants', A.analyze(cfg({ pearl: Object.assign({}, cfg().pearl, { treat: { FHA: { tenants: 'lease', unit: 'none' } } }) }), 'FHA', P).dti, (600 + 700 + fp) / (8683.33 + 2250), 1e-5);
near('FHA reserves 3 months on 4 units', f.resReq, 3 * fp, .05);
near('Pearl rent can only cancel its own payment', A.analyze(cfg({ pearl: Object.assign({}, cfg().pearl, { tenantRent: 9000 }) }), 'CONV', P).dti, (600 + cv.pitia) / (8783.33 + 2250), 1e-5);
// ---- Pearl: rented units and the unit being vacated
near('Schedule E: (14,000 - 11,000 + 9,000) / 6 months', A.scheduleE({ rents: 14000, expenses: 11000, addBacks: 9000, months: 6 }).monthly, 2000); ok('no Schedule E until entered', !A.scheduleE({ rents: 14000 }).ok);
const pl = o => Object.assign({}, cfg().pearl, o), SE = { rents: 14000, expenses: 11000, addBacks: 9000, months: 6 }, pcx = (o, g, l) => A.pearlCounted(pl(o), g, l !== false);
near('unconfirmed VA: rented units only, 75% of leases', pcx({}, 'VA').total, 1800); near('unconfirmed conventional: vacated unit counts nothing', pcx({}, 'CONV').unit, 0); near('unconfirmed FHA: nothing', pcx({}, 'FHA').total, 0);
near('Schedule E replaces leases once entered, with no second 25% cut', pcx({ schE: SE }, 'CONV').total, 2000); near('FHA still counts nothing with Schedule E until confirmed', pcx({ schE: SE }, 'FHA').total, 0);
near('confirmed: Schedule E plus 75% of the vacated unit', pcx({ schE: SE, treat: { CONV: { tenants: 'sche', unit: 'market' } } }, 'CONV').total, 2600); near('each loan has its own treatment', pcx({ treat: { VA: { tenants: 'none', unit: 'none' } } }, 'CONV').total, 1800);
near('staying at Pearl never counts your own unit', pcx({ treat: { CONV: { tenants: 'lease', unit: 'market' } } }, 'CONV', false).total, 1800);
const gone = (k, o, x) => A.analyze(cfg(Object.assign({ pearl: pl(Object.assign({ vacated: true, housing: 700 }, o || {})) }, x || {})), k, P);
near('once Pearl is fully a rental, VA adds 3 months of its payment', gone('VA').resReq, 6 * pitia + 7500, .05); near('but not if the lender counts none of its rent', gone('VA', { treat: { VA: { tenants: 'none', unit: 'none' } } }).resReq, 6 * pitia, .05);
const gi = gone('INV', {}, { cash: Object.assign({}, cfg().cash, { acq: 200000 }) }); near('investor loan then adds 2% of the Pearl loan', gi.resReq, 6 * gi.pitia + 5000, .05); near('and counts what you pay to live elsewhere', gi.dti, (600 + 700 + 700 + Math.max(0, gi.pitia - 3000)) / (8783.33 + Math.max(0, 3000 - gi.pitia)), 1e-5);
near('renting your unit early changes no owner-loan debt until a lender counts it', gone('CONV').dti, A.analyze(cfg(), 'CONV', P).dti, 1e-9);
ok('unconfirmed treatment is flagged, confirmed is not', gate(A.analyze(cfg(), 'VA', P), 'pearlrent').soft && !gate(A.analyze(cfg({ pearl: pl({ treat: { VA: { tenants: 'lease', unit: 'market' } } }) }), 'VA', P), 'pearlrent').soft);
near('confirmed vacated unit lowers the VA debt load by 600', (A.analyze(cfg(), 'VA', P).dti - A.analyze(cfg({ pearl: pl({ treat: { VA: { tenants: 'lease', unit: 'market' } } }) }), 'VA', P).dti) * (8683.33 + 2250), 600, .01);
near('and raises residual by 600', A.analyze(cfg({ pearl: pl({ treat: { VA: { tenants: 'lease', unit: 'market' } } }) }), 'VA', P).residual - A.analyze(cfg(), 'VA', P).residual, 600, .01);
// ---- funding shortfall
const sh = A.analyze(cfg({ cash: Object.assign({}, cfg().cash, { shortfall: 250 }) }), 'VA', P); ok('any unpaid shortfall blocks safe but is not a lender rule', !sh.safe.ok && sh.ok && !gate(sh, 'funding').ok);
// ---- short debts
const debt = (bal, k, paidDown, pmt) => A.debtsFor({ car: { bal, pmt: pmt || 300, paidDown }, ev: { bal: 0, pmt: 0 } }, 8000, k);
ok('10 or fewer small payments drop out', debt(2900, 'VA') === 0 && debt(3100, 'VA') === 300); ok('a large short loan still counts (over 5% of income)', debt(4500, 'VA', false, 500) === 500); ok('FHA: paying down to 10 payments does not count, paying off does', debt(2900, 'FHA', true) === 300 && debt(0, 'FHA', true) === 0);
// ---- item 4: dates
ok('before occupancy ends: owner loan blocked, investor loan not', !A.analyze(cfg({ date: '2027-07-30' }), 'VA', P).dates.ok && !gate(A.analyze(cfg({ date: '2027-07-30' }), 'INV', P), 'occupancy'));
ok('no occupancy date: no readiness', !A.analyze(cfg({ dates: { moveOut: null, seasoning: {} } }), 'VA', P).ok);
ok('lender date after occupancy wins', !A.analyze(cfg({ date: '2028-01-31', dates: { moveOut: '2027-07-31', seasoning: { VA: '2028-02-01' } } }), 'VA', P).ok);
const soft = A.analyze(cfg({ dates: { moveOut: '2027-07-31', seasoning: {} } }), 'VA', P); ok('no lender date: usable but flagged as an estimate', soft.ok && soft.soft);
ok('add 12 months handles month ends', A.addMonths('2026-07-31', 12) === '2027-07-31' && A.addMonths('2027-08-31', 6) === '2028-02-29');
// ---- item 5: five-year return, checked with a month-by-month loan
const chk = (r, val, sell) => { let b = r.loan; for (let i = 0; i < 60; i++) b -= r.pi - b * r.rate / 12; const g = r.cfOwner * 12 + r.cfFull * 48 + val * (1 - sell) - b - r.down - r.closing - r.rehab; near('five-year gain ' + r.k, r.gain5, g, .5); near('return ' + r.k, r.ret5, g / (r.cashIn + Math.max(0, -r.cfOwner * 12) + Math.max(0, -r.cfFull * 48)), 1e-4); };
chk(A.analyze(cfg({ rehab: 10000 }), 'VA', P), P, 0); chk(A.analyze(cfg({ rehab: 10000 }), 'FHA', P), P, 0); chk(A.analyze(cfg({ rehab: 10000, valueAfter: 330000, sellPct: .07 }), 'CONV', P), 330000, .07);
near('renovation costs money: gain falls by exactly the spend', A.analyze(cfg(), 'VA', P).gain5 - A.analyze(cfg({ rehab: 10000 }), 'VA', P).gain5, 10000, .01);
near('financed fee lowers the gain', A.analyze(cfg(), 'VA', P).fee, 0); ok('non-exempt VA fee 3.3% on second use', Math.abs(A.analyze(cfg({ vaExempt: false }), 'VA', P).fee - 9900) < .01);
// ---- item 6: unit rents and property costs
const mix = A.analyze(cfg({ rents: [700, 1000, 1100, 1200], liveIn: 3 }), 'VA', P); ok('uses each unit rent and skips the one you live in', mix.gross === 4000 && mix.others === 2800);
near('owner cash flow by hand', mix.cfOwner, 2800 * .95 - 400 - 200 - 200 - 400 - pi, .02); near('rented cash flow by hand', mix.cfFull, 4000 * .95 - 1200 - pi, .02);
// ---- item 10: scenarios
const s = x => A.analyze(cfg({ scn: Object.assign({}, cfg().scn, x) }), 'VA', P).cfFull; ok('vacancy, repairs, tax and rates each hurt', s({ vac: .1 }) < s({}) && s({ repairs: 1.3 }) < s({}) && s({ tax: 1.15 }) < s({}) && s({ rate: .005 }) < s({})); near('5 points more vacancy costs 5% of rent', s({}) - s({ vac: .1 }), 200);
// ---- item 8: strategies conserve money
const rows = []; for (let y = 2027, mo = 1, i = 0; i < 36; i++) { rows.push({ date: `${y}-${String(mo).padStart(2, '0')}-10`, acq: 1000, car: 500, ev: 200 }); if (++mo > 12) { mo = 1; y++; } }
const st = { fund: 0, bmw: 12000, ev: 6000, mort: 250000 }, run = (k, o) => A.simulate(k, rows, st, Object.assign({ bmwRate: 0, evRate: 0, pearlRate: 0, pearlPrin: 0, split: .5, haircut: () => 0 }, o || {})), end = a => a[a.length - 1];
for (const k of ['min', 'bmw', 'both', 'hybrid']) { const e = end(run(k)); near('no interest: money in = fund + loans paid, ' + k, e.fund + (12000 - e.bmw) + (6000 - e.ev), 36 * 1700, .01); }
near('Pearl: all surplus goes to principal while the cars are paid on schedule', end(run('pearl')).fund, 0); near('Pearl principal falls by the surplus', 250000 - end(run('pearl')).mort, 36 * 1700 - 18000, .01);
ok('faster payoff is faster', end(run('bmw')).bmwPaid < end(run('hybrid')).bmwPaid && end(run('hybrid')).bmwPaid < end(run('min')).bmwPaid); const it = k => end(run(k, { bmwRate: .08, evRate: .09 })).interest; ok('interest: both < BMW < minimum', it('both') < it('bmw') && it('bmw') < it('min'));
near('scenario haircut reduces the fund', end(run('min')).fund - end(run('min', { haircut: () => 100 })).fund, 3500, .01);
ok('minimum payments build the fund first', run('min')[5].fund > run('hybrid')[5].fund && run('hybrid')[5].fund > run('bmw')[5].fund);
// ---- why a loan is blocked and what clears it: every fix is applied and rechecked
const rx = (o, k, price) => { const c = cfg(o); return { c, l: A.remedies(c, k, price), r: A.analyze(c, k, price) }; }, dollars = t => Number(t.match(/\$([\d,]+)/)[1].replace(/,/g, ''));
let q = rx({}, 'CONV', 500000), dx = q.l.find(x => /^dti/.test(x.id)); ok('blocked loan lists its rules', !q.r.elig.ok && dx && dx.src === 'Lender');
const cut = dollars(dx.fix) + 1; ok('cutting debts by the stated amount clears the ratio', gate(A.analyze(cfg({ debts: Object.assign({}, cfg().debts, { other: -cut }) }), 'CONV', 500000), 'dti').ok && !gate(A.analyze(cfg({ debts: Object.assign({}, cfg().debts, { other: -cut + 20 }) }), 'CONV', 500000), 'dti').ok);
const extraInc = Number(dx.fix.match(/document \$([\d,]+)/)[1].replace(/,/g, '')) + 1; ok('adding the stated income clears the ratio', gate(A.analyze(cfg({ inc: Object.assign({}, cfg().inc, { ot: 600 + extraInc }) }), 'CONV', 500000), 'dti').ok);
const pay = Number(dx.fix.match(/pay \$([\d,]+)/)[1].replace(/,/g, '')); ok('paying the stated price clears the ratio', gate(A.analyze(cfg(), 'CONV', pay), 'dti').ok && !gate(A.analyze(cfg(), 'CONV', pay + 2500), 'dti').ok);
q = rx({ rents: [700, 700, 700, 700] }, 'FHA', P); const ss = q.l.find(x => x.id === 'selfsuff'), need = dollars(ss.fix) + 1; ok('stated appraiser rent clears FHA self-sufficiency', gate(A.analyze(cfg({ rents: [700, 700, 700, 700], apprRent: need }), 'FHA', P), 'selfsuff').ok);
q = rx({ cash: Object.assign({}, cfg().cash, { acq: 5000 }) }, 'VA', P); near('cash fix is the exact gap', dollars(q.l[0].fix), 9000 + 6 * pitia - 5000, 1);
ok('every blocked rule gets a reason and a fix', ['VA', 'FHA', 'CONV', 'HOME', 'INV', 'DSCR'].every(k => { const z = rx({}, k, 900000); return z.l.length > 0 && z.l.every(x => x.why && x.fix && x.src); })); ok('nothing to fix when nothing blocks', A.remedies(cfg(), 'VA', P).length === 0);
// ---- solvers
const mp = A.maxPrice(cfg(), 'VA').P; ok('max price passes, next step fails', (() => { const a = A.analyze(cfg(), 'VA', mp), b = A.analyze(cfg(), 'VA', mp + 2500); return a.elig.ok && a.ready.ok && !(b.elig.ok && b.ready.ok); })());
const mr = A.minRent(cfg(), 'VA', 400000); ok('minimum rent hits the target', A.analyze(cfg({ rents: Array(4).fill(mr) }), 'VA', 400000).dscrFull >= 1.2 && A.analyze(cfg({ rents: Array(4).fill(mr - 10) }), 'VA', 400000).dscrFull < 1.2);
console.log(pass + ' passed, ' + fail + ' failed'); process.exit(fail ? 1 : 0);
