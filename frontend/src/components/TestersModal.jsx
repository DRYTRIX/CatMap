import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faShare, faXmark } from "@fortawesome/free-solid-svg-icons";
import Modal from "./Modal";
import BrandMark from "./BrandMark";
import { track } from "../analytics";
import { shareLink } from "../lib/share";
import { useToast } from "./Toast";
import { PLAY_OPT_IN_URL, PLAY_STORE_URL, testerGroupUrl } from "../lib/testers";

const PAGE_URL = "https://catmap.drytrix.com/testers";

/**
 * "Help us launch CatMap on Android": how to join the closed test, step by
 * step. Reachable at /testers (redirects to ?screen=testers).
 */
export default function TestersModal({ onClose }) {
  const { t } = useTranslation();
  const toast = useToast();
  const group = testerGroupUrl();

  useEffect(() => {
    track("tester_page_view", { group: group ? "yes" : "no" });
  }, [group]);

  const steps = [
    group && { id: "group", url: group },
    { id: "optin", url: PLAY_OPT_IN_URL },
    { id: "install", url: PLAY_STORE_URL },
    { id: "keep" },
  ].filter(Boolean);

  async function share() {
    const method = await shareLink({ title: t("testers.shareTitle"), url: PAGE_URL });
    if (!method) return;
    track("tester_page_share", { method });
    if (method === "copied") toast.success(t("sighting.linkCopied"));
    if (method === "manual") toast.info(PAGE_URL);
  }

  return (
    <Modal onClose={onClose} labelledBy="testers-title" className="sheet testers-sheet">
      <div className="wizard-head">
        <h2 id="testers-title">{t("testers.title")}</h2>
        <button className="icon-btn" aria-label={t("common.close")} onClick={onClose}>
          <FontAwesomeIcon icon={faXmark} />
        </button>
      </div>
      <div className="testers-hero" aria-hidden="true">
        <BrandMark size={64} />
      </div>
      <p className="testers-intro">{t("testers.intro")}</p>
      <p className="testers-why">{t("testers.why")}</p>

      <ol className="testers-steps">
        {steps.map((step, i) => (
          <li key={step.id}>
            <span className="testers-num" aria-hidden="true">
              {i + 1}
            </span>
            <div>
              <strong>{t(`testers.steps.${step.id}.title`)}</strong>
              <p>{t(`testers.steps.${step.id}.text`)}</p>
              {step.url && (
                <a
                  className="btn btn-primary btn-sm"
                  href={step.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => track("tester_step", { step: step.id })}
                >
                  {t(`testers.steps.${step.id}.action`)}
                </a>
              )}
            </div>
          </li>
        ))}
      </ol>

      <p className="testers-note">{t("testers.note")}</p>
      <p className="testers-note">{t("testers.iphone")}</p>
      <button type="button" className="btn btn-ghost btn-block" onClick={share}>
        <FontAwesomeIcon icon={faShare} /> {t("testers.share")}
      </button>
    </Modal>
  );
}
