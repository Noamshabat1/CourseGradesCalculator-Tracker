import { html, useEffect, useState } from "/vendor/preact-htm.js";
import { api } from "/js/api.js";
import { Block, Button, Input } from "/js/components/base.js";
import { GoalText } from "/js/components/goal-text.js";
import { problemText, t } from "/js/i18n.js";

const RETAKES_SHOWN = 5;

export function Planner({ app }) {
  return html`
    <h1>${t("screen_planner")}</h1>
    <${GoalBlock} app=${app} />
    <${WhatIf} app=${app} />
    ${app.state.totals.average !== null && html`<${Retakes} app=${app} />`}
  `;
}

function GoalBlock({ app }) {
  const { degree, goal } = app.state;
  const [draft, setDraft] = useState({
    target_average: degree.target_average ?? "",
    total_points: degree.total_points ?? "",
  });
  const [problem, setProblem] = useState(null);

  /** Saved on leaving a box or pressing Enter, so the answer is always about saved numbers. */
  const save = async () => {
    if (Object.entries(draft).every(([key, value]) => value === (degree[key] ?? ""))) return;
    try {
      await app.change(() => api.saveDegree({ ...degree, ...draft }), { throws: true });
      setProblem(null);
    } catch (failure) {
      setProblem(failure);
    }
  };
  const box = (key) => ({
    label: t(`field_${key}`),
    value: draft[key],
    numeric: true,
    wrong: problem?.field === key,
    onChange: (value) => setDraft({ ...draft, [key]: value }),
    onBlur: save,
    onKeyDown: (event) => event.key === "Enter" && save(),
  });
  return html`<${Block} title=${t("goal_title")}>
    <div class="block-body goal-form">
      <${Input} ...${box("target_average")} />
      <${Input} ...${box("total_points")} />
      <div class="answer" aria-live="polite">
        ${problem
          ? html`<p class="danger">${problemText(problem)}</p>`
          : goal
            ? html`<p><strong><${GoalText} goal=${goal} /></strong></p>
                ${goal.status !== "done" && html`<p class="muted">${t("goal_range", goal)}</p>`}`
            : html`<p class="muted">${t("goal_empty")}</p>`}
      </div>
    </div>
  <//>`;
}

function WhatIf({ app }) {
  const { courses, totals } = app.state;
  const unfinished = courses.filter((course) => course.status === "pending");
  const finished = courses.filter((course) => ["counted", "failed"].includes(course.status));
  const guesses = () =>
    Object.fromEntries(
      unfinished
        .map((course) => [course.id, course.expected ?? course.forecast?.final])
        .filter(([, grade]) => grade != null),
    );
  const [grades, setGrades] = useState(guesses);
  const [answer, setAnswer] = useState(null);
  const [problem, setProblem] = useState(null);
  const [showFinished, setShowFinished] = useState(unfinished.length === 0);

  const filled = Object.fromEntries(Object.entries(grades).filter(([, grade]) => String(grade).trim()));
  const question = JSON.stringify(filled);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(async () => {
      try {
        const result = await api.whatIf(filled);
        if (current) (setAnswer(result), setProblem(null));
      } catch (failure) {
        if (current) setProblem(failure);
      }
    }, 120);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [question, courses]);

  if (unfinished.length + finished.length === 0) return null;
  const row = (course) => html`<tr>
    <td><bdi>${course.name}</bdi></td>
    <td class="number">${course.points}</td>
    <td class="number">${course.grade}</td>
    <td class="number">
      <input
        class="input numeric what-if-field"
        dir="ltr"
        inputmode="decimal"
        aria-label=${t("what_if_for", { name: course.name })}
        value=${grades[course.id] ?? ""}
        onInput=${(event) => setGrades({ ...grades, [course.id]: event.target.value })}
      />
    </td>
  </tr>`;
  const change = answer?.average && totals.average ? (answer.average - totals.average).toFixed(2) : null;

  return html`<${Block} title=${t("what_if_title")} aside=${html`<span class="muted">${t("what_if_note")}</span>`}>
    <div class="what-if-result" aria-live="polite">
      ${problem
        ? html`<span class="danger">${problemText(problem)}</span>`
        : html`<span>${t("average")} <strong>${answer?.average ?? totals.average ?? t("no_average")}</strong></span>
            ${change && Number(change) !== 0 && html`<bdi class="muted" dir="ltr">${change > 0 ? "+" : ""}${change}</bdi>`}`}
      <span class="spacer"></span>
      <${Button} onClick=${() => setGrades({})}>${t("clear_grades")}<//>
    </div>
    <table class="table centered">
      <thead>
        <tr>
          <th>${t("course")}</th>
          <th class="number">${t("points")}</th>
          <th class="number">${t("grade_now")}</th>
          <th class="number">${t("grade_if")}</th>
        </tr>
      </thead>
      <tbody>${unfinished.map(row)} ${showFinished && finished.map(row)}</tbody>
    </table>
    ${!showFinished && finished.length > 0 &&
    html`<p class="block-body more"><button type="button" class="link" onClick=${() => setShowFinished(true)}>${t("show_finished")}</button></p>`}
  <//>`;
}

function Retakes({ app }) {
  const [grade, setGrade] = useState("90");
  const [options, setOptions] = useState([]);
  const [problem, setProblem] = useState(null);
  useEffect(() => {
    let current = true;
    api.retakes(grade).then(
      (found) => current && (setOptions(found), setProblem(null)),
      (failure) => current && setProblem(failure),
    );
    return () => (current = false);
  }, [grade, app.state.courses]);

  const courses = Object.fromEntries(app.state.courses.map((course) => [course.id, course]));
  const known = options.filter((option) => courses[option.id]);
  return html`<${Block} title=${t("retakes_title")}>
    <div class="block-body">
      <label class="inline-field">
        ${t("retakes_if")}
        <input class="input numeric" dir="ltr" inputmode="decimal" value=${grade} onInput=${(event) => setGrade(event.target.value)} />
      </label>
    </div>
    ${problem && html`<p class="block-body danger">${problemText(problem)}</p>`}
    ${!problem && known.length === 0 && html`<p class="block-body muted">${t("retakes_none")}</p>`}
    ${!problem &&
    known.length > 0 &&
    html`<table class="table">
      <thead>
        <tr>
          <th>${t("course")}</th>
          <th class="number">${t("grade_now")}</th>
          <th class="number">${t("average_then")}</th>
          <th class="number">${t("change")}</th>
        </tr>
      </thead>
      <tbody>
        ${known.slice(0, RETAKES_SHOWN).map(
          (option) => html`<tr class="row" onClick=${() => app.openCourse(courses[option.id])}>
            <td><button type="button" class="row-button"><bdi>${courses[option.id].name}</bdi></button></td>
            <td class="number">${courses[option.id].grade ?? t("grade_fail")}</td>
            <td class="number">${option.average}</td>
            <td class="number"><bdi dir="ltr">+${option.change}</bdi></td>
          </tr>`,
        )}
      </tbody>
    </table>`}
    ${app.state.rules.repeated === "last" && html`<p class="block-body muted more">${t("retakes_last")}</p>`}
  <//>`;
}
