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

// Filters: a <select data-autosubmit> submits its form as soon as it changes. Without JavaScript
// the form still works through its (visually hidden) Search button.
document.addEventListener("change", (event) => {
  const target = event.target;
  if (target instanceof HTMLSelectElement && target.matches("[data-autosubmit]")) {
    target.form?.requestSubmit();
  }
});

// Statement upload (Import page). The form works without JavaScript: the file input is submitted
// as it stands. With it, the chosen files are listed with their sizes and can be removed one by
// one, PDFs can be dropped on the zone, and submitting shows a "Reading N statements…" state.
//   [data-upload-form]   the form          [data-file-input]    the <input type="file" multiple>
//   [data-drop-zone]     the drop target   [data-file-list]      where the chosen files are listed
//   [data-file-count]    "N files selected" [data-submit-button] the Read statements button
//   [data-upload-actions] the count and button row, shown once a file is chosen
function uploadParts(form) {
  return {
    actions: form.querySelector("[data-upload-actions]"),
    input: form.querySelector("[data-file-input]"),
    list: form.querySelector("[data-file-list]"),
    count: form.querySelector("[data-file-count]"),
    button: form.querySelector("[data-submit-button]"),
    zone: form.querySelector("[data-drop-zone]"),
  };
}

function fileSize(bytes) {
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function plural(count, one, many) {
  return count === 1 ? one : many;
}

function fileRow(file, index) {
  const row = document.createElement("li");
  row.className = "flex items-center gap-3 rounded-md border border-ui-border px-4 py-3";
  const badge = document.createElement("span");
  badge.className =
    "grid size-8 shrink-0 place-items-center rounded-sm bg-ui-danger-soft text-[10px] font-bold text-ui-danger";
  badge.textContent = "PDF";
  const name = document.createElement("span");
  name.className = "min-w-0 flex-1 truncate font-medium";
  name.textContent = file.name;
  const size = document.createElement("span");
  size.className = "shrink-0 text-sm text-ui-subtle";
  size.textContent = fileSize(file.size);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className =
    "grid size-11 shrink-0 cursor-pointer place-items-center rounded-md text-ui-subtle hover:bg-ui-surface-muted hover:text-ui-text md:size-8";
  remove.dataset.removeFile = String(index);
  remove.setAttribute("aria-label", `Remove ${file.name}`);
  remove.textContent = "\u2715";
  row.append(badge, name, size, remove);
  return row;
}

function renderUpload(form) {
  const { input, list, count, button, actions } = uploadParts(form);
  if (!(input instanceof HTMLInputElement) || !list || !count || !button) {
    return;
  }
  const files = Array.from(input.files ?? []);
  if (actions instanceof HTMLElement) {
    actions.hidden = files.length === 0;
  }
  list.replaceChildren(...files.map(fileRow));
  count.textContent = files.length
    ? `${files.length} ${plural(files.length, "file", "files")} selected`
    : "No files selected";
  button.disabled = files.length === 0;
}

function setFiles(form, files) {
  const { input } = uploadParts(form);
  if (!(input instanceof HTMLInputElement)) {
    return;
  }
  const chosen = new DataTransfer();
  files.forEach((file) => chosen.items.add(file));
  input.files = chosen.files;
  renderUpload(form);
}

function resetReading(form) {
  const { button, zone } = uploadParts(form);
  if (button instanceof HTMLButtonElement && button.dataset.label) {
    button.textContent = button.dataset.label;
  }
  zone?.removeAttribute("aria-disabled");
  zone?.classList.remove("pointer-events-none", "opacity-60");
}

document.querySelectorAll("[data-upload-form]").forEach(renderUpload);

window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    document.querySelectorAll("[data-upload-form]").forEach((form) => {
      resetReading(form);
      renderUpload(form);
    });
  }
});

document.addEventListener("change", (event) => {
  const target = event.target;
  if (target instanceof HTMLInputElement && target.matches("[data-file-input]") && target.form) {
    renderUpload(target.form);
  }
});

document.addEventListener("click", (event) => {
  const target = event.target;
  const remove = target instanceof Element ? target.closest("[data-remove-file]") : null;
  const form = remove?.closest("[data-upload-form]");
  if (!(remove instanceof HTMLElement) || !(form instanceof HTMLFormElement)) {
    return;
  }
  const { input } = uploadParts(form);
  const index = Number(remove.dataset.removeFile);
  if (input instanceof HTMLInputElement) {
    setFiles(
      form,
      Array.from(input.files ?? []).filter((_, position) => position !== index),
    );
  }
});

document.addEventListener("dragover", (event) => {
  const zone = event.target instanceof Element ? event.target.closest("[data-drop-zone]") : null;
  if (zone) {
    event.preventDefault();
    zone.setAttribute("data-dragging", "");
  }
});

document.addEventListener("dragleave", (event) => {
  const zone = event.target instanceof Element ? event.target.closest("[data-drop-zone]") : null;
  zone?.removeAttribute("data-dragging");
});

document.addEventListener("drop", (event) => {
  const zone = event.target instanceof Element ? event.target.closest("[data-drop-zone]") : null;
  const form = zone?.closest("[data-upload-form]");
  if (!zone || !(form instanceof HTMLFormElement)) {
    return;
  }
  event.preventDefault();
  zone.removeAttribute("data-dragging");
  const { input } = uploadParts(form);
  if (!(input instanceof HTMLInputElement)) {
    return;
  }
  // Only PDFs are taken here; the server still checks what each file really is.
  const dropped = Array.from(event.dataTransfer?.files ?? []).filter(
    (file) => file.type === "application/pdf" || /\.pdf$/i.test(file.name),
  );
  setFiles(form, [...Array.from(input.files ?? []), ...dropped]);
});

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement) || !form.matches("[data-upload-form]")) {
    return;
  }
  const { input, button, zone } = uploadParts(form);
  const total = input instanceof HTMLInputElement ? (input.files?.length ?? 0) : 0;
  if (!(button instanceof HTMLButtonElement) || total === 0) {
    return;
  }
  button.dataset.label = button.dataset.label ?? button.textContent ?? "";
  button.disabled = true;
  const spinner = document.createElement("span");
  spinner.className = "loading loading-spinner loading-sm";
  button.replaceChildren(
    spinner,
    document.createTextNode(`Reading ${total} ${plural(total, "statement", "statements")}…`),
  );
  zone?.setAttribute("aria-disabled", "true");
  zone?.classList.add("pointer-events-none", "opacity-60");
});

// Drawers (transaction edit). A page holds an empty <div id="drawer">; a link with data-drawer-open
// loads the drawer into it with HTMX. Without JavaScript the same link opens a plain page.
//   [data-drawer]          the dialog the server rendered     [data-drawer-close]  close (a link)
//   [data-drawer-open]     the control that opened it: it gets focus back when the drawer closes
// Closing empties #drawer, so nothing is left behind and the page underneath never reloads.
let drawerOpener = null;

function drawerRoot() {
  return document.getElementById("drawer");
}

function openDrawerElement() {
  return drawerRoot()?.querySelector("[data-drawer]") ?? null;
}

function closeDrawer() {
  const root = drawerRoot();
  if (!root || !openDrawerElement()) {
    return;
  }
  root.replaceChildren();
  if (drawerOpener instanceof HTMLElement && drawerOpener.isConnected) {
    drawerOpener.focus();
  }
  drawerOpener = null;
}

document.addEventListener("htmx:beforeRequest", (event) => {
  const source = event.detail?.elt;
  if (source instanceof Element && source.matches("[data-drawer-open]")) {
    drawerOpener = source;
  }
});

document.addEventListener("click", (event) => {
  const target = event.target;
  const close = target instanceof Element ? target.closest("[data-drawer-close]") : null;
  if (close && close.closest("#drawer")) {
    event.preventDefault();
    closeDrawer();
  }
});

function focusable(container) {
  return Array.from(
    container.querySelectorAll(
      "a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select:not([disabled]), textarea:not([disabled])",
    ),
  ).filter((element) => element instanceof HTMLElement && element.offsetParent !== null);
}

document.addEventListener("keydown", (event) => {
  // A modal dialog above the drawer owns Escape and Tab: the browser closes it and traps focus.
  if (document.querySelector("dialog[data-modal][open]")) {
    return;
  }
  const dialog = openDrawerElement();
  if (!dialog) {
    return;
  }
  if (event.key === "Escape") {
    event.preventDefault();
    closeDrawer();
    return;
  }
  if (event.key === "Tab") {
    const items = focusable(dialog);
    if (items.length === 0) {
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
});

// Confirmation dialogs (delete a category, delete a rule). A page holds an empty <div id="dialog">;
// a link with data-dialog-open loads a native <dialog data-modal> into it with HTMX, and it is then
// opened with showModal(), so the browser gives Escape, the focus trap and the backdrop. Without
// JavaScript the same link opens a plain page.
//   [data-modal]         the <dialog> the server rendered
//   [data-dialog-open]   the control that opened it: it gets focus back when the dialog closes
//   [data-dialog-close]  Cancel and the close button (links): they close it instead of navigating
//   [data-dialog-submit] a form in it that posts with HTMX: the dialog closes once it has worked
// The opener may also be a form (Review's Delete): focus then goes back to its button.
// However it closes (Escape, Cancel, the backdrop), #dialog is emptied and the opener is focused.
let dialogOpener = null;

document.addEventListener("htmx:beforeRequest", (event) => {
  const source = event.detail?.elt;
  if (source instanceof Element && source.matches("[data-dialog-open]")) {
    dialogOpener =
      source instanceof HTMLFormElement ? source.querySelector("button[type=submit]") : source;
  }
});

document.addEventListener("htmx:afterRequest", (event) => {
  const source = event.detail?.elt;
  if (!(source instanceof Element) || !source.matches("[data-dialog-submit]")) {
    return;
  }
  // On a 404 too, or the "no longer exists" toast would sit behind the backdrop.
  if (event.detail.successful || event.detail.xhr?.status === 404) {
    source.closest("dialog[data-modal]")?.close();
  }
});

document.addEventListener("htmx:afterSettle", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) {
    return;
  }
  // A question that arrives inside the drawer (the merchant rename) is opened in place too.
  const container = target.id === "dialog" ? target : target.id === "drawer" ? target : null;
  const modal = container?.querySelector("dialog[data-modal]");
  if (modal instanceof HTMLDialogElement && !modal.open) {
    modal.showModal();
  }
});

document.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) {
    return;
  }
  const modal = target.closest("dialog[data-modal]");
  if (!(modal instanceof HTMLDialogElement)) {
    return;
  }
  // A click on the backdrop lands on the <dialog> itself; its content fills the rest of the box.
  if (target === modal || target.closest("[data-dialog-close]")) {
    event.preventDefault();
    modal.close();
  }
});

// The close event does not bubble, so it is caught on the way down.
document.addEventListener(
  "close",
  (event) => {
    const modal = event.target;
    if (!(modal instanceof HTMLDialogElement) || !modal.matches("[data-modal]")) {
      return;
    }
    if (modal.closest("#drawer")) {
      // A question inside the drawer (rename): only the question goes; the form stays, and focus
      // returns to the Merchant field it was about.
      const field = modal.closest("form")?.querySelector("#merchant");
      modal.remove();
      if (field instanceof HTMLElement) {
        field.focus();
      }
      return;
    }
    document.getElementById("dialog")?.replaceChildren();
    if (dialogOpener instanceof HTMLElement && dialogOpener.isConnected) {
      dialogOpener.focus();
    }
    dialogOpener = null;
  },
  true,
);

// Reordering categories by drag and drop. Dragging a row moves it in the list as you go; dropping
// it sends the new order (one hidden category_id per row) in the page's reorder form, and the
// server redirects back. Other is last and cannot be dragged or passed. Touch and keyboard users
// have the Move up / Move down buttons, which are plain forms.
//   [data-reorder-list]  the <ul>; its <li draggable="true"> rows can be moved (data-category-id)
//   [data-reorder-form]  the form that carries the order and the CSRF token
let dragged = null;
let draggedHome = null;
let dropped = false;

function reorderRow(element) {
  const row = element instanceof Element ? element.closest("[data-reorder-list] > li") : null;
  return row instanceof HTMLElement ? row : null;
}

document.addEventListener("dragstart", (event) => {
  const row = reorderRow(event.target);
  if (!row || row.getAttribute("draggable") !== "true") {
    return;
  }
  dragged = row;
  draggedHome = row.nextElementSibling;
  dropped = false;
  event.dataTransfer?.setData("text/plain", row.dataset.categoryId ?? "");
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
  }
  row.setAttribute("data-dragging", "");
});

document.addEventListener("dragover", (event) => {
  if (!dragged) {
    return;
  }
  const over = reorderRow(event.target);
  if (!over || over.parentElement !== dragged.parentElement) {
    return;
  }
  event.preventDefault();
  if (over === dragged) {
    return;
  }
  const list = dragged.parentElement;
  let before = over;
  if (over.getAttribute("draggable") === "true") {
    const box = over.getBoundingClientRect();
    before = event.clientY > box.top + box.height / 2 ? over.nextElementSibling : over;
  }
  // Rows that cannot be dragged (Other) stay last: nothing is ever dropped below them.
  if (before !== dragged && dragged.nextElementSibling !== before) {
    list?.insertBefore(dragged, before);
  }
});

document.addEventListener("drop", (event) => {
  if (!dragged) {
    return;
  }
  const list = dragged.parentElement;
  const form = document.querySelector("[data-reorder-form]");
  if (!list || !(form instanceof HTMLFormElement) || !reorderRow(event.target)) {
    return;
  }
  event.preventDefault();
  dropped = true;
  form.querySelectorAll("input[name=category_id]").forEach((input) => input.remove());
  list.querySelectorAll(":scope > li[data-category-id]").forEach((row) => {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = "category_id";
    input.value = row instanceof HTMLElement ? (row.dataset.categoryId ?? "") : "";
    form.append(input);
  });
  form.requestSubmit();
});

document.addEventListener("dragend", () => {
  if (!dragged) {
    return;
  }
  dragged.removeAttribute("data-dragging");
  if (!dropped) {
    // Dropped outside the list or cancelled with Escape: put the row back where it was.
    dragged.parentElement?.insertBefore(dragged, draggedHome);
  }
  dragged = null;
  draggedHome = null;
});

// The edit form: the category picker's dot follows the choice, and once the category differs from
// the saved one the form shows "Was: <old>" and the rule offer. Without JavaScript the offer is
// always shown (the server ignores it while the category is unchanged).
//   [data-category-select]  the <select> (data-original-value / data-original-name)
//   [data-category-dot]     its colour dot      [data-category-was]  the "Was: ..." line
//   [data-rule-offer]       the rule panel      [data-offer-category]  the category named in it
function syncEditForm(form) {
  const select = form.querySelector("[data-category-select]");
  if (!(select instanceof HTMLSelectElement)) {
    return;
  }
  const option = select.selectedOptions[0];
  const dot = form.querySelector("[data-category-dot]");
  if (dot) {
    // The dot may start without a colour (a group of mixed categories) and lose it again.
    dot.classList.remove(...[...dot.classList].filter((name) => /^cat-\d+$/.test(name)));
    if (option?.dataset.colour) {
      dot.classList.add(`cat-${option.dataset.colour}`);
    }
  }
  const changed = select.value !== select.dataset.originalValue;
  const was = form.querySelector("[data-category-was]");
  if (was instanceof HTMLElement) {
    was.hidden = !changed;
  }
  const offer = form.querySelector("[data-rule-offer]");
  if (offer instanceof HTMLElement) {
    offer.hidden = !changed;
    const name = offer.querySelector("[data-offer-category]");
    if (name && option) {
      name.textContent = option.textContent;
    }
  }
}

function initEditForms(root) {
  root.querySelectorAll("[data-edit-form]").forEach(syncEditForm);
  if (root.querySelector("dialog[data-modal]")) {
    return; // a question is about to open: it takes the focus
  }
  const dialog = root.querySelector("[data-drawer]");
  const select = dialog?.querySelector("[data-category-select]");
  if (select instanceof HTMLElement) {
    select.focus();
  }
}

document.addEventListener("change", (event) => {
  const target = event.target;
  if (target instanceof HTMLSelectElement && target.matches("[data-category-select]") && target.form) {
    syncEditForm(target.form);
  }
});

document.addEventListener("htmx:afterSettle", (event) => {
  const target = event.target;
  if (target instanceof Element) {
    initEditForms(target);
  }
});

document.querySelectorAll("[data-edit-form]").forEach(syncEditForm);

// Toasts. Messages are appended to <div id="toasts"> (the server adds "Marked reviewed" there; the
// script adds errors). Each [data-toast] fades out and goes after 8 seconds. Pressing Undo inside a
// toast stops its timer: the page is about to reload.
//   [data-toast]       one toast            [data-toast-undo]  its Undo button
const TOAST_SECONDS = 8;
const toastTimers = new WeakMap();

function dismissToast(toast) {
  const timer = toastTimers.get(toast);
  if (timer !== undefined) {
    window.clearTimeout(timer);
    toastTimers.delete(toast);
  }
  toast.classList.add("opacity-0", "transition-opacity", "duration-300");
  window.setTimeout(() => toast.remove(), 300);
}

function watchToast(toast) {
  if (!(toast instanceof HTMLElement) || !toast.matches("[data-toast]") || toastTimers.has(toast)) {
    return;
  }
  toastTimers.set(
    toast,
    window.setTimeout(() => dismissToast(toast), TOAST_SECONDS * 1000),
  );
}

const toastRegion = document.getElementById("toasts");
if (toastRegion) {
  toastRegion.querySelectorAll("[data-toast]").forEach(watchToast); // the server rendered these
  new MutationObserver((records) => {
    records.forEach((record) => record.addedNodes.forEach(watchToast));
  }).observe(toastRegion, { childList: true });
}

document.addEventListener("click", (event) => {
  const target = event.target;
  const undo = target instanceof Element ? target.closest("[data-toast-undo]") : null;
  const toast = undo?.closest("[data-toast]");
  if (toast instanceof HTMLElement) {
    const timer = toastTimers.get(toast);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      toastTimers.delete(toast);
    }
  }
});

function showErrorToast(message) {
  const region = document.getElementById("toasts");
  if (!region) {
    return;
  }
  const toast = document.createElement("div");
  toast.setAttribute("data-toast", "");
  toast.setAttribute("data-testid", "toast-error");
  toast.className =
    "flex items-center gap-3 rounded-lg bg-ui-danger-soft px-4 py-3 text-sm text-ui-danger";
  const text = document.createElement("p");
  text.className = "min-w-0 flex-1 break-words font-semibold";
  text.textContent = message;
  toast.append(text);
  region.append(toast);
}

// A request for something that is gone (a card reviewed in another tab, a deleted transaction).
document.addEventListener("htmx:responseError", (event) => {
  if (event.detail?.xhr?.status === 404) {
    showErrorToast("That item no longer exists. Reload the page.");
  }
});

// A refused value (the budget field: "Enter an amount greater than zero") comes back as a 400 whose
// body is the form with its message. HTMX does not swap 4xx answers by default, so a form marked
// [data-swap-errors] asks for it: its 400 is swapped in like any answer and is not an error.
document.addEventListener("htmx:beforeSwap", (event) => {
  const source = event.detail?.elt;
  if (
    event.detail?.xhr?.status === 400 &&
    source instanceof Element &&
    source.closest("[data-swap-errors]")
  ) {
    event.detail.shouldSwap = true;
    event.detail.isError = false;
  }
});

// Review: the server tells the page how many payments still need review (an HX-Trigger header
// carrying {"review-changed": {"count": N}}). The nav badges and the "To review" tab follow it; at 0
// the badges go. Going from 0 up happens only after Undo, which reloads the page.
document.body.addEventListener("review-changed", (event) => {
  const count = Number(event.detail?.count);
  if (!Number.isFinite(count)) {
    return;
  }
  document.querySelectorAll("[data-testid=review-count]").forEach((badge) => {
    if (count > 0) {
      badge.textContent = String(count);
    } else {
      badge.remove();
    }
  });
  document.querySelectorAll("a[href='/review'][aria-label^='Review']").forEach((link) => {
    link.setAttribute("aria-label", count > 0 ? `Review, ${count} to review` : "Review");
  });
  document.querySelectorAll("[data-testid=to-review-count]").forEach((tab) => {
    tab.textContent = String(count);
  });
});

// Review: one list that loads more cards as the end comes near (ADR-012). All of it does nothing
// without [data-review].
//   #review-more        the next load        [data-load-link]    its "next" link (and near-end)
//   [data-load-error]   "Couldn't load more" with Try again, shown when a load fails
//   [data-card-key]     one merchant's card  [data-reload-note]  "Reload the page for the next..."
const reviewRoot = document.querySelector("[data-review]");
if (reviewRoot) {
  // Each link asks once, when it first comes within 600 px below the screen: htmx has no such
  // margin of its own. A failed load is retried only by the Try again button.
  const watched = new WeakSet();
  const nearEnd = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          nearEnd.unobserve(entry.target);
          window.htmx.trigger(entry.target, "near-end");
        }
      });
    },
    { rootMargin: "0px 0px 600px 0px" },
  );
  document.addEventListener("htmx:load", () => {
    reviewRoot.querySelectorAll("#review-more [data-load-link]").forEach((link) => {
      if (!watched.has(link)) {
        watched.add(link);
        nearEnd.observe(link);
      }
    });
  });

  const showLoadError = (event, failed) => {
    const source = event.detail?.elt;
    const more = source instanceof Element ? source.closest("#review-more") : null;
    const error = more?.querySelector("[data-load-error]");
    const link = more?.querySelector("[data-load-link]");
    if (error instanceof HTMLElement && link instanceof HTMLElement) {
      error.hidden = !failed;
      // The failure takes the link's place; while Try again loads, only the spinner shows.
      if (failed) {
        link.hidden = true;
      }
    }
  };
  ["htmx:sendError", "htmx:responseError", "htmx:timeout"].forEach((name) => {
    document.addEventListener(name, (event) => showLoadError(event, true));
  });
  document.addEventListener("htmx:beforeRequest", (event) => showLoadError(event, false));

  // After any change to the list: drop a card sent a second time (the one already on screen, with
  // what was typed, stays) and show the reload note only when nothing else would bring the rest.
  const tidyReview = () => {
    const seen = new Set();
    reviewRoot.querySelectorAll("[data-card-key]").forEach((card) => {
      const key = card.getAttribute("data-card-key");
      if (seen.has(key)) {
        card.remove();
      } else {
        seen.add(key);
      }
    });
    const note = reviewRoot.querySelector("[data-reload-note]");
    if (note instanceof HTMLElement) {
      const count = reviewRoot.querySelector("[data-testid=to-review-count]");
      const hidden = !(
        seen.size === 0 &&
        !reviewRoot.querySelector("#review-more") &&
        Number(count?.textContent) > 0
      );
      if (note.hidden !== hidden) {
        note.hidden = hidden;
      }
    }
  };
  new MutationObserver(tidyReview).observe(reviewRoot, { childList: true, subtree: true });

  // A save answers for every card it changed, loaded or not. htmx reports an out-of-band swap
  // with no target as a console error, so those for cards not on screen are dropped first.
  document.addEventListener("htmx:beforeSwap", (event) => {
    const response = event.detail?.serverResponse;
    if (typeof response !== "string" || !response.includes("hx-swap-oob")) {
      return;
    }
    const template = document.createElement("template");
    template.innerHTML = response;
    Array.from(template.content.children).forEach((element) => {
      if (!element.hasAttribute("hx-swap-oob") || !/^review-(card|group)-/.test(element.id)) {
        return;
      }
      const swap = element.getAttribute("hx-swap-oob") ?? "";
      const colon = swap.indexOf(":");
      const target = colon === -1 ? `#${element.id}` : swap.slice(colon + 1);
      if (!document.querySelector(target)) {
        element.remove();
      }
    });
    event.detail.serverResponse = template.innerHTML;
  });
}

// Dashboard bars: [data-percent="53"] gets that width. A style attribute would break the CSP, but
// setting the width through the DOM is allowed. Done on load and after HTMX swaps content in.
function applyPercentWidths(root) {
  root.querySelectorAll("[data-percent]").forEach((element) => {
    if (element instanceof HTMLElement) {
      element.style.width = `${Number(element.dataset.percent) || 0}%`;
    }
  });
}

applyPercentWidths(document);

document.addEventListener("htmx:afterSettle", (event) => {
  const target = event.target;
  if (target instanceof Element) {
    applyPercentWidths(target);
  }
});

// Phone lists: a card with [data-expandable] shows its first rows only; its [data-expand-toggle]
// button reveals the rest (the card then has data-expanded, which the markup's classes react to).
// The button holds [data-expand-label] and carries data-more / data-less, its two texts.
document.addEventListener("click", (event) => {
  const target = event.target;
  const button = target instanceof Element ? target.closest("[data-expand-toggle]") : null;
  const card = button?.closest("[data-expandable]");
  if (!(button instanceof HTMLElement) || !(card instanceof HTMLElement)) {
    return;
  }
  const expanded = card.toggleAttribute("data-expanded");
  button.setAttribute("aria-expanded", String(expanded));
  const label = button.querySelector("[data-expand-label]") ?? button;
  label.textContent = (expanded ? button.dataset.less : button.dataset.more) ?? "";
});

// Bulk selection on the Transactions list (ADR-013). The form posts the ticked rows without
// JavaScript; with it the bar shows only while something is ticked, the header box ticks the page,
// and "Select all N matching" adds a hidden all_matching field.
//   [data-bulk-form]    the form              [data-select-row]       one row's checkbox
//   [data-select-all]   the header checkbox   [data-select-all-label] its label
//   [data-bulk-bar]     the bar (data-total)  [data-bulk-count]       "3 selected"
//   [data-bulk-clear]   Clear                 [data-select-matching]  Select all N matching
function syncBulk(form) {
  const rows = Array.from(form.querySelectorAll("[data-select-row]"));
  const ticked = rows.filter((box) => box.checked).length;
  const all = rows.length > 0 && ticked === rows.length;
  const matching = form.querySelector("input[name=all_matching]") !== null;
  const header = form.querySelector("[data-select-all]");
  if (header instanceof HTMLInputElement) {
    header.checked = all;
    header.indeterminate = ticked > 0 && !all;
  }
  const bar = form.querySelector("[data-bulk-bar]");
  if (!(bar instanceof HTMLElement)) {
    return;
  }
  bar.hidden = ticked === 0;
  const count = bar.querySelector("[data-bulk-count]");
  if (count) {
    const selected = matching ? Number(bar.dataset.total) : ticked;
    count.textContent = `${selected.toLocaleString("en-US")} selected`;
  }
  const selectMatching = bar.querySelector("[data-select-matching]");
  if (selectMatching instanceof HTMLElement) {
    selectMatching.hidden = !all || matching;
  }
}

function dropAllMatching(form) {
  form.querySelector("input[name=all_matching]")?.remove();
}

function tickAll(form, checked) {
  form.querySelectorAll("[data-select-row]").forEach((box) => {
    box.checked = checked;
  });
  dropAllMatching(form);
  syncBulk(form);
}

document.addEventListener("change", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLInputElement)) {
    return;
  }
  const form = target.closest("[data-bulk-form]");
  if (!form) {
    return;
  }
  if (target.matches("[data-select-all]")) {
    tickAll(form, target.checked);
  } else if (target.matches("[data-select-row]")) {
    dropAllMatching(form);
    syncBulk(form);
  }
});

document.addEventListener("click", (event) => {
  const target = event.target;
  const button = target instanceof Element ? target.closest("button") : null;
  const form = button?.closest("[data-bulk-form]");
  if (!button || !form) {
    return;
  }
  if (button.matches("[data-select-matching]")) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = "all_matching";
    input.value = "1";
    form.append(input);
    syncBulk(form);
  } else if (button.matches("[data-bulk-clear]")) {
    tickAll(form, false);
    form.querySelector("[data-select-all]")?.focus();
  }
});

function initBulk() {
  document.querySelectorAll("[data-bulk-form]").forEach((form) => {
    form
      .querySelectorAll(
        "[data-select-all-label], [data-select-all], [data-bulk-count], [data-bulk-clear]",
      )
      .forEach((element) => {
        element.hidden = false;
      });
    syncBulk(form);
  });
}

initBulk();

// Back and forward can restore the ticks after this script has run.
window.addEventListener("pageshow", initBulk);

// Password hint:"At least 12 characters" turns into "16 characters (at least 12)" with a tick
// while the password is long enough. [data-password-input] is the field and carries the minimum in
// data-min-length (the server's value); [data-password-hint] is the hint, holding [data-hint-icon]
// and [data-hint-text] and the data-default-text to restore. Characters are counted as code points,
// as the server counts them.
const FALLBACK_MIN_PASSWORD_LENGTH = 12;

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
  const minimum = Number(target.dataset.minLength) || FALLBACK_MIN_PASSWORD_LENGTH;
  const length = [...target.value].length;
  const valid = length >= minimum;
  text.textContent = valid
    ? `${length} characters (at least ${minimum})`
    : (hint.getAttribute("data-default-text") ?? "");
  icon.classList.toggle("hidden", !valid);
  hint.classList.toggle("text-ui-positive", valid);
  hint.classList.toggle("text-ui-muted", !valid);
});
