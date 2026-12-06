const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../app/workspace.js'), 'utf8');
const prefix = source.slice(0, source.indexOf('function render()'));
const context = {document: {getElementById: () => ({})}, localStorage: {getItem: () => null}, Intl};
vm.createContext(context);
vm.runInContext(prefix, context);
const evaluate = (input) => vm.runInContext(`({ signals: signals(${input}), label: label(${input}), missing: missingFields(${input}) })`, context);
const unknown = evaluate(`({OverTime:'No',JobSatisfaction:'',WorkLifeBalance:3})`);
assert.equal(unknown.label, 'Нет данных'); assert.equal(unknown.signals.length, 0); assert.equal(unknown.missing.length, 1);
const partial = evaluate(`({OverTime:'Yes',WorkLifeBalance:2})`);
assert.equal(partial.label, 'Нет данных'); assert.equal(partial.signals.length, 2);
for (const value of ['null', 'undefined', '0', '5', 'false', '"  "']) {
  const p = evaluate(`({OverTime:'No',JobSatisfaction:${value},WorkLifeBalance:3})`);
  assert.equal(p.label, 'Нет данных'); assert.equal(p.signals.length, 0);
}
assert.equal(evaluate(`({OverTime:'No',JobSatisfaction:3,WorkLifeBalance:4})`).label, 'Без сигналов');
assert.equal(evaluate(`({OverTime:'Yes',JobSatisfaction:2,WorkLifeBalance:2})`).label, 'Повышенный');
console.log('Data quality and known signals: OK');
