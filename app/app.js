"use strict";

const modelData = {
  logistic: {
    tag: "МОДЕЛЬ 01", name: "Логистическая регрессия",
    description: "Находит больше случаев Yes, но чаще ошибочно отмечает записи No.",
    found: "30", precision: "36,6", fp: "52"
  },
  forest: {
    tag: "МОДЕЛЬ 02", name: "Случайный лес",
    description: "Реже ошибочно отмечает записи No, но пропускает больше случаев Yes.",
    found: "9", precision: "56,3", fp: "7"
  }
};

document.querySelectorAll("[data-model]").forEach((button) => {
  button.addEventListener("click", () => {
    const model = modelData[button.dataset.model];
    document.querySelectorAll("[data-model]").forEach((item) => {
      const active = item === button;
      item.classList.toggle("selected", active);
      item.setAttribute("aria-pressed", String(active));
    });
    document.getElementById("model-tag").textContent = model.tag;
    document.getElementById("model-name").textContent = model.name;
    document.getElementById("model-description").textContent = model.description;
    document.getElementById("model-found").innerHTML = model.found + " <small>/ 47</small>";
    document.getElementById("model-precision").innerHTML = model.precision + "<small>%</small>";
    document.getElementById("model-fp").textContent = model.fp;
  });
});

const form = document.getElementById("loss-form");
const error = document.getElementById("calc-error");
const inputIds = ["employees", "replacement", "current-rate", "target-rate"];
const rubles = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
const people = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 });

function updateCalculator() {
  const inputs = inputIds.map((id) => document.getElementById(id));
  const [employees, replacement, currentRate, targetRate] = inputs.map((input) => input.valueAsNumber);
  const invalid = inputs.some((input) => !input.validity.valid || !Number.isFinite(input.valueAsNumber));
  if (invalid) {
    error.hidden = false;
    error.textContent = "Проверьте значения: численность — целое число от 1, стоимость — от 0, текучесть — от 0 до 100%.";
    ["saving", "current-loss", "target-loss", "people-difference"].forEach((id) => {
      document.getElementById(id).textContent = "—";
    });
    document.getElementById("saving-label").textContent = "результат появится после заполнения полей";
    return;
  }
  error.hidden = true;
  const currentLoss = employees * (currentRate / 100) * replacement;
  const targetLoss = employees * (targetRate / 100) * replacement;
  const difference = currentLoss - targetLoss;
  const peopleDifference = employees * (currentRate - targetRate) / 100;
  document.getElementById("saving").textContent = rubles.format(Math.abs(difference)) + " ₽";
  document.getElementById("saving-label").textContent =
    difference > 0 ? "возможное снижение расходов в год" :
    difference < 0 ? "возможное увеличение расходов в год" : "разница расходов в год";
  document.getElementById("current-loss").textContent = rubles.format(currentLoss) + " ₽";
  document.getElementById("target-loss").textContent = rubles.format(targetLoss) + " ₽";
  const sign = peopleDifference < 0 ? "−" : "";
  document.getElementById("people-difference").textContent = sign + people.format(Math.abs(peopleDifference)) + " чел.";
}

form.addEventListener("input", updateCalculator);
form.addEventListener("submit", (event) => event.preventDefault());
form.addEventListener("reset", () => requestAnimationFrame(updateCalculator));
updateCalculator();
