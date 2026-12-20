// Spend Tracker front-end behaviour (drawers, dialogs, toasts, form helpers) lives here.
// No inline scripts are allowed by the CSP (ADR-006), so every behaviour is added to this file.
"use strict";

// Currency and date format: choosing a currency suggests its date format, until the person has
// chosen a date format by hand. The hooks are generic so Settings can reuse them:
//   [data-currency-select]     the currency <select>; each <option> has data-date-format
//   [data-date-format-select]  the date format <select>
//   [data-date-format-flag]    a hidden input that becomes "true" once the format is chosen by hand
document.addEventListener("change", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLSelectElement) || !target.form) {
    return;
  }
  const flag = target.form.querySelector("[data-date-format-flag]");
  if (target.matches("[data-date-format-select]")) {
    if (flag instanceof HTMLInputElement) {
      flag.value = "true";
    }
    return;
  }
  if (target.matches("[data-currency-select]")) {
    if (flag instanceof HTMLInputElement && flag.value === "true") {
      return;
    }
    const dateFormat = target.form.querySelector("[data-date-format-select]");
    const suggested = target.selectedOptions[0]?.dataset.dateFormat;
    if (dateFormat instanceof HTMLSelectElement && suggested) {
      dateFormat.value = suggested;
    }
  }
});

// Password hint: "At least 12 characters" turns into "16 characters (at least 12)" with a tick
// while the password is long enough. [data-password-input] is the field; [data-password-hint]
// the hint, holding [data-hint-icon] and [data-hint-text] and the data-default-text to restore.
const MIN_PASSWORD_LENGTH = 12;

document.addEventListener("input", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLInputElement) || !target.matches("[data-password-input]")) {
    return;
  }
  const hint = target.form?.querySelector("[data-password-hint]");
  const icon = hint?.querySelector("[data-hint-icon]");
  const text = hint?.querySelector("[data-hint-text]");
  if (!hint || !icon || !text) {
    return;
  }
  const valid = target.value.length >= MIN_PASSWORD_LENGTH;
  text.textContent = valid
    ? `${target.value.length} characters (at least ${MIN_PASSWORD_LENGTH})`
    : (hint.getAttribute("data-default-text") ?? "");
  icon.classList.toggle("hidden", !valid);
  hint.classList.toggle("text-ui-positive", valid);
  hint.classList.toggle("text-ui-muted", !valid);
});
