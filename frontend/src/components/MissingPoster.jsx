import { forwardRef } from "react";
import BrandMark from "./BrandMark";

// Fixed A4 portrait canvas at ~96dpi (794x1123 ≈ 210x297mm). The node is
// rasterised at this exact size and dropped full-page into the PDF, so the
// aspect ratio must stay 794:1123. Styles are inline on purpose: the poster is
// a print artifact and must always render light, never inheriting app theme.
const A4_W = 794;
const A4_H = 1123;
const AMBER = "#f2b33d";
const INK = "#1b2440";
const RED = "#c8372d";
const GREEN = "#2e7d4f";

// Vertical budget (A4_H minus padding/border ≈ 1081px). Text blocks have a
// fixed size (flexShrink 0). The photo is 380px but gives up height (down to
// 280px) when optional parts need room; the map takes whatever is left over.
// Tear-off strips replace the map.
const S = {
  page: {
    width: A4_W,
    height: A4_H,
    boxSizing: "border-box",
    background: "#ffffff",
    color: INK,
    fontFamily: "'Inter Variable', 'Segoe UI', system-ui, -apple-system, Arial, sans-serif",
    display: "flex",
    flexDirection: "column",
    padding: "30px 36px 0",
    border: `6px solid ${INK}`,
    overflow: "hidden",
  },
  fixed: { flexShrink: 0 },
  banner: {
    flexShrink: 0,
    background: RED,
    color: "#ffffff",
    textAlign: "center",
    fontFamily: "'Bricolage Grotesque Variable', 'Inter Variable', system-ui, sans-serif",
    fontWeight: 800,
    fontSize: 64,
    letterSpacing: 4,
    lineHeight: 1.05,
    padding: "8px 0",
    borderRadius: 8,
  },
  name: {
    flexShrink: 0,
    textAlign: "center",
    fontFamily: "'Bricolage Grotesque Variable', 'Inter Variable', system-ui, sans-serif",
    fontWeight: 800,
    fontSize: 40,
    lineHeight: 1.15,
    margin: "10px 0 6px",
  },
  photoWrap: {
    flex: "0 1 380px",
    minHeight: 280,
    width: "100%",
    marginBottom: 12,
    background: "#f3ecdc",
    borderRadius: 10,
    overflow: "hidden",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    border: `2px solid #e7dfcc`,
  },
  photo: { width: "100%", height: "100%", objectFit: "cover" },
  photoPlaceholder: { color: "#7a7f99", fontSize: 22 },
  detailGrid: {
    flexShrink: 0,
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "4px 20px",
    fontSize: 19,
    lineHeight: 1.3,
    marginBottom: 8,
  },
  detailFull: { gridColumn: "1 / -1" },
  label: { fontWeight: 700, color: "#4d5574" },
  desc: {
    flexShrink: 0,
    fontSize: 19,
    lineHeight: 1.35,
    marginBottom: 10,
    display: "-webkit-box",
    WebkitLineClamp: 3,
    WebkitBoxOrient: "vertical",
    overflow: "hidden",
  },
  // Takes the leftover height (may be small; hidden entirely with tear-offs).
  mapWrap: { flex: "1 1 0", minHeight: 0, marginBottom: 10, overflow: "hidden", borderRadius: 10 },
  map: { width: "100%", height: "100%", objectFit: "cover", border: "2px solid #e7dfcc", borderRadius: 10 },
  spacer: { flex: "1 1 0", minHeight: 0 },
  reward: {
    flexShrink: 0,
    background: AMBER,
    color: INK,
    fontWeight: 800,
    fontSize: 26,
    textAlign: "center",
    padding: "8px 0",
    borderRadius: 8,
    marginBottom: 10,
  },
  footer: {
    flexShrink: 0,
    display: "flex",
    alignItems: "center",
    gap: 20,
    borderTop: `3px solid ${INK}`,
    paddingTop: 12,
  },
  contactBlock: { flex: 1, minWidth: 0 },
  contactHeading: { fontWeight: 800, fontSize: 22, marginBottom: 4 },
  contactValue: { fontSize: 28, fontWeight: 800, color: RED, wordBreak: "break-word" },
  qr: { width: 140, height: 140, display: "block" },
  qrCaption: { fontSize: 12, textAlign: "center", color: "#4d5574", maxWidth: 150, marginTop: 2 },
  brand: {
    flexShrink: 0,
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    fontSize: 12,
    color: "#666c88",
    margin: "8px 0",
    letterSpacing: 2,
  },
  // Tear-off strips: cut along the dashed lines, people take one with them.
  tearRow: {
    flexShrink: 0,
    display: "flex",
    height: 136,
    margin: "0 -36px",
    borderTop: "2px dashed #666c88",
  },
  tear: {
    flex: 1,
    borderLeft: "2px dashed #7a7f99",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  // Fixed width = the strip's height once rotated; very long contacts wrap.
  tearText: {
    flexShrink: 0,
    width: 124,
    transform: "rotate(-90deg)",
    textAlign: "center",
    lineHeight: 1.2,
    overflowWrap: "anywhere",
  },
  tearName: { fontSize: 12, fontWeight: 700, color: "#4d5574" },
  tearPhone: { fontSize: 14, fontWeight: 800, color: INK },
};

const TEAR_OFFS = 9;
// Rotated text runs along the strip's height (136px, minus a margin).
const TEAR_TEXT_PX = 124;

/** Font size that fits `text` on one rotated strip line (≈0.6em per glyph). */
export function tearFontSize(text, max) {
  const fit = TEAR_TEXT_PX / (Math.max(1, text.length) * 0.6);
  return Math.max(8, Math.min(max, Math.floor(fit)));
}

/**
 * Presentational-only missing-cat poster. All strings arrive pre-formatted and
 * localised; image props must be data URLs so the node can be rasterised
 * without tainting the canvas.
 */
const MissingPoster = forwardRef(function MissingPoster(props, ref) {
  const {
    t,
    catName,
    description,
    colorLabel,
    lastSeenLabel,
    address,
    coords,
    contact,
    photoDataUrl,
    qrDataUrl,
    mapDataUrl,
    reward,
    phone,
    answersTo,
    tearOffs,
    found = false,
  } = props;
  // A strip needs something to call: the extra phone, else the post's contact.
  const tearContact = (phone || contact || "").trim();
  const showTears = Boolean(tearOffs && tearContact);
  const banner = found ? t("poster.bannerFound") : t("poster.banner");
  const named = catName
    ? t(found ? "poster.tearNameFound" : "poster.tearName", { name: catName })
    : "";
  const tearLabel = named && named.length <= 22 ? named : banner;

  return (
    <div ref={ref} style={S.page}>
      <div style={{ ...S.banner, ...(found ? { background: GREEN } : null) }}>
        {banner}
      </div>

      {catName && <div style={S.name}>{catName}</div>}

      <div style={S.photoWrap}>
        {photoDataUrl ? (
          <img src={photoDataUrl} alt={catName || "cat"} style={S.photo} />
        ) : (
          <span style={S.photoPlaceholder}><BrandMark size={96} /></span>
        )}
      </div>

      <div style={S.detailGrid}>
        {lastSeenLabel && (
          <div style={S.detailFull}>
            <span style={S.label}>{found ? t("poster.foundOn") : t("poster.lastSeen")}: </span>
            {lastSeenLabel}
          </div>
        )}
        {colorLabel && (
          <div>
            <span style={S.label}>{t("poster.color")}: </span>
            {colorLabel}
          </div>
        )}
        {answersTo && (
          <div>
            <span style={S.label}>{t("poster.answersTo")}: </span>
            {answersTo}
          </div>
        )}
        {address && (
          <div style={S.detailFull}>
            <span style={S.label}>{t("poster.area")}: </span>
            {address}
          </div>
        )}
        {/* Coordinates only when there's no address to read; the QR has the spot. */}
        {coords && !address && (
          <div style={S.detailFull}>
            <span style={S.label}>{t("poster.coords")}: </span>
            {coords}
          </div>
        )}
      </div>

      {description && <div style={S.desc}>{description}</div>}

      {mapDataUrl && !showTears ? (
        <div style={S.mapWrap}>
          <img src={mapDataUrl} alt="" style={S.map} />
        </div>
      ) : (
        <div style={S.spacer} />
      )}

      {reward && (
        <div style={S.reward}>
          {t("poster.reward")}: {reward}
        </div>
      )}

      <div style={S.footer}>
        <div style={S.contactBlock}>
          <div style={S.contactHeading}>{t("poster.contactHeading")}</div>
          {contact && <div style={S.contactValue}>{contact}</div>}
          {phone && <div style={S.contactValue}>{phone}</div>}
        </div>
        {qrDataUrl && (
          <div style={{ textAlign: "center" }}>
            <img src={qrDataUrl} alt="QR code" style={S.qr} />
            <div style={S.qrCaption}>{t("poster.scanCaption")}</div>
          </div>
        )}
      </div>

      <div style={S.brand}>
        <BrandMark size={18} /> CatMap · catmap.drytrix.com
      </div>

      {showTears && (
        <div style={S.tearRow} data-testid="tear-offs">
          {Array.from({ length: TEAR_OFFS }, (_, i) => (
            <div key={i} style={{ ...S.tear, ...(i === 0 ? { borderLeft: "none" } : null) }}>
              <div style={S.tearText}>
                <div style={{ ...S.tearName, fontSize: tearFontSize(tearLabel, 12) }}>
                  {tearLabel}
                </div>
                <div style={{ ...S.tearPhone, fontSize: tearFontSize(tearContact, 14) }}>
                  {tearContact}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
});

export default MissingPoster;
