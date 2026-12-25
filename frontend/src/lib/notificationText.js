// Inbox notifications are stored with English title/body written by the
// server (push and email use those). The inbox renders them in the user's
// language from the type and payload instead, falling back to the stored text
// for types this build doesn't know yet.

const NEARBY = new Set(["missing_nearby", "sighting_nearby", "found_nearby"]);

function clean(value) {
  return typeof value === "string" ? value.trim() : "";
}

export function notificationText(type, payload, t, i18n) {
  const p = payload || {};
  const base = `notifications.types.${type}`;
  if (!i18n.exists(`${base}.title`)) {
    return { title: p.title || type, body: p.body || "" };
  }
  const name = clean(p.cat_name);

  switch (type) {
    case "comment_posted":
      return {
        title: t(p.kind === "missing" ? `${base}.titleMissing` : `${base}.title`),
        body: t(`${base}.body`),
      };
    case "photo_added":
      return { title: t(`${base}.title`), body: t(`${base}.body`, { count: Number(p.photo_count) || 1 }) };
    case "private_tip":
      // The tip itself is the useful part; it's the sender's own words.
      return { title: t(`${base}.title`), body: clean(p.message).slice(0, 120) || t(`${base}.body`) };
    case "cat_sighting":
      return {
        title: name ? t(`${base}.titleNamed`, { name }) : t(`${base}.title`),
        body: t(`${base}.body`),
      };
    case "search_help": {
      const kind = clean(p.search_kind);
      const bodyKey = `${base}.body_${kind}`;
      return {
        title: name ? t(`${base}.titleNamed`, { name }) : t(`${base}.title`),
        body: kind && i18n.exists(bodyKey) ? t(bodyKey) : t(`${base}.body`),
      };
    }
    case "missing_reminder":
      return {
        title: t(`${base}.title`),
        body: name ? t(`${base}.bodyNamed`, { name }) : t(`${base}.body`),
      };
    case "cat_merge_suggested":
      return {
        title: t(`${base}.title`),
        body: t(`${base}.body`, {
          name: name || t(`${base}.yourCat`),
          other: clean(p.other_name) || t(`${base}.anotherProfile`),
        }),
      };
    case "missing_match": {
      const distance = Number(p.distance_km) || 0;
      if (p.found) {
        // Someone has the cat safe: its own wording, look-alike or not.
        const f = p.looks_alike ? "FoundLookalike" : "Found";
        return {
          title: name ? t(`${base}.title${f}Named`, { name }) : t(`${base}.title${f}`),
          body: name
            ? t(`${base}.bodyFoundNamed`, { name, distance })
            : t(`${base}.bodyFound`, { distance }),
        };
      }
      // A photo match gets "looks like" wording (older payloads: plain).
      const v = p.looks_alike ? "Lookalike" : "";
      return {
        title: name ? t(`${base}.title${v}Named`, { name }) : t(`${base}.title${v}`),
        body: name
          ? t(`${base}.body${v}Named`, { name, distance })
          : t(`${base}.body${v}`, { distance }),
      };
    }
    default:
      if (NEARBY.has(type)) {
        // Newer payloads carry the poster's description separately; older ones
        // only have the English body, which is either that text or a default.
        const description = "description" in p ? clean(p.description) : clean(p.body);
        return { title: t(`${base}.title`), body: description || t(`${base}.body`) };
      }
      return { title: t(`${base}.title`), body: t(`${base}.body`) };
  }
}
