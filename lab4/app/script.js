"use strict";
const $ = id => document.getElementById(id);
const sections = ["setup", "review", "quiz", "results"];
let generated = [], questions = [], choices = [], current = 0;

function show(section) {
  sections.forEach(id => { $(id).hidden = id !== section; });
  window.scrollTo({top: 0});
}

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== null && text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

function normal(value) { return value.trim().replace(/\s+/g, " ").toLocaleLowerCase("uk"); }

function factsFrom(text) {
  return text.split(/\n+|(?<=[.!?])\s+/u).map(x => x.trim()).filter(x => x.length >= 10);
}

function status(message, error = false) {
  $("status").hidden = false;
  $("status").textContent = message;
  $("status").className = error ? "error" : "";
}

$("notes").addEventListener("input", () => {
  $("char-count").textContent = $("notes").value.length + " / 2000";
});
$("example").addEventListener("click", () => {
  $("notes").value = [
    "У Python тип int використовується для цілих чисел.",
    "HTML-тег h1 позначає заголовок першого рівня.",
    "Метод HTTP GET використовується для отримання ресурсів.",
    "Команда git commit зберігає підготовлені зміни в репозиторії.",
    "Оперативна пам'ять RAM зберігає дані під час роботи програм."
  ].join("\n");
  $("notes").dispatchEvent(new Event("input"));
});

$("generate-form").addEventListener("submit", async event => {
  event.preventDefault();
  const facts = factsFrom($("notes").value);
  const count = Number($("count").value);
  if (facts.length < count) {
    status("Додай щонайменше " + count + " окремих змістовних фактів.", true);
    return;
  }
  if (facts.slice(0, count).some(x => x.length > 500)) {
    status("Кожен факт має бути не довшим за 500 символів.", true);
    return;
  }
  const fields = $("generate-form").querySelectorAll("button,input,select,textarea");
  fields.forEach(x => x.disabled = true);
  generated = [];
  const errors = [];
  try {
    for (let i = 0; i < count; i++) {
      status("Генерація питання " + (i + 1) + " з " + count + "…");
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 195000);
      try {
        const response = await fetch("/api/question", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({source: facts[i], difficulty: $("difficulty").value}),
          signal: controller.signal
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Помилка моделі.");
        if (generated.some(q => normal(q.question) === normal(data.question))) {
          throw new Error("Модель повторила попереднє питання.");
        }
        generated.push(data);
      } catch (e) {
        errors.push("Факт " + (i + 1) + ": " + (e.name === "AbortError" ? "Перевищено час очікування." : e.message));
        if (/Не вдалося підключитися|HTTP 404/.test(e.message)) break;
      } finally { clearTimeout(timer); }
    }
    if (generated.length) {
      renderReview(errors, count);
      show("review");
    } else {
      status("Не вдалося створити тест. " + errors.join(" "), true);
    }
  } finally {
    fields.forEach(x => x.disabled = false);
  }
});

function editField(label, value, callback, textarea = false) {
  const wrap = node("div"), lab = node("label", label);
  const input = node(textarea ? "textarea" : "input");
  input.value = value;
  input.maxLength = textarea ? 240 : 150;
  if (textarea) input.rows = 2;
  input.addEventListener("input", () => callback(input.value));
  lab.append(input); wrap.append(lab);
  return wrap;
}

function renderReview(errors, count) {
  $("review-error").hidden = true;
  $("review-status").textContent = "Згенеровано " + generated.length + " з " + count + " запитаних питань." +
    (errors.length ? " " + errors.join(" ") : "");
  $("review-status").className = errors.length ? "error" : "";
  const list = $("review-questions");
  list.replaceChildren();
  generated.forEach((q, i) => {
    const card = node("article", null, "panel");
    card.append(node("p", "Питання " + (i + 1), "tag"),
      node("p", "Джерело: " + q.source, "source"),
      editField("Текст питання", q.question, value => q.question = value, true));
    const options = node("div", null, "review-options");
    options.append(editField("Правильна відповідь", q.answer, value => q.answer = value));
    q.distractors.forEach((value, j) => {
      options.append(editField("Неправильний варіант " + (j + 1), value, text => q.distractors[j] = text));
    });
    card.append(options);
    list.append(card);
  });
}

function shuffled(items) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function startQuiz() {
  for (const q of generated) {
    const all = [q.answer, ...q.distractors].map(normal);
    if (!q.question.trim() || !q.question.trim().endsWith("?") || all.some(s => !s) || new Set(all).size !== 4) {
      $("review-error").textContent = "Перевір формулювання та переконайся, що всі чотири варіанти різні й заповнені.";
      $("review-error").hidden = false;
      return;
    }
  }
  questions = generated.map(q => ({
    text: q.question.trim(), source: q.source, answer: q.answer.trim(),
    options: shuffled([q.answer, ...q.distractors].map(x => x.trim()))
  }));
  choices = Array(questions.length).fill(null);
  current = 0;
  show("quiz");
  renderQuestion();
}

function renderQuestion() {
  const q = questions[current];
  $("progress-label").textContent = "Питання " + (current + 1) + " з " + questions.length;
  $("answered-label").textContent = "Відповідей: " + choices.filter(x => x !== null).length;
  $("quiz-progress").max = questions.length;
  $("quiz-progress").value = choices.filter(x => x !== null).length;
  $("quiz-question").textContent = q.text;
  $("quiz-options").replaceChildren();
  q.options.forEach((option, i) => {
    const btn = node("button", String.fromCharCode(65 + i) + ". " + option, "option");
    btn.type = "button";
    btn.classList.toggle("selected", choices[current] === i);
    btn.setAttribute("aria-pressed", String(choices[current] === i));
    btn.addEventListener("click", () => { choices[current] = i; renderQuestion(); });
    $("quiz-options").append(btn);
  });
  $("quiz-prev").disabled = current === 0;
  $("quiz-next").disabled = choices[current] === null;
  $("quiz-next").textContent = current === questions.length - 1 ? "Завершити тест" : "Далі";
}

function finishQuiz() {
  let score = 0;
  $("result-list").replaceChildren();
  questions.forEach((q, i) => {
    const selected = q.options[choices[i]];
    const correct = selected === q.answer;
    if (correct) score++;
    const card = node("article", null, "panel");
    card.append(node("p", (i + 1) + ". " + q.text, "result-question"),
      node("p", correct ? "Правильно" : "Неправильно", correct ? "correct" : "incorrect"),
      node("p", "Твоя відповідь: " + (selected || "—")),
      node("p", "Правильна відповідь: " + q.answer),
      node("p", "Джерело: " + q.source, "source"));
    $("result-list").append(card);
  });
  $("score-value").textContent = score + " / " + questions.length;
  $("score-detail").textContent = "Правильних відповідей: " + Math.round(100 * score / questions.length) + "%";
  show("results");
}

$("start-quiz").addEventListener("click", startQuiz);
$("retry-quiz").addEventListener("click", startQuiz);
$("back-to-setup").addEventListener("click", () => show("setup"));
$("new-quiz").addEventListener("click", () => show("setup"));
$("quiz-prev").addEventListener("click", () => { if (current > 0) { current--; renderQuestion(); } });
$("quiz-next").addEventListener("click", () => {
  if (choices[current] === null) return;
  if (current + 1 < questions.length) { current++; renderQuestion(); }
  else finishQuiz();
});
