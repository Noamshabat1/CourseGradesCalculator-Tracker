import { html } from "/vendor/preact-htm.js";
import { t } from "/js/i18n.js";

/** One plain sentence about the target average. */
export function GoalText({ goal }) {
  if (!goal) return html`<a class="link" href="#planner">${t("goal_missing")}</a>`;
  return t(`goal_${goal.status}`, { ...goal, count: goal.points_left });
}
