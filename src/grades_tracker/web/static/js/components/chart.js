/** The average over time: a line for the whole degree, a dot for each semester alone. */

import { html, useLayoutEffect, useRef, useState } from "/vendor/preact-htm.js";
import { t, termName } from "/js/i18n.js";

const HEIGHT = 230;
const EDGE = { top: 12, bottom: 30, start: 38, end: 14 };
const LABEL_WIDTH = 74;

export function AverageChart({ terms }) {
  const box = useRef();
  const [width, setWidth] = useState(0);
  const [active, setActive] = useState(null);
  useLayoutEffect(() => {
    const measure = () => setWidth(box.current.clientWidth);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  const values = terms
    .flatMap((term) => [term.average, term.overall])
    .filter((average) => average !== null)
    .map(Number);
  const lowest = Math.max(0, Math.floor((Math.min(...values) - 2) / 10) * 10);
  const ticks = [];
  for (let tick = lowest; tick <= 100; tick += lowest < 50 ? 20 : 10) ticks.push(tick);

  const mirrored = document.documentElement.dir === "rtl";
  const inner = width - EDGE.start - EDGE.end;
  const step = inner / terms.length;
  const fromStart = (distance) => (mirrored ? width - distance : distance);
  const x = (index) => fromStart(EDGE.start + step * (index + 0.5));
  const y = (value) =>
    EDGE.top + ((100 - value) / (100 - lowest)) * (HEIGHT - EDGE.top - EDGE.bottom);
  const every = Math.ceil(LABEL_WIDTH / step);

  const pointAt = (event) => {
    const across = event.clientX - box.current.getBoundingClientRect().left;
    const index = Math.floor((fromStart(across) - EDGE.start) / step);
    setActive(Math.min(Math.max(index, 0), terms.length - 1));
  };
  const onKey = (event) => {
    const move = { ArrowRight: mirrored ? -1 : 1, ArrowLeft: mirrored ? 1 : -1 }[event.key];
    if (move) setActive(Math.min(Math.max((active ?? -1) + move, 0), terms.length - 1));
  };

  return html`<div>
    <div
      class="chart"
      ref=${box}
      tabindex="0"
      role="group"
      aria-label=${t("chart_title")}
      onPointerMove=${pointAt}
      onPointerLeave=${() => setActive(null)}
      onKeyDown=${onKey}
      onBlur=${() => setActive(null)}
    >
      <svg height=${HEIGHT} aria-hidden="true">
        ${width > 0 &&
        html`
          ${ticks.map(
            (tick) => html`
              <line class="grid" x1=${fromStart(EDGE.start)} x2=${fromStart(width - EDGE.end)} y1=${y(tick)} y2=${y(tick)} />
              <text x=${fromStart(EDGE.start - 10)} y=${y(tick) + 4} text-anchor=${mirrored ? "start" : "end"} direction="ltr">${tick}</text>
            `,
          )}
          ${active !== null &&
          html`<line class="cursor" x1=${x(active)} x2=${x(active)} y1=${EDGE.top} y2=${HEIGHT - EDGE.bottom} />`}
          <polyline class="overall" points=${terms.map((term, i) => `${x(i)},${y(term.overall)}`).join(" ")} />
          ${terms.map(
            (term, i) => html`
              ${term.average !== null && html`<circle class="semester-dot" cx=${x(i)} cy=${y(term.average)} r="5" />`}
              <circle class="overall-dot" cx=${x(i)} cy=${y(term.overall)} r="5" />
              ${i % every === 0 &&
              html`<text x=${x(i)} y=${HEIGHT - 8} text-anchor="middle">${t(`short_term_${term.semester}`, { year: term.year })}</text>`}
            `,
          )}
        `}
      </svg>
      ${active !== null && html`<${Tip} term=${terms[active]} at=${x(active)} width=${width} />`}
    </div>
    <div class="legend">
      <span><i class="key-line"></i>${t("overall_average")}</span>
      <span><i class="key-dot"></i>${t("semester_average")}</span>
    </div>
    <div class="only-for-readers"><table>
      <caption>${t("chart_title")}</caption>
      <tr><th>${t("semester")}</th><th>${t("semester_average")}</th><th>${t("overall_average")}</th></tr>
      ${terms.map(
        (term) => html`<tr>
          <th>${termName(term.year, term.semester)}</th><td>${term.average}</td><td>${term.overall}</td>
        </tr>`,
      )}
    </table></div>
  </div>`;
}

function Tip({ term, at, width }) {
  const tip = useRef();
  useLayoutEffect(() => {
    const half = tip.current.offsetWidth / 2;
    const left = Math.min(Math.max(at - half, 0), width - half * 2);
    tip.current.style.left = `${left}px`;
  });
  return html`<div class="tip" ref=${tip}>
    <div class="muted">${termName(term.year, term.semester)}</div>
    <div><strong>${term.overall}</strong> ${t("overall_average")}</div>
    ${term.average !== null && html`<div><strong>${term.average}</strong> ${t("semester_average")}</div>`}
  </div>`;
}
