// Shows one source passage at a time: beside the claims on a wide screen, under the claim on a narrow one.
const reader = document.getElementById("reader");
const wide = window.matchMedia("(min-width: 62.01rem)");
const buttons = [...document.querySelectorAll(".claim > button")];
let current = null;

function passageOf(button) {
  return document.getElementById(button.getAttribute("aria-controls"));
}

function close() {
  if (!current) return;
  const passage = passageOf(current);
  passage.hidden = true;
  current.parentElement.append(passage);
  current.setAttribute("aria-expanded", "false");
  current = null;
}

function open(button) {
  close();
  current = button;
  const passage = passageOf(button);
  (wide.matches ? reader : button.parentElement).append(passage);
  passage.hidden = false;
  button.setAttribute("aria-expanded", "true");
  // Bring the highlighted words into view inside the sheet, without moving the page.
  const mark = passage.querySelector("mark");
  if (wide.matches && mark) {
    const bottom = Math.min(passage.getBoundingClientRect().bottom, window.innerHeight);
    const below = mark.getBoundingClientRect().bottom - bottom;
    passage.scrollTop = below > -40 ? below + 120 : 0;
  }
}

for (const button of buttons) {
  button.addEventListener("click", () => {
    if (button === current && !wide.matches) close();
    else open(button);
  });
}
if (buttons.length && wide.matches) open(buttons[0]);
wide.addEventListener("change", () => { if (current) open(current); });

// Asking
const form = document.querySelector(".ask");
const box = document.getElementById("question");

function fit() {
  box.parentElement.dataset.text = box.value;
}
box.addEventListener("input", fit);
fit();

box.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});
for (const example of document.querySelectorAll("[data-question]")) {
  example.addEventListener("click", () => {
    box.value = example.dataset.question;
    fit();
    box.focus();
  });
}
form.addEventListener("submit", () => {
  form.querySelector("button").disabled = true;
  form.querySelector(".hint").hidden = true;
  form.querySelector(".working").hidden = false;
});
window.addEventListener("pageshow", () => {
  form.querySelector("button").disabled = false;
  form.querySelector(".hint").hidden = false;
  form.querySelector(".working").hidden = true;
});
// The smaller buttons ("Search the web again") also cost money, so they work once per click.
for (const small of document.querySelectorAll(".again")) {
  small.addEventListener("submit", () => {
    const button = small.querySelector("button");
    setTimeout(() => { button.disabled = true; button.textContent = "Working, please wait"; });
  });
}
