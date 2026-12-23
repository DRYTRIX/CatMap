/**
 * Display title for a sighting in lists and map labels: the cat's name when the
 * poster gave one, else the description, else a generic label for its kind.
 * Stray leading punctuation (e.g. ", grey tabby" when a name field was left
 * out of a "Name, description" entry) is trimmed from the description.
 */
export function sightingTitle(d, t) {
  const name = (d?.cat_name || "").trim();
  if (name) return name;
  const description = (d?.description || "").trim().replace(/^[\s,;:.·–—-]+/, "");
  if (description) return description;
  return d?.kind === "missing" ? t("sighting.titleMissing") : t("common.catSighting");
}
