// Проверка реального обработчика калькулятора и переключателя без браузера.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

function element(extra = {}) {
  return {
    textContent: "", innerHTML: "", hidden: false, handlers: {}, attributes: {},
    classList: { toggle() {} },
    addEventListener(event, callback) { this.handlers[event] = callback; },
    setAttribute(name, value) { this.attributes[name] = value; },
    ...extra
  };
}
const ids = [
  "loss-form", "calc-error", "employees", "replacement", "current-rate", "target-rate",
  "saving", "saving-label", "current-loss", "target-loss", "people-difference",
  "model-tag", "model-name", "model-description", "model-found", "model-precision", "model-fp"
];
const elements = Object.fromEntries(ids.map((id) => [id, element()]));
const modelButtons = [element({ dataset: { model: "logistic" } }), element({ dataset: { model: "forest" } })];
function setInputs(employees, replacement, current, target) {
  [employees, replacement, current, target].forEach((value, index) => {
    const id = ["employees", "replacement", "current-rate", "target-rate"][index];
    elements[id].valueAsNumber = value;
    elements[id].validity = { valid: Number.isFinite(value) && value >= 0 };
  });
}
setInputs(1000, 300000, 16, 12);
const document = {
  getElementById: (id) => elements[id],
  querySelectorAll: () => modelButtons
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../app/app.js"), "utf8"),
  { document, Intl, Number, Math, requestAnimationFrame: (fn) => fn() });
const compact = (value) => value.replace(/[\s\u00a0\u202f]/g, "");
assert.equal(compact(elements.saving.textContent), "12000000₽");
assert.equal(compact(elements["current-loss"].textContent), "48000000₽");
assert.equal(compact(elements["target-loss"].textContent), "36000000₽");
setInputs(1000, 300000, 12, 16);
elements["loss-form"].handlers.input();
assert.match(elements["saving-label"].textContent, /увеличение/);
assert.equal(compact(elements["people-difference"].textContent), "−40чел.");
setInputs(NaN, 300000, 16, 12);
elements["loss-form"].handlers.input();
assert.equal(elements["calc-error"].hidden, false);
assert.equal(elements.saving.textContent, "—");
modelButtons[1].handlers.click();
assert.equal(elements["model-fp"].textContent, "7");
assert.equal(modelButtons[1].attributes["aria-pressed"], "true");
assert.equal(modelButtons[0].attributes["aria-pressed"], "false");
console.log("Dashboard calculator and model switch: OK");
