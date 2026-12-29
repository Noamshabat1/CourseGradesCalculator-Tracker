import { html } from "/vendor/preact-htm.js";
import { Block, Meter } from "/js/components/base.js";
import { AverageChart } from "/js/components/chart.js";
import { GoalText } from "/js/components/goal-text.js";
import { pointsText, t } from "/js/i18n.js";

export function Overview({ app }) {
  const { totals, degree, terms, courses } = app.state;
  const graded = terms.filter((term) => term.finished && term.overall !== null);
  const unfinished = courses.filter((course) => course.forecast?.needed.length);
  return html`
    <h1 class="only-for-readers">${t("screen_overview")}</h1>
    <section class="block standing">
      <div class="average">
        <div>
          <div class="caption">${t("average")}</div>
          <div class="hero">${totals.average ?? t("no_average")}</div>
        </div>
        <p>${pointsText(app.state)}</p>
        <p><${GoalText} goal=${app.state.goal} /></p>
      </div>
      ${graded.length > 0 ? html`<${AverageChart} terms=${graded} />` : html`<p class="muted">${t("chart_empty")}</p>`}
    </section>
    ${degree.categories.length > 0 && html`<${Areas} app=${app} />`}
    ${unfinished.length > 0 && html`<${Unfinished} app=${app} courses=${unfinished} />`}
  `;
}

function Areas({ app }) {
  return html`<${Block} title=${t("areas")}>
    <table class="table">
      <thead>
        <tr>
          <th>${t("category")}</th>
          <th class="progress-cell"><span class="only-for-readers">${t("progress")}</span></th>
          <th class="number">${t("points")}</th>
          <th class="number">${t("average")}</th>
        </tr>
      </thead>
      <tbody>
        ${app.state.degree.categories.map((category) => {
          const needed = Number(category.required_points);
          const points = needed
            ? t("of", { part: category.earned, whole: category.required_points })
            : category.earned;
          return html`<tr>
            <td><bdi>${category.name}</bdi></td>
            <td class="progress-cell">${needed > 0 && html`<${Meter} value=${Number(category.earned)} of=${needed} label=${points} />`}</td>
            <td class="number">${points}</td>
            <td class="number">${category.average}</td>
          </tr>`;
        })}
      </tbody>
    </table>
  <//>`;
}

/** For each course in progress: the grade its missing parts need, for each final grade. */
function Unfinished({ app, courses }) {
  const targets = courses[0].forecast.needed.map((step) => step.target);
  return html`<${Block} title=${t("needed_title")}>
    <div class="scroll"><table class="table">
      <thead>
        <tr>
          <th>${t("course")}</th>
          <th class="missing-cell">${t("still_missing")}</th>
          ${targets.map((target, i) => html`<th class="number">${i === 0 ? t("to_pass") : t("for_grade", { grade: target })}</th>`)}
        </tr>
      </thead>
      <tbody>
        ${courses.map(
          (course) => html`<tr class="row" onClick=${() => app.openCourse(course)}>
            <td><button type="button" class="row-button"><bdi>${course.name}</bdi></button></td>
            <td class="muted missing-cell"><bdi>${course.forecast.missing.join(", ")}</bdi></td>
            ${course.forecast.needed.map(
              (step) => html`<td class="number">${step.grade ?? html`<span class="muted">${t("cannot")}</span>`}</td>`,
            )}
          </tr>`,
        )}
      </tbody>
    </table></div>
  <//>`;
}
