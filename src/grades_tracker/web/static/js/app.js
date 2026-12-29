/** Starts the app, keeps its state, and shows the screen named in the address. */

import { html, render, useEffect, useState } from "/vendor/preact-htm.js";
import { api } from "/js/api.js";
import { Button } from "/js/components/base.js";
import { problemText, t, useLanguage } from "/js/i18n.js";
import { CoursePanel } from "/js/components/course-panel.js";
import { PasteWindow } from "/js/components/paste-window.js";
import { Courses } from "/js/screens/courses.js";
import { Overview } from "/js/screens/overview.js";
import { Planner } from "/js/screens/planner.js";
import { Settings } from "/js/screens/settings.js";
import { Welcome } from "/js/screens/welcome.js";

const SCREENS = { overview: Overview, courses: Courses, planner: Planner, settings: Settings };
const TOAST_TIME = 8000;

const screenInAddress = () => {
  const name = location.hash.slice(1);
  return name in SCREENS ? name : "overview";
};

function App({ firstState }) {
  const [state, setState] = useState(firstState);
  const [screen, setScreen] = useState(screenInAddress);
  const [sheet, setSheet] = useState(null); // { course } or { paste: true }
  const [toast, setToast] = useState(null); // { text, undo }

  useEffect(() => {
    const follow = () => {
      setScreen(screenInAddress());
      scrollTo(0, 0);
    };
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), TOAST_TIME);
    return () => clearTimeout(timer);
  }, [toast]);

  /** What screens can do. Each change saves first and then shows the saved result. */
  const app = {
    state,
    openCourse: (course) => setSheet({ course }),
    addCourse: () => setSheet({ course: null }),
    openPaste: () => setSheet({ paste: true }),
    say: (text, undo) => setToast({ text, undo }),

    /** Run a change. Problems show in a message, unless the caller wants to show them itself. */
    async change(request, { throws = false } = {}) {
      try {
        const next = await request();
        if (next.preferences.language !== document.documentElement.lang) {
          await useLanguage(next.preferences.language);
        }
        document.documentElement.dataset.theme = next.preferences.theme;
        setState(next);
        return next;
      } catch (problem) {
        if (throws) throw problem;
        setToast({ text: problemText(problem) });
        return null;
      }
    },

    async removeCourse(course) {
      const removed = await app.change(() => api.removeCourse(course.id));
      if (removed) {
        app.say(t("course_removed", { name: course.name }), () =>
          app.change(() => api.addCourses([course])),
        );
      }
    },
  };

  const empty = state.courses.length === 0;
  const Screen = empty && screen !== "settings" ? Welcome : SCREENS[screen];
  const close = () => setSheet(null);

  return html`
    <header class="top">
      <div class="frame top-row">
        <div class="brand"><img src="/icon.svg" alt="" />${t("app")}</div>
        <nav class="nav">
          ${Object.keys(SCREENS).map(
            (name) => html`<a href="#${name}" aria-current=${name === screen ? "page" : undefined}>
              ${t(`screen_${name}`)}
            </a>`,
          )}
        </nav>
        <${Button} kind="main" icon="plus" onClick=${app.addCourse}>${t("add_course")}<//>
      </div>
    </header>
    ${state.sample &&
    html`<div class="notice">
      <div class="frame">
        ${t("sample_notice")}
        <button type="button" class="link" onClick=${() => app.change(api.clear)}>${t("sample_clear")}</button>
      </div>
    </div>`}
    <main class="frame page"><${Screen} app=${app} /></main>
    ${sheet?.paste && html`<${PasteWindow} app=${app} onClose=${close} />`}
    ${sheet && !sheet.paste && html`<${CoursePanel} app=${app} course=${sheet.course} onClose=${close} />`}
    <div role="status">
      ${toast &&
      html`<div class="toast">
        <span>${toast.text}</span>
        ${toast.undo &&
        html`<button type="button" class="link" onClick=${() => {
            setToast(null);
            toast.undo();
          }}>${t("undo")}</button>`}
      </div>`}
    </div>
  `;
}

/** Wait for the fonts, so that no text changes size after it appears. */
const fontsReady = Promise.all(
  [400, 600].map((weight) => document.fonts.load(`${weight} 1em "IBM Plex Sans"`, "Aא")),
).catch(() => {}); // without them the computer's own font is used

const firstState = await api.state();
await Promise.all([useLanguage(firstState.preferences.language), fontsReady]);
render(html`<${App} firstState=${firstState} />`, document.getElementById("app"));
