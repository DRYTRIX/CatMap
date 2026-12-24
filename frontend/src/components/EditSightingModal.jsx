import { useState } from "react";
import { useTranslation } from "react-i18next";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faXmark } from "@fortawesome/free-solid-svg-icons";
import { track } from "../analytics";
import { updateSighting } from "../api";
import { CAT_COLORS } from "../lib/filters";
import { fromLocalInput, isSeenInputValid, seenInputBounds, toLocalInput } from "../lib/seenAt";
import Modal from "./Modal";
import SegmentedControl from "./SegmentedControl";
import LocationPicker from "./LocationPicker";
import { useToast } from "./Toast";

const TRI_STATE_KEYS = [
  { value: "", labelKey: "common.unknown" },
  { value: "true", labelKey: "common.yes" },
  { value: "false", labelKey: "common.no" },
];

function boolToTri(value) {
  if (value === true) return "true";
  if (value === false) return "false";
  return "";
}

/**
 * Edit a sighting's description, attributes, and location (creator-only).
 *
 * Props: data (current SightingDetail), onClose, onSaved(updatedDetail).
 */
export default function EditSightingModal({ data, onClose, onSaved }) {
  const { t } = useTranslation();
  const toast = useToast();
  const isMissing = data.kind === "missing";
  const isFoundCat = data.kind === "found";
  // Missing and found posts have a name and a contact to edit.
  const hasContact = isMissing || isFoundCat;
  const [description, setDescription] = useState(data.description || "");
  const [catName, setCatName] = useState(data.cat_name || "");
  const [contact, setContact] = useState(data.contact || "");
  const [contactPublic, setContactPublic] = useState(Boolean(data.contact_public));
  const [color, setColor] = useState(data.color || "");
  const [isEarTipped, setIsEarTipped] = useState(boolToTri(data.is_ear_tipped));
  const [isStray, setIsStray] = useState(boolToTri(data.is_stray));
  const [location, setLocation] = useState({ lat: data.lat, lng: data.lng });
  const [saving, setSaving] = useState(false);
  const initialSeen = data.seen_at ? toLocalInput(new Date(data.seen_at)) : "";
  const [seenAt, setSeenAt] = useState(initialSeen);
  // Can't be seen after it was posted (that is the default: empty).
  const postedAt = new Date(data.created_at);
  const seenMax = toLocalInput(postedAt);
  const seenValid =
    isSeenInputValid(seenAt) && (!seenAt || new Date(seenAt).getTime() <= postedAt.getTime() + 60e3);

  const triStateOptions = TRI_STATE_KEYS.map((o) => ({
    value: o.value,
    label: t(o.labelKey),
  }));

  async function onSubmit() {
    setSaving(true);
    try {
      const fields = { description, color };
      if (location?.lat != null && location?.lng != null) {
        fields.lat = location.lat;
        fields.lng = location.lng;
      }
      if (hasContact) {
        fields.cat_name = catName;
        fields.contact = contact;
        fields.contact_public = contactPublic;
      }
      if (seenAt !== initialSeen) {
        // Empty = "when posted"; the API stores a time at/after posting as that.
        fields.seen_at = seenAt ? fromLocalInput(seenAt) : data.created_at;
      }
      if (isEarTipped !== "") fields.is_ear_tipped = isEarTipped;
      if (isStray !== "") fields.is_stray = isStray;

      const updated = await updateSighting(data.id, fields);
      track("sighting_edit");
      toast.success(t("sighting.editSuccess"));
      onSaved(updated);
    } catch (e) {
      toast.error(e.message);
      setSaving(false);
    }
  }

  return (
    <Modal onClose={onClose} labelledBy="edit-title" className="sheet">
      <div className="sheet-handle" aria-hidden="true" />
      <div className="wizard-head">
        <h2 id="edit-title">✏️ {t("sighting.editTitle")}</h2>
        <button className="icon-btn" aria-label={t("common.close")} onClick={onClose}>
          <FontAwesomeIcon icon={faXmark} />
        </button>
      </div>

      <div className="field">
        <label htmlFor="edit-desc">{t("addSighting.description")}</label>
        <textarea
          id="edit-desc"
          placeholder={t("addSighting.descriptionPlaceholder")}
          value={description}
          maxLength={1000}
          onChange={(e) => setDescription(e.target.value)}
        />
        <p className="hint char-count">{description.length}/1000</p>
      </div>

      <div className="field">
        <label htmlFor="edit-seen-at">
          {isMissing
            ? t("addSighting.whenMissing")
            : isFoundCat
              ? t("addSighting.whenFound")
              : t("addSighting.when")}
        </label>
        <div className="row">
          <input
            id="edit-seen-at"
            type="datetime-local"
            value={seenAt}
            min={seenInputBounds().min}
            max={seenMax}
            aria-invalid={!seenValid}
            aria-describedby="edit-seen-at-hint"
            onChange={(e) => setSeenAt(e.target.value)}
          />
          {seenAt && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSeenAt("")}>
              {t("addSighting.whenPosted")}
            </button>
          )}
        </div>
        <p id="edit-seen-at-hint" className="hint">
          {seenValid ? t("addSighting.whenEditHint") : t("addSighting.whenInvalid")}
        </p>
      </div>

      <div className="field">
        <label>{t("sighting.editLocation")}</label>
        <LocationPicker value={location} onChange={setLocation} />
      </div>

      {hasContact && (
        <>
          <div className="field">
            <label htmlFor="edit-cat-name">
              {isFoundCat ? t("addSighting.catNameFound") : t("addSighting.catName")}
            </label>
            <input
              id="edit-cat-name"
              type="text"
              value={catName}
              maxLength={50}
              onChange={(e) => setCatName(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="edit-contact">
              {isFoundCat ? t("addSighting.contactFound") : t("addSighting.contact")}
            </label>
            <input
              id="edit-contact"
              type="text"
              value={contact}
              maxLength={200}
              onChange={(e) => setContact(e.target.value)}
            />
            <p className="hint">{t("addSighting.contactHint")}</p>
          </div>
          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={contactPublic}
              onChange={(e) => setContactPublic(e.target.checked)}
            />
            {t("addSighting.contactPublic")}
          </label>
        </>
      )}

      <div className="field">
        <label htmlFor="edit-color">{t("addSighting.color")}</label>
        <select id="edit-color" value={color} onChange={(e) => setColor(e.target.value)}>
          <option value="">{t("addSighting.colorUnknown")}</option>
          {CAT_COLORS.map((c) => (
            <option key={c} value={c}>
              {t(`addSighting.colors.${c}`)}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label>{t("addSighting.earTipped")}</label>
        <SegmentedControl
          name={t("addSighting.earTipped")}
          value={isEarTipped}
          options={triStateOptions}
          onChange={setIsEarTipped}
        />
      </div>

      <div className="field">
        <label>{t("addSighting.stray")}</label>
        <SegmentedControl
          name={t("addSighting.stray")}
          value={isStray}
          options={triStateOptions}
          onChange={setIsStray}
        />
      </div>

      <div className="row wizard-nav">
        <button className="btn btn-ghost btn-block" onClick={onClose} disabled={saving}>
          {t("common.cancel")}
        </button>
        <button className="btn btn-primary btn-block" onClick={onSubmit} disabled={saving || !seenValid}>
          {saving ? t("common.saving") : t("common.save")}
        </button>
      </div>
    </Modal>
  );
}
