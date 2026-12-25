import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { CHECKLIST, getChecklist, setChecklistItem } from "../lib/checklist";
import { track } from "../analytics";

const GROUPS = ["now", "today", "later"];

/**
 * On the owner's own missing-cat post: the steps that find most lost cats,
 * in order, ticked off on this device. Poster and share open directly.
 */
export default function OwnerChecklist({ postId, onPoster, onShare }) {
  const { t } = useTranslation();
  const [done, setDone] = useState(() => getChecklist(postId));

  useEffect(() => setDone(getChecklist(postId)), [postId]);

  function toggle(id, value) {
    setDone(new Set(setChecklistItem(postId, id, value)));
    if (value) track("checklist_done", { step: id });
  }

  const count = CHECKLIST.filter((s) => done.has(s.id)).length;
  const actions = { poster: onPoster, share: onShare };

  return (
    <details className="owner-checklist" open={count < CHECKLIST.length}>
      <summary>
        <span className="owner-checklist-title">{t("checklist.title")}</span>
        <span className="owner-checklist-count">
          {t("checklist.progress", { done: count, total: CHECKLIST.length })}
        </span>
      </summary>
      <div
        className="owner-checklist-bar"
        role="progressbar"
        aria-label={t("checklist.title")}
        aria-valuemin={0}
        aria-valuemax={CHECKLIST.length}
        aria-valuenow={count}
      >
        <span style={{ width: `${(count / CHECKLIST.length) * 100}%` }} />
      </div>
      {GROUPS.map((group) => (
        <div key={group} className="owner-checklist-group">
          <h3>{t(`checklist.when.${group}`)}</h3>
          <ul>
            {CHECKLIST.filter((s) => s.when === group).map((step) => {
              const checked = done.has(step.id);
              const action = step.action && actions[step.action];
              return (
                <li key={step.id} className={checked ? "is-done" : ""}>
                  <label>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => toggle(step.id, e.target.checked)}
                    />
                    <span>
                      <strong>{t(`checklist.steps.${step.id}.title`)}</strong>
                      <small>{t(`checklist.steps.${step.id}.desc`)}</small>
                    </span>
                  </label>
                  {action && !checked && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => {
                        action();
                        toggle(step.id, true);
                      }}
                    >
                      {t(`checklist.steps.${step.id}.action`)}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </details>
  );
}
