import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faShare, faXmark } from "@fortawesome/free-solid-svg-icons";
import Modal from "./Modal";
import SafetyTips from "./SafetyTips";
import SupportCard from "./SupportCard";
import BrandMark from "./BrandMark";

/**
 * Shown once, right after a post is closed with a happy ending: the owner
 * marked their missing cat as home, or a finder returned a found cat.
 */
export default function ReunionCelebration({ name, finder = false, onShare, onClose }) {
  const { t } = useTranslation();
  const who = finder ? "finder" : "owner";

  return (
    <Modal onClose={onClose} labelledBy="reunion-title" className="sheet reunion-sheet">
      <div className="wizard-head">
        <h2 id="reunion-title">
          {name ? t(`reunion.${who}.titleNamed`, { name }) : t(`reunion.${who}.title`)}
        </h2>
        <button className="icon-btn" aria-label={t("common.close")} onClick={onClose}>
          <FontAwesomeIcon icon={faXmark} />
        </button>
      </div>
      <div className="reunion-hero" aria-hidden="true">
        <BrandMark size={72} />
      </div>
      <p className="reunion-text">{t(`reunion.${who}.text`)}</p>
      {onShare && (
        <button type="button" className="btn btn-ghost btn-block reunion-share" onClick={onShare}>
          <FontAwesomeIcon icon={faShare} /> {t("reunion.share")}
        </button>
      )}
      <SupportCard placement={`reunion_${who}`} message={t("reunion.support")} />
      {!finder && <SafetyTips placement="reunion" title={t("safety.titleAfter")} />}
      <div className="reunion-actions">
        <button type="button" className="btn btn-primary btn-block" onClick={onClose}>
          {t("reunion.done")}
        </button>
      </div>
    </Modal>
  );
}
