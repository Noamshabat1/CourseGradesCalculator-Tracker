/** Paste a table or choose a file, check what was understood, then add it. */

import { html, useEffect, useState } from "/vendor/preact-htm.js";
import { api } from "/js/api.js";
import { Button, FileButton, Sheet } from "/js/components/base.js";
import { problemText, t, termName } from "/js/i18n.js";

export function PasteWindow({ app, onClose }) {
  const [text, setText] = useState("");
  const [rows, setRows] = useState([]);
  const [chosen, setChosen] = useState(new Set());
  const [problem, setProblem] = useState(null);

  useEffect(() => {
    let current = true;
    const show = (found, failure = null) => {
      if (!current) return;
      setRows(found);
      setProblem(failure);
      setChosen(new Set(found.flatMap((row, i) => (row.known || row.problem ? [] : [i]))));
    };
    if (!text.trim()) {
      show([]);
      return;
    }
    const timer = setTimeout(() => api.readTable(text).then(show, (failure) => show([], failure)), 200);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [text]);

  const toggle = (i) => {
    const next = new Set(chosen);
    if (!next.delete(i)) next.add(i);
    setChosen(next);
  };
  const add = async () => {
    try {
      const courses = rows.filter((_, i) => chosen.has(i));
      await app.change(() => api.addCourses(courses), { throws: true });
      onClose();
      app.say(t("courses_added", { count: courses.length }));
    } catch (failure) {
      setProblem(failure);
    }
  };

  const footer = html`<span class="problem spacer" role="alert">${problem && problemText(problem)}</span>
    <${Button} kind="main" disabled=${chosen.size === 0} onClick=${add}>
      ${chosen.size ? t("add_courses", { count: chosen.size }) : t("add_courses_none")}
    <//>`;

  return html`<${Sheet} kind="window" title=${t("paste_table")} onClose=${onClose} footer=${footer}>
    <div class="paste">
      <p>${t("paste_help")}</p>
      <label>
        <span class="only-for-readers">${t("paste_label")}</span>
        <textarea
          class="input"
          dir=${text ? "auto" : undefined}
          autofocus
          placeholder=${t("paste_example")}
          value=${text}
          onInput=${(event) => setText(event.target.value)}
        ></textarea>
      </label>
      <div>
        <${FileButton} accept=".csv,.tsv,.txt" onFile=${async (file) => setText(await readFile(file))}>${t("paste_file")}<//>
      </div>
      ${rows.length > 0 && html`<${Preview} rows=${rows} chosen=${chosen} toggle=${toggle} />`}
    </div>
  <//>`;
}

/** Excel in Hebrew often saves CSV in the older Windows encoding instead of UTF-8. */
async function readFile(file) {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1255").decode(bytes);
  }
}

function Preview({ rows, chosen, toggle }) {
  return html`<table class="table">
    <thead>
      <tr>
        <th><span class="only-for-readers">${t("add")}</span></th>
        <th>${t("course")}</th>
        <th>${t("category")}</th>
        <th>${t("semester")}</th>
        <th class="number">${t("points")}</th>
        <th class="number">${t("grade")}</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((row, i) => {
        const blocked = Boolean(row.problem);
        return html`<tr class=${blocked ? "" : "row"} onClick=${() => !blocked && toggle(i)}>
          <td>
            <input
              type="checkbox"
              aria-label=${row.name}
              checked=${chosen.has(i)}
              disabled=${blocked}
              onClick=${(event) => event.stopPropagation()}
              onChange=${() => toggle(i)}
            />
          </td>
          <td>
            <bdi>${row.name}</bdi>
            ${row.problem && html`<div class="small danger">${problemText(row.problem)}</div>`}
            ${row.known && html`<div class="small muted">${t("already_there")}</div>`}
          </td>
          <td><bdi>${row.category}</bdi></td>
          <td>${termName(row.year, row.semester)}</td>
          <td class="number">${row.points}</td>
          <td class="number">${row.result === "grade" ? row.grade : t(`grade_${row.result}`)}</td>
        </tr>`;
      })}
    </tbody>
  </table>`;
}
