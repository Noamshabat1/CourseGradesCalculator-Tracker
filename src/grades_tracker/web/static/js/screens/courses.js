import { html, useState } from "/vendor/preact-htm.js";
import { Block, Button, Input, Select } from "/js/components/base.js";
import { pointsText, t, termName } from "/js/i18n.js";

const byNumber = (value) => (a, b) => (value(b) ?? -1) - (value(a) ?? -1);
const SORTS = {
  name: (a, b) => a.name.localeCompare(b.name),
  points: byNumber((course) => Number(course.points)),
  grade: byNumber((course) => (course.grade === null ? null : Number(course.grade))),
};
const SET_ASIDE = ["replaced", "extra", "pending"];

export function Courses({ app }) {
  const { courses, degree, terms } = app.state;
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState(null); // null keeps the semesters

  const names = Object.fromEntries(degree.categories.map(({ id, name }) => [id, name]));
  const wanted = search.trim().toLowerCase();
  const shown = courses.filter(
    (course) =>
      `${course.name} ${course.code}`.toLowerCase().includes(wanted) &&
      (!category || String(course.category_id) === category),
  );
  const groups = sort
    ? [{ courses: [...shown].sort(SORTS[sort]) }]
    : terms
        .map((term) => ({
          term,
          courses: shown.filter(({ year, semester }) => year === term.year && semester === term.semester),
        }))
        .filter((group) => group.courses.length > 0);

  const heading = (key, className) => html`<th class=${className}>
    <button type="button" class="sort" aria-pressed=${String(sort === key)} onClick=${() => setSort(sort === key ? null : key)}>
      ${t(key === "name" ? "course" : key)}
    </button>
  </th>`;

  return html`
    <div class="screen-head">
      <h1>${t("screen_courses")}</h1>
      <div class="buttons">
        <${Button} onClick=${() => print()}>${t("print")}<//>
        <${Button} onClick=${app.openPaste}>${t("paste_table")}<//>
      </div>
    </div>
    <div class="on-paper">
      <p><bdi>${degree.name}</bdi></p>
      <p>${t("average")}: <strong>${app.state.totals.average ?? t("no_average")}</strong></p>
      <p>${pointsText(app.state)}</p>
    </div>
    <div class="tools">
      <${Input} label=${t("search")} hideLabel placeholder=${t("search")} type="search" value=${search} onChange=${setSearch} />
      ${degree.categories.length > 0 &&
      html`<${Select}
        label=${t("category")}
        hideLabel
        value=${category}
        onChange=${setCategory}
        options=${[["", t("all_categories")], ...degree.categories.map(({ id, name }) => [id, name])]}
      />`}
    </div>
    <${Block}>
      ${groups.length === 0 && html`<p class="muted block-head">${t("nothing_found")}</p>`}
      ${groups.length > 0 &&
      html`<table class="table course-table">
        <thead>
          <tr>
            ${heading("name")}
            <th class="category-column">${t("category")}</th>
            ${heading("points", "number points-column")} ${heading("grade", "number grade-column")}
          </tr>
        </thead>
        ${groups.map(
          ({ term, courses: rows }) => html`<tbody>
            ${term &&
            html`<tr class="term">
              <th scope="rowgroup">${termName(term.year, term.semester)}</th>
              <th class="category-cell"></th>
              <th class="number">${term.earned !== "0" && term.earned}</th>
              <th class="number">${term.average}</th>
            </tr>`}
            ${rows.map((course) => html`<${Row} app=${app} course=${course} category=${names[course.category_id]} />`)}
          </tbody>`,
        )}
      </table>`}
    <//>
  `;
}

function Row({ app, course, category }) {
  const aside = SET_ASIDE.includes(course.status);
  const note = ["replaced", "extra"].includes(course.status) ? t(`status_${course.status}`) : "";
  return html`<tr class="row ${aside ? "set-aside" : ""}" onClick=${() => app.openCourse(course)}>
    <td>
      <button type="button" class="row-button"><bdi>${course.name}</bdi></button>
      ${note && html`<div class="small muted">${note}</div>`}
    </td>
    <td class="category-cell"><bdi>${category}</bdi></td>
    <td class="number">${course.points}</td>
    <td class="number ${course.status === "failed" ? "danger" : ""}">${gradeText(course)}</td>
  </tr>`;
}

const gradeText = ({ result, grade, status }) => {
  if (result === "grade") return status === "failed" ? t("failed_grade", { grade }) : grade;
  return result === "pending" ? "" : t(`grade_${result}`);
};
