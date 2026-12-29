/** The words on screen. A new language is a file in /locales, a line here and one in tracker.py. */

export const LANGUAGES = { en: { name: "English", dir: "ltr" }, he: { name: "עברית", dir: "rtl" } };

let words = {};
let plurals = new Intl.PluralRules("en");

export async function useLanguage(language) {
  const response = await fetch(`/locales/${language}.json`);
  words = await response.json();
  plurals = new Intl.PluralRules(language);
  document.documentElement.lang = language;
  document.documentElement.dir = LANGUAGES[language].dir;
  document.title = t("app");
}

/** t("courses_added", { count: 3 }) picks the right plural form and fills in {count}. */
export function t(key, values = {}) {
  let text = words[key] ?? key;
  if (typeof text === "object") text = text[plurals.select(Number(values.count))] ?? text.other;
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
}

export function problemText(problem) {
  const field = problem.field ? t(`field_${problem.field}`) : "";
  return t(`problem_${problem.code}`, { field, ...problem.details });
}

export const termName = (year, semester) => t(`term_${semester}`, { year });

export function pointsText({ totals: { earned }, degree: { total_points: total } }) {
  return total ? t("points_of", { earned, total }) : t("points_done", { count: earned });
}
