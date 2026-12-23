import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faFilter, faXmark } from "@fortawesome/free-solid-svg-icons";

/**
 * Filters persist between visits, so make it obvious when some cats are
 * hidden: a chip on the map that opens the filters or clears them.
 */
export default function ActiveFiltersChip({ count, onOpen, onClear }) {
  const { t } = useTranslation();
  if (!count) return null;
  return (
    <div className="filters-chip" role="status">
      <button type="button" className="filters-chip-main" onClick={onOpen}>
        <FontAwesomeIcon icon={faFilter} aria-hidden="true" />{" "}
        {t("map.filtersOn", { count })}
      </button>
      <button
        type="button"
        className="filters-chip-clear"
        onClick={onClear}
        aria-label={t("map.clearFilters")}
        title={t("map.clearFilters")}
      >
        <FontAwesomeIcon icon={faXmark} aria-hidden="true" />
      </button>
    </div>
  );
}
