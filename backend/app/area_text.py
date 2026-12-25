"""Wording and styling of the public area pages (/lost-cats), in the app's four languages."""

# ruff: noqa: E501  (sentences and CSS read better unwrapped)

MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "nl": "jan feb mrt apr mei jun jul aug sep okt nov dec".split(),
    "fr": "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split(),
    "de": "Jan. Feb. März Apr. Mai Juni Juli Aug. Sep. Okt. Nov. Dez.".split(),
}

COUNTRIES = {
    "be": {"en": "Belgium", "nl": "België", "fr": "Belgique", "de": "Belgien"},
    "nl": {"en": "Netherlands", "nl": "Nederland", "fr": "Pays-Bas", "de": "Niederlande"},
    "fr": {"en": "France", "nl": "Frankrijk", "fr": "France", "de": "Frankreich"},
    "de": {"en": "Germany", "nl": "Duitsland", "fr": "Allemagne", "de": "Deutschland"},
    "lu": {"en": "Luxembourg", "nl": "Luxemburg", "fr": "Luxembourg", "de": "Luxemburg"},
    "gb": {"en": "United Kingdom", "nl": "Verenigd Koninkrijk", "fr": "Royaume-Uni", "de": "Vereinigtes Königreich"},
    "es": {"en": "Spain", "nl": "Spanje", "fr": "Espagne", "de": "Spanien"},
}

T = {
    "en": {
        "title": "Lost and found cats in {place}",
        "index_title": "Lost and found cats by town",
        "index_intro": "Missing cats, sightings and reunions near you. Pick your town.",
        "meta": "{missing} missing and {spotted} recently spotted cats in {place}. See them on the map, report a sighting or a missing cat. Free, no account needed.",
        "intro": "CatMap is a free map of cats seen around {place}: missing cats, cats spotted outside, and cats that made it home.",
        "stat_missing": "missing now",
        "stat_spotted": "spotted in the last 60 days",
        "stat_reunited": "reunited",
        "open_map": "Open the map of {place}",
        "report_missing": "Report a missing cat",
        "report_sighting": "I saw a cat",
        "missing_now": "Missing in {place}",
        "missing_since": "Missing since {date}",
        "spotted": "Recently spotted",
        "seen_on": "Seen {date}",
        "reunited": "Back home",
        "tips_title": "Is your cat missing in {place}?",
        "tips": [
            "Search close to home first, at dusk and at night when it's quiet. Most cats are found within a few hundred metres.",
            "Ask neighbours to check sheds, garages and cellars: cats often get shut in.",
            "Post your cat on CatMap: people nearby get an alert, and you're told when a similar cat is spotted.",
            "Print a poster with tear-off strips, and call local shelters, vets and the municipality.",
        ],
        "found_here": "Found in {place}, looking for their owner",
        "found_on": "Found {date}",
        "report_found": "I found a cat",
        "found_cat": "Found cat",
        "nearby": "Nearby towns",
        "all_towns": "All towns",
        "cats": "{n} cats",
        "cat": "1 cat",
        "unnamed": "Missing cat",
        "a_cat": "Cat",
        "osm": "Place names © OpenStreetMap contributors",
    },
    "nl": {
        "title": "Vermiste en gevonden katten in {place}",
        "index_title": "Vermiste en gevonden katten per gemeente",
        "index_intro": "Vermiste katten, meldingen en herenigingen bij jou in de buurt. Kies je gemeente.",
        "meta": "{missing} vermiste en {spotted} recent geziene katten in {place}. Bekijk ze op de kaart, meld een kat of een vermiste kat. Gratis, zonder account.",
        "intro": "CatMap is een gratis kaart van katten in {place}: vermiste katten, katten die buiten gezien zijn en katten die weer thuis zijn.",
        "stat_missing": "nu vermist",
        "stat_spotted": "gezien in de laatste 60 dagen",
        "stat_reunited": "herenigd",
        "open_map": "Open de kaart van {place}",
        "report_missing": "Meld een vermiste kat",
        "report_sighting": "Ik zag een kat",
        "missing_now": "Vermist in {place}",
        "missing_since": "Vermist sinds {date}",
        "spotted": "Recent gezien",
        "seen_on": "Gezien op {date}",
        "reunited": "Weer thuis",
        "tips_title": "Is je kat vermist in {place}?",
        "tips": [
            "Zoek eerst dicht bij huis, bij schemering en 's nachts als het stil is. De meeste katten worden binnen een paar honderd meter gevonden.",
            "Vraag buren om schuren, garages en kelders te controleren: katten raken vaak opgesloten.",
            "Zet je kat op CatMap: mensen in de buurt krijgen een melding, en jij hoort het als er een gelijkaardige kat gezien wordt.",
            "Print een affiche met afscheurstrookjes en bel asielen, dierenartsen en de gemeente.",
        ],
        "found_here": "Gevonden in {place}, op zoek naar hun baasje",
        "found_on": "Gevonden op {date}",
        "report_found": "Ik heb een kat gevonden",
        "found_cat": "Gevonden kat",
        "nearby": "Gemeenten in de buurt",
        "all_towns": "Alle gemeenten",
        "cats": "{n} katten",
        "cat": "1 kat",
        "unnamed": "Vermiste kat",
        "a_cat": "Kat",
        "osm": "Plaatsnamen © OpenStreetMap-bijdragers",
    },
    "fr": {
        "title": "Chats perdus et trouvés à {place}",
        "index_title": "Chats perdus et trouvés par commune",
        "index_intro": "Chats perdus, signalements et retrouvailles près de chez vous. Choisissez votre commune.",
        "meta": "{missing} chats perdus et {spotted} chats vus récemment à {place}. Voyez-les sur la carte, signalez un chat ou un chat perdu. Gratuit, sans compte.",
        "intro": "CatMap est une carte gratuite des chats vus à {place} : chats perdus, chats aperçus dehors et chats rentrés à la maison.",
        "stat_missing": "perdus en ce moment",
        "stat_spotted": "vus ces 60 derniers jours",
        "stat_reunited": "retrouvés",
        "open_map": "Ouvrir la carte de {place}",
        "report_missing": "Signaler un chat perdu",
        "report_sighting": "J'ai vu un chat",
        "missing_now": "Perdus à {place}",
        "missing_since": "Perdu depuis le {date}",
        "spotted": "Vus récemment",
        "seen_on": "Vu le {date}",
        "reunited": "Rentrés à la maison",
        "tips_title": "Votre chat a disparu à {place} ?",
        "tips": [
            "Cherchez d'abord près de chez vous, au crépuscule et la nuit quand c'est calme. La plupart des chats sont retrouvés à quelques centaines de mètres.",
            "Demandez aux voisins de vérifier abris de jardin, garages et caves : les chats s'y retrouvent souvent enfermés.",
            "Publiez votre chat sur CatMap : les gens autour reçoivent une alerte, et vous êtes prévenu si un chat ressemblant est vu.",
            "Imprimez une affiche avec languettes et appelez refuges, vétérinaires et la commune.",
        ],
        "found_here": "Trouvés à {place}, en attente de leur propriétaire",
        "found_on": "Trouvé le {date}",
        "report_found": "J'ai trouvé un chat",
        "found_cat": "Chat trouvé",
        "nearby": "Communes voisines",
        "all_towns": "Toutes les communes",
        "cats": "{n} chats",
        "cat": "1 chat",
        "unnamed": "Chat perdu",
        "a_cat": "Chat",
        "osm": "Noms de lieux © contributeurs OpenStreetMap",
    },
    "de": {
        "title": "Vermisste und gefundene Katzen in {place}",
        "index_title": "Vermisste und gefundene Katzen nach Ort",
        "index_intro": "Vermisste Katzen, Sichtungen und Wiedersehen in deiner Nähe. Wähle deinen Ort.",
        "meta": "{missing} vermisste und {spotted} kürzlich gesehene Katzen in {place}. Sieh sie auf der Karte, melde eine Sichtung oder eine vermisste Katze. Kostenlos, ohne Konto.",
        "intro": "CatMap ist eine kostenlose Karte der Katzen in {place}: vermisste Katzen, draußen gesehene Katzen und Katzen, die wieder zu Hause sind.",
        "stat_missing": "aktuell vermisst",
        "stat_spotted": "in den letzten 60 Tagen gesehen",
        "stat_reunited": "wiedervereint",
        "open_map": "Karte von {place} öffnen",
        "report_missing": "Vermisste Katze melden",
        "report_sighting": "Ich habe eine Katze gesehen",
        "missing_now": "Vermisst in {place}",
        "missing_since": "Vermisst seit {date}",
        "spotted": "Kürzlich gesehen",
        "seen_on": "Gesehen am {date}",
        "reunited": "Wieder zu Hause",
        "tips_title": "Wird deine Katze in {place} vermisst?",
        "tips": [
            "Such zuerst in der Nähe, in der Dämmerung und nachts, wenn es ruhig ist. Die meisten Katzen werden wenige hundert Meter entfernt gefunden.",
            "Bitte Nachbarn, Schuppen, Garagen und Keller zu prüfen: Katzen werden oft eingesperrt.",
            "Stell deine Katze auf CatMap: Menschen in der Nähe werden benachrichtigt, und du erfährst, wenn eine ähnliche Katze gesehen wird.",
            "Drucke ein Plakat mit Abreißstreifen und rufe Tierheime, Tierärzte und die Gemeinde an.",
        ],
        "found_here": "Gefunden in {place}, auf der Suche nach ihrem Zuhause",
        "found_on": "Gefunden am {date}",
        "report_found": "Ich habe eine Katze gefunden",
        "found_cat": "Gefundene Katze",
        "nearby": "Orte in der Nähe",
        "all_towns": "Alle Orte",
        "cats": "{n} Katzen",
        "cat": "1 Katze",
        "unnamed": "Vermisste Katze",
        "a_cat": "Katze",
        "osm": "Ortsnamen © OpenStreetMap-Mitwirkende",
    },
}

CSS = """
:root{--ink:#0f172a;--muted:#475569;--amber:#f59e0b;--bg:#fffbeb;--line:#e2e8f0}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:#fff}
.top{padding:12px 20px;border-bottom:1px solid var(--line);background:var(--bg)}
.brand{font-weight:800;color:var(--ink);text-decoration:none;font-size:18px}
main{max-width:860px;margin:0 auto;padding:20px}
h1{font-size:clamp(1.6rem,4vw,2.2rem);line-height:1.2;margin:.2em 0 .3em}
h2{margin:1.6em 0 .6em;font-size:1.25rem}
.lead{color:var(--muted);font-size:1.05rem;margin-top:0}
.crumbs{margin:0;font-size:14px;color:var(--muted)}.crumbs a{color:inherit}
.stats{display:flex;flex-wrap:wrap;gap:8px;list-style:none;padding:0;margin:16px 0}
.stats li{background:var(--bg);border-radius:12px;padding:8px 14px;color:var(--muted)}
.stats b{color:var(--ink);font-size:1.3rem;margin-right:4px}
.cta{display:flex;flex-wrap:wrap;gap:8px}
.btn{display:inline-block;padding:10px 16px;border-radius:12px;border:1px solid var(--line);color:var(--ink);text-decoration:none;font-weight:700}
.btn.primary{background:var(--amber);border-color:var(--amber)}
.cards{list-style:none;padding:0;margin:0;display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}
.card{display:flex;gap:12px;padding:10px;border:1px solid var(--line);border-radius:14px;color:inherit;text-decoration:none;height:100%}
.card:hover,.card:focus-visible{border-color:var(--amber)}
.card img{width:96px;height:96px;object-fit:cover;border-radius:10px;flex-shrink:0;background:#f1f5f9}
.card span{display:flex;flex-direction:column;min-width:0}.card small{color:var(--muted)}
.card p{margin:4px 0 0;font-size:14px;color:var(--muted);overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
.card .quote{font-style:italic}
.tips{padding-left:1.2em}.tips li{margin:.4em 0}
.towns{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}
.towns li{border:1px solid var(--line);border-radius:999px;padding:4px 12px}
.towns a{color:var(--ink);font-weight:600}.towns small{color:var(--muted)}
footer{max-width:860px;margin:30px auto;padding:0 20px 30px;color:var(--muted);font-size:14px}
footer a{color:inherit}.osm{font-size:12px}
a:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
"""
