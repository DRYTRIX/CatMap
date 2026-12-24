import { useTranslation } from "react-i18next";

/** "Missing" / "Found cat" badge for open missing and found-cat posts. */
export default function KindBadge({ kind, status, small = true }) {
  const { t } = useTranslation();
  if (status === "found") return null;
  const size = small ? " kind-badge--sm" : "";
  if (kind === "missing") {
    return <span className={`kind-badge kind-badge--missing${size}`}>{t("sighting.missingBadge")}</span>;
  }
  if (kind === "found") {
    return <span className={`kind-badge kind-badge--foundcat${size}`}>{t("sighting.foundCatBadge")}</span>;
  }
  return null;
}
