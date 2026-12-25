// The "what to do now" checklist on a missing-cat post, kept on this device
// (it's a personal to-do list; nothing about it needs the server).

export const CHECKLIST = [
  { id: "home", when: "now" },
  { id: "neighbours", when: "now" },
  { id: "chip", when: "now" },
  { id: "vets", when: "now" },
  { id: "poster", when: "today", action: "poster" },
  { id: "share", when: "today", action: "share" },
  { id: "dusk", when: "today" },
  { id: "scent", when: "today" },
  { id: "keep", when: "later" },
];

const KEY = "catmap_checklist";
const MAX_POSTS = 20;

function readAll() {
  try {
    const all = JSON.parse(localStorage.getItem(KEY) || "{}");
    return all && typeof all === "object" && !Array.isArray(all) ? all : {};
  } catch {
    return {};
  }
}

/** Ids of the steps done for this post. */
export function getChecklist(postId) {
  const done = readAll()[postId]?.done;
  return new Set(Array.isArray(done) ? done : []);
}

/** Mark one step done or not; returns the new set. Keeps the 20 newest posts. */
export function setChecklistItem(postId, itemId, isDone) {
  const all = readAll();
  const done = getChecklist(postId);
  if (isDone) done.add(itemId);
  else done.delete(itemId);
  all[postId] = { done: [...done], at: Date.now() };
  const kept = Object.entries(all)
    .sort((a, b) => (b[1]?.at || 0) - (a[1]?.at || 0))
    .slice(0, MAX_POSTS);
  try {
    localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(kept)));
  } catch {
    // Storage full or blocked: the checklist just won't be remembered.
  }
  return done;
}
