import { html, useState } from "/vendor/preact-htm.js";
import { api, Problem } from "/js/api.js";
import { Button, Check, FileButton, Icon, Input, Select } from "/js/components/base.js";
import { LANGUAGES, problemText, t } from "/js/i18n.js";

const THEMES = ["system", "light", "dark"];
const REPEATED = ["last", "best", "all"];

export function Settings({ app }) {
  const areas = app.state.degree.categories.map(({ id }) => id).join();
  return html`
    <h1>${t("screen_settings")}</h1>
    <div class="settings">
      <${Look} app=${app} />
      <${DegreeForm} key=${areas} app=${app} />
      <${RulesForm} app=${app} />
      <${Data} app=${app} />
    </div>
  `;
}

const Section = ({ title, children }) => html`<section class="block setting">
  <h2>${title}</h2>
  <div class="setting-body">${children}</div>
</section>`;

function Look({ app }) {
  const { language, theme } = app.state.preferences;
  const save = (key) => (value) => app.change(() => api.savePreferences({ [key]: value }));
  return html`<${Section} title=${t("look")}>
    <div class="columns">
      <${Select} label=${t("language")} value=${language} onChange=${save("language")}
        options=${Object.entries(LANGUAGES).map(([key, { name }]) => [key, name])} />
      <${Select} label=${t("theme")} value=${theme} onChange=${save("theme")}
        options=${THEMES.map((name) => [name, t(`theme_${name}`)])} />
    </div>
  <//>`;
}

/** A form that is saved with one button, and says what is wrong beside it. */
function useForm(app, saved, request) {
  const [form, setForm] = useState(saved);
  const [problem, setProblem] = useState(null);
  const change = (values) => {
    setForm((current) => ({ ...current, ...values }));
    setProblem(null);
  };
  const save = async (pick) => {
    try {
      const next = await app.change(() => request(form), { throws: true });
      setForm(pick(next));
      app.say(t("saved"));
    } catch (failure) {
      setProblem(failure);
    }
  };
  const footer = (label, pick) => html`<div class="inline-field">
    <${Button} kind="main" disabled=${JSON.stringify(form) === JSON.stringify(saved)} onClick=${() => save(pick)}>${label}<//>
    <span class="problem" role="alert">${problem && problemText(problem)}</span>
  </div>`;
  const box = (key) => ({
    label: t(`field_${key}`),
    value: form[key],
    onChange: (value) => change({ [key]: value }),
    wrong: problem?.field === key,
  });
  return { form, change, footer, box, problem };
}

function DegreeForm({ app }) {
  const { form, change, footer, box, problem } = useForm(app, app.state.degree, api.saveDegree);
  const { categories } = form;
  const edit = (index, values) =>
    change({ categories: categories.map((item, i) => (i === index ? { ...item, ...values } : item)) });
  return html`<${Section} title=${t("degree")}>
    <${Input} ...${box("name")} label=${t("field_degree_name")} />
    <div class="columns">
      <${Input} ...${box("total_points")} numeric />
      <${Input} ...${box("target_average")} numeric />
    </div>
    <div class="form">
      <h3>${t("areas")}</h3>
      ${categories.map(
        (category, i) => html`<div class="category-row">
          <${Input} label=${t("field_category_name")} hideLabel=${i > 0} value=${category.name} onChange=${(name) => edit(i, { name })}
            wrong=${problem?.field === "category_name" && (!category.name.trim() || category.name === problem.details.value)} />
          <${Input} label=${t("field_required_points")} hideLabel=${i > 0} numeric value=${category.required_points} onChange=${(value) => edit(i, { required_points: value })} />
          <${Button} kind="plain icon" icon="close" label=${t("remove_category")} onClick=${() => change({ categories: categories.filter((_, k) => k !== i) })} />
        </div>`,
      )}
      <div><button type="button" class="button" onClick=${() => change({ categories: [...categories, { name: "", required_points: "" }] })}><${Icon} name="plus" />${t("add_category")}</button></div>
    </div>
    ${footer(t("save_degree"), (next) => next.degree)}
  <//>`;
}

function RulesForm({ app }) {
  const { presets, rules } = app.state;
  const { form, change, footer, box } = useForm(app, rules, api.saveRules);
  const same = (preset) => Object.entries(preset).every(([key, value]) => String(form[key]) === String(value));
  const chosen = Object.keys(presets).find((name) => same(presets[name])) ?? "custom";
  return html`<${Section} title=${t("rules")}>
    <${Select} label=${t("university")} value=${chosen}
      onChange=${(name) => presets[name] && change({ ...presets[name], preset: name })}
      options=${[...Object.keys(presets), "custom"].map((name) => [name, t(`preset_${name}`)])} />
    <div class="columns">
      <${Input} ...${box("pass_grade")} numeric />
      <${Input} ...${box("worded_fail_grade")} numeric />
    </div>
    <${Select} ...${box("repeated")} options=${REPEATED.map((name) => [name, t(`repeated_${name}`)])} />
    <${Check} label=${t("failed_counts")} checked=${form.failed_counts} onChange=${(value) => change({ failed_counts: value })} />
    <${Check} label=${t("whole_grades")} checked=${form.whole_grades} onChange=${(value) => change({ whole_grades: value })} />
    ${footer(t("save_rules"), (next) => next.rules)}
  <//>`;
}

function Data({ app }) {
  const [asking, setAsking] = useState(null); // the backup to restore, or "clear"
  const chooseBackup = async (file) => {
    try {
      const backup = JSON.parse(await file.text());
      if (app.state.courses.length) setAsking(backup);
      else restore(backup);
    } catch {
      app.say(problemText(new Problem({ code: "not_a_backup" })));
    }
  };
  const restore = async (backup) => {
    setAsking(null);
    const done = await app.change(() => api.restore(backup));
    if (done) app.say(t("restored", { count: done.courses.length }));
  };
  const clear = async () => {
    setAsking(null);
    if (await app.change(api.clear)) app.say(t("cleared"));
  };

  return html`<${Section} title=${t("your_data")}>
    <div>
      <p>${t("data_where")}</p>
      <p class="path"><bdi dir="ltr">${app.state.data_folder}</bdi></p>
    </div>
    ${asking
      ? html`<p>${t(asking === "clear" ? "clear_question" : "restore_question")}</p>
          <div class="buttons">
            <${Button} onClick=${() => setAsking(null)}>${t("keep_courses")}<//>
            <${Button} kind="dangerous" onClick=${() => (asking === "clear" ? clear() : restore(asking))}>
              ${t(asking === "clear" ? "clear_all" : "replace_all")}
            <//>
          </div>`
      : html`<div class="buttons">
            <a class="button" href="/api/backup.json" download>${t("save_backup")}</a>
            <${FileButton} accept=".json" onFile=${chooseBackup}>${t("restore_backup")}<//>
            <a class="button" href="/api/courses.csv" download>${t("save_table")}</a>
          </div>
          <div class="buttons">
            <${Button} kind="dangerous" disabled=${!app.state.courses.length} onClick=${() => setAsking("clear")}>${t("clear_all")}<//>
          </div>`}
  <//>`;
}
