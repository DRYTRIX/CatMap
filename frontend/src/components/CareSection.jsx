import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faTrashCan } from "@fortawesome/free-solid-svg-icons";
import { addCareEntry, deleteCareEntry, fetchCare, setCaretaker } from "../api";
import { getSessionToken } from "../lib/session";
import { timeAgo } from "../lib/time";
import { track } from "../analytics";
import { useToast } from "./Toast";

export const CARE_KINDS = ["fed", "vet", "neutered", "vaccinated", "medicine", "note"];
export const CARE_ICONS = {
  fed: "🍽️",
  vet: "🩺",
  neutered: "✂️",
  vaccinated: "💉",
  medicine: "💊",
  note: "📝",
};

/**
 * Caretakers of a (community) cat and their shared care log. Anyone can read
 * it; signed-in users can become a caretaker, and caretakers add entries.
 */
export default function CareSection({ catId, onOpenAccount, onFollowChanged }) {
  const { t } = useTranslation();
  const toast = useToast();
  const [care, setCare] = useState(null);
  const [kind, setKind] = useState("fed");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const signedIn = Boolean(getSessionToken());

  const load = useCallback(
    (signal) =>
      fetchCare(catId, signal)
        .then(setCare)
        .catch(() => {}),
    [catId],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  async function run(action, success) {
    setBusy(true);
    try {
      await action();
      if (success) toast.success(success);
      await load();
    } catch (e) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  }

  function toggleCaretaker(on) {
    track(on ? "caretaker_join" : "caretaker_leave");
    // Becoming a caretaker also follows the cat: refresh the Watch button.
    run(async () => {
      await setCaretaker(catId, on);
      if (on) onFollowChanged?.();
    }, on ? t("care.joined") : null);
  }

  function onAdd(e) {
    e.preventDefault();
    if (kind === "note" && !note.trim()) return;
    track("care_log_add", { kind });
    run(async () => {
      await addCareEntry(catId, { kind, note });
      setNote("");
    }, t("care.added"));
  }

  if (!care) return null;

  const fedAgo = care.last_fed_at ? timeAgo(care.last_fed_at) : null;

  return (
    <section className="care-section" aria-labelledby="care-title">
      <h3 id="care-title">{t("care.title")}</h3>
      <p className="hint">
        {care.caretakers_count > 0
          ? t("care.caretakers", { count: care.caretakers_count })
          : t("care.noCaretakers")}
        {fedAgo && <> · {t("care.lastFed", { ago: fedAgo })}</>}
      </p>

      {!care.is_caretaker &&
        (signedIn ? (
          <button
            type="button"
            className="btn btn-ghost btn-block"
            onClick={() => toggleCaretaker(true)}
            disabled={busy}
          >
            🧡 {t("care.become")}
          </button>
        ) : (
          <button type="button" className="btn btn-ghost btn-block" onClick={onOpenAccount}>
            🧡 {t("care.signIn")}
          </button>
        ))}

      {care.is_caretaker && (
        <form className="care-form" onSubmit={onAdd}>
          <div className="care-kinds" role="radiogroup" aria-label={t("care.kindLabel")}>
            {CARE_KINDS.map((k) => (
              <button
                key={k}
                type="button"
                role="radio"
                aria-checked={kind === k}
                className={`care-chip ${kind === k ? "is-active" : ""}`}
                onClick={() => setKind(k)}
              >
                <span aria-hidden="true">{CARE_ICONS[k]} </span>
                {t(`care.kinds.${k}`)}
              </button>
            ))}
          </div>
          <label className="sr-only" htmlFor="care-note">
            {t("care.notePlaceholder")}
          </label>
          <input
            id="care-note"
            type="text"
            maxLength={280}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={kind === "note" ? t("care.noteRequired") : t("care.notePlaceholder")}
            required={kind === "note"}
          />
          <div className="row">
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {t("care.add")}
            </button>
            <button
              type="button"
              className="link-btn"
              onClick={() => toggleCaretaker(false)}
              disabled={busy}
            >
              {t("care.leave")}
            </button>
          </div>
        </form>
      )}

      {care.log.length > 0 && (
        <ul className="care-log">
          {care.log.map((e) => (
            <li key={e.id}>
              <span className="care-log-icon" aria-hidden="true">
                {CARE_ICONS[e.kind] || "📝"}
              </span>
              <div className="care-log-body">
                <strong>{t(`care.kinds.${e.kind}`, { defaultValue: e.kind })}</strong>
                {e.note && <span> — {e.note}</span>}
                <div className="care-log-meta">
                  {timeAgo(e.created_at)}
                  {e.by_me && <> · {t("care.byYou")}</>}
                </div>
              </div>
              {e.by_me && (
                <button
                  type="button"
                  className="icon-btn"
                  aria-label={t("care.delete")}
                  onClick={() => run(() => deleteCareEntry(catId, e.id))}
                  disabled={busy}
                >
                  <FontAwesomeIcon icon={faTrashCan} />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
