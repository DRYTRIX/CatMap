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
  if (d?.kind === "missing") return t("sighting.titleMissing");
  if (d?.kind === "found") return t("sighting.titleFound");
  return t("common.catSighting");
}
