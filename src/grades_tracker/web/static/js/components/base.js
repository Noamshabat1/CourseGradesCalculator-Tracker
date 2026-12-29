/** Small pieces that every screen shares. */

import { html, useEffect, useRef } from "/vendor/preact-htm.js";
import { t } from "/js/i18n.js";

const ICONS = {
  plus: "M9 3.5v11M3.5 9h11",
  close: "M4.5 4.5l9 9M13.5 4.5l-9 9",
};

export function Icon({ name }) {
  return html`<svg class="icon-image" viewBox="0 0 18 18" aria-hidden="true">
    <path d=${ICONS[name]} fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" />
  </svg>`;
}

export function Button({ kind = "", icon, label, children, ...rest }) {
  return html`<button type="button" class="button ${kind}" aria-label=${label} title=${label} ...${rest}>
    ${icon && html`<${Icon} name=${icon} />`}${children}
  </button>`;
}

/** A labelled box. `numeric` brings up the number keys and lines the digits up. */
export function Input({ label, value, onChange, numeric, wrong, hideLabel, ...rest }) {
  return html`<label class="field">
    <span class=${hideLabel ? "only-for-readers" : "label"}>${label}</span>
    <input
      class="input ${numeric ? "numeric" : ""} ${wrong ? "wrong" : ""}"
      dir=${numeric ? "ltr" : value ? "auto" : undefined}
      inputmode=${numeric ? "decimal" : undefined}
      autocomplete="off"
      aria-invalid=${wrong ? "true" : undefined}
      value=${value ?? ""}
      onInput=${(event) => onChange(event.target.value)}
      ...${rest}
    />
  </label>`;
}

export function Select({ label, value, options, onChange, hideLabel, ...rest }) {
  return html`<label class="field">
    <span class=${hideLabel ? "only-for-readers" : "label"}>${label}</span>
    <select class="input" onChange=${(event) => onChange(event.target.value)} ...${rest}>
      ${options.map(
        ([key, text]) => html`<option value=${key} selected=${String(key) === String(value ?? "")}>
          ${text}
        </option>`,
      )}
    </select>
  </label>`;
}

export function Check({ label, checked, onChange }) {
  return html`<label class="check">
    <input type="checkbox" checked=${checked} onChange=${(event) => onChange(event.target.checked)} />
    <span>${label}</span>
  </label>`;
}

/** A button that opens the file window of the computer. */
export function FileButton({ accept, onFile, children }) {
  const choose = (event) => {
    const [file] = event.target.files;
    event.target.value = ""; // so that the same file can be chosen again
    if (file) onFile(file);
  };
  return html`<label class="button">
    ${children}
    <input class="only-for-readers" type="file" accept=${accept} onChange=${choose} />
  </label>`;
}

export function Meter({ value, of, label }) {
  const share = of > 0 ? Math.min(value / of, 1) : 0;
  return html`<div class="meter" role="img" aria-label=${label}>
    <span ref=${(bar) => bar && (bar.style.width = `${share * 100}%`)}></span>
  </div>`;
}

export function Block({ title, aside, children }) {
  return html`<section class="block">
    ${title && html`<div class="block-head"><h2>${title}</h2>${aside}</div>`} ${children}
  </section>`;
}

/** A panel or window over the page. Escape and a click outside both ask to close it. */
export function Sheet({ kind, title, onClose, footer, children }) {
  const dialog = useRef();
  useEffect(() => dialog.current.showModal(), []);
  return html`<dialog
    ref=${dialog}
    class=${kind}
    aria-label=${title}
    onCancel=${(event) => {
      event.preventDefault();
      onClose();
    }}
    onMouseDown=${(event) => event.target === dialog.current && onClose()}
  >
    <div class="sheet">
      <div class="sheet-head">
        <h2>${title}</h2>
        <${Button} kind="plain icon" icon="close" label=${t("close")} onClick=${onClose} />
      </div>
      <div class="sheet-body">${children}</div>
      <div class="sheet-foot">${footer}</div>
    </div>
  </dialog>`;
}
