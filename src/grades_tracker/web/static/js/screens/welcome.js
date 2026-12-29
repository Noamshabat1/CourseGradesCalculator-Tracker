import { html } from "/vendor/preact-htm.js";
import { api } from "/js/api.js";
import { Button } from "/js/components/base.js";
import { LANGUAGES, t } from "/js/i18n.js";

export function Welcome({ app }) {
  const current = app.state.preferences.language;
  const others = Object.entries(LANGUAGES).filter(([language]) => language !== current);
  return html`<div class="welcome">
    <h1>${t("welcome_title")}</h1>
    <p class="muted">${t("welcome_text")}</p>
    <div class="buttons">
      <${Button} kind="main" onClick=${app.openPaste}>${t("paste_table")}<//>
      <${Button} onClick=${app.addCourse}>${t("add_one_course")}<//>
      <${Button} onClick=${() => app.change(api.loadSample)}>${t("try_sample")}<//>
    </div>
    <p>
      ${others.map(
        ([language, { name }]) => html`<button
          type="button"
          class="link"
          lang=${language}
          onClick=${() => app.change(() => api.savePreferences({ language }))}
        >
          ${name}
        </button>`,
      )}
    </p>
  </div>`;
}
