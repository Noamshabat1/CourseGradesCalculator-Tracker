/** Talks to the app on this computer. Failures arrive as a Problem with a code to translate. */

export class Problem extends Error {
  constructor({ code, field = "", details = {} }) {
    super(code);
    this.code = code;
    this.field = field;
    this.details = details;
  }
}

async function send(method, path, body) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Problem({ code: "stopped" });
  }
  const answer = await response.json();
  if (!response.ok) throw new Problem(answer);
  return answer;
}

export const api = {
  state: () => send("GET", "state"),
  addCourses: (courses) => send("POST", "courses", { courses }),
  updateCourse: (id, course) => send("PUT", `courses/${id}`, course),
  removeCourse: (id) => send("DELETE", `courses/${id}`),
  saveDegree: (degree) => send("PUT", "degree", degree),
  saveRules: (rules) => send("PUT", "rules", rules),
  savePreferences: (preferences) => send("PUT", "preferences", preferences),
  loadSample: () => send("POST", "sample", {}),
  clear: () => send("POST", "clear", {}),
  restore: (backup) => send("POST", "restore", backup),
  forecast: (parts) => send("POST", "forecast", { parts }),
  whatIf: (grades) => send("POST", "what-if", { grades }),
  retakes: (grade) => send("POST", "retakes", { grade }),
  readTable: (text) => send("POST", "read-table", { text }),
};
