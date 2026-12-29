/** Add or change one course, with its parts and what they still need to bring. */

import { html, useEffect, useMemo, useState } from "/vendor/preact-htm.js";
import { api } from "/js/api.js";
import { Button, Check, Icon, Input, Select, Sheet } from "/js/components/base.js";
import { problemText, t } from "/js/i18n.js";

const YEARS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
const SEMESTERS = ["A", "B", "year", "summer"];
const RESULTS = ["pending", "grade", "pass", "fail"];
const NEW_PART = { name: "", weight: "", grade: "", only_if_helps: false, must_pass: false };

/** A new course starts in the latest semester, where the next one usually goes. */
function blankCourse(courses) {
  const last = courses.at(-1);
  return {
    name: "",
    code: "",
    points: "",
    category_id: null,
    year: last?.year ?? 1,
    semester: last?.semester ?? "A",
    result: "grade",
    grade: "",
    expected: "",
    extra: false,
    parts: [],
  };
}

export function CoursePanel({ app, course, onClose }) {
  const original = useMemo(() => course ?? blankCourse(app.state.courses), []);
  const [form, setForm] = useState(original);
  const [problem, setProblem] = useState(null);
  const [leaving, setLeaving] = useState(false);
  const [saving, setSaving] = useState(false);

  const set = (key) => (value) => {
    setForm((current) => ({ ...current, [key]: value }));
    setProblem(null);
    setLeaving(false);
  };
  const changed = JSON.stringify(form) !== JSON.stringify(original);
  const close = () => (changed && !leaving ? setLeaving(true) : onClose());
  const box = (key) => ({
    label: t(`field_${key}`),
    value: form[key],
    onChange: set(key),
    wrong: problem?.field === key,
  });

  const save = async (event) => {
    event?.preventDefault();
    setSaving(true);
    try {
      await app.change(() => (course ? api.updateCourse(course.id, form) : api.addCourses([form])), { throws: true });
      onClose();
    } catch (failure) {
      setProblem(failure);
      setSaving(false);
    }
  };
  const remove = () => {
    onClose();
    app.removeCourse(course);
  };

  const footer = leaving
    ? html`<span class="spacer">${t("leave_question")}</span>
        <${Button} onClick=${() => setLeaving(false)}>${t("keep_editing")}<//>
        <${Button} kind="dangerous" onClick=${onClose}>${t("leave")}<//>`
    : html`${course && html`<${Button} kind="plain" onClick=${remove}>${t("remove_course")}<//>`}
        <span class="problem spacer" role="alert">${problem && problemText(problem)}</span>
        <${Button} kind="main" disabled=${saving} onClick=${save}>${t(course ? "save_course" : "add_course")}<//>`;

  return html`<${Sheet} kind="panel" title=${course ? t("edit_course") : t("add_course")} onClose=${close} footer=${footer}>
    <form class="form" onSubmit=${save}>
      <${Input} ...${box("name")} autofocus=${!course} />
      <div class="columns">
        <${Select} ...${box("category")}
          value=${form.category_id}
          onChange=${(id) => set("category_id")(id ? Number(id) : null)}
          options=${[["", t("no_category")], ...app.state.degree.categories.map(({ id, name }) => [id, name])]}
        />
        <${Input} ...${box("points")} numeric />
        <${Input} ...${box("code")} />
      </div>
      <div class="columns">
        <${Select} ...${box("year")} onChange=${(year) => set("year")(Number(year))} options=${YEARS.map((year) => [year, year])} />
        <${Select} ...${box("semester")} options=${SEMESTERS.map((semester) => [semester, t(`semester_${semester}`)])} />
      </div>
      <div class="columns">
        <${Select} ...${box("result")} options=${RESULTS.map((result) => [result, t(`result_${result}`)])} />
        ${form.result === "grade" && html`<${Input} ...${box("grade")} numeric />`}
        ${form.result === "pending" && html`<${Input} ...${box("expected")} numeric />`}
      </div>
      <${Check} label=${t("extra_label")} checked=${form.extra} onChange=${set("extra")} />
      <${Parts} form=${form} set=${set} problem=${problem} />
      <button type="submit" hidden></button>
    </form>
  <//>`;
}

function Parts({ form, set, problem }) {
  const { parts } = form;
  const change = (index, key) => (value) =>
    set("parts")(parts.map((part, i) => (i === index ? { ...part, [key]: value } : part)));
  const remove = (index) => set("parts")(parts.filter((_, i) => i !== index));

  return html`<fieldset class="section">
    <legend class="only-for-readers">${t("parts")}</legend>
    <h3 aria-hidden="true">${t("parts")}</h3>
    ${parts.length === 0 && html`<p class="muted">${t("parts_empty")}</p>`}
    ${parts.map(
      (part, i) => html`<div class="part">
        <${Input} label=${t("field_part_name")} hideLabel=${i > 0} value=${part.name} onChange=${change(i, "name")} wrong=${problem?.field === "part_name" && !part.name} />
        <${Input} label=${t("field_part_weight")} hideLabel=${i > 0} value=${part.weight} onChange=${change(i, "weight")} numeric wrong=${problem?.field === "part_weight" && !(Number(part.weight) > 0)} />
        <${Input} label=${t("field_part_grade")} hideLabel=${i > 0} value=${part.grade} onChange=${change(i, "grade")} numeric />
        <${Button} kind="plain icon" icon="close" label=${t("remove_part")} onClick=${() => remove(i)} />
        <div class="options">
          <${Check} label=${t("only_if_helps")} checked=${part.only_if_helps} onChange=${change(i, "only_if_helps")} />
          <${Check} label=${t("must_pass")} checked=${part.must_pass} onChange=${change(i, "must_pass")} />
        </div>
      </div>`,
    )}
    <div><button type="button" class="button" onClick=${() => set("parts")([...parts, NEW_PART])}><${Icon} name="plus" />${t("add_part")}</button></div>
    ${parts.length > 0 && html`<${Forecast} form=${form} set=${set} />`}
  </fieldset>`;
}

/** Asks the app, not this page, to do the sums, so there is one set of rules. */
function Forecast({ form, set }) {
  const [result, setResult] = useState(null);
  const question = JSON.stringify(form.parts);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(async () => {
      const answer = await api.forecast(form.parts).catch(() => null);
      if (current) setResult(answer);
    }, 150);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [question]);

  if (!result) return html`<div class="needed"><p class="muted">${t("forecast_waiting")}</p></div>`;
  if (result.final !== null) {
    const used = form.result === "grade" && form.grade === result.final;
    const use = () => {
      set("result")("grade");
      set("grade")(result.final);
    };
    return html`<div class="needed">
      <p>${t("parts_final", { grade: result.final })}</p>
      ${!used && html`<div><${Button} onClick=${use}>${t("use_grade", { grade: result.final })}<//></div>`}
    </div>`;
  }
  return html`<div class="needed">
    <p>${result.so_far === null ? t("needed_on", { parts: result.missing.join(", ") }) : t("needed_so_far", { average: result.so_far, parts: result.missing.join(", ") })}</p>
    <dl>
      ${result.needed.map(
        ({ target, grade }, i) => html`<div>
          <dt>${i === 0 ? t("to_pass") : t("for_grade", { grade: target })}</dt>
          <dd>${grade ?? t("cannot")}</dd>
        </div>`,
      )}
    </dl>
  </div>`;
}
