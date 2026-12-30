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
        "safe_title": "Keep your cat safe",
        "safe": {"tracker": "A GPS tracker on a safety collar shows where your cat roams, and finds them fast if they don't come home.", "chip": "Check that the microchip is registered, with your current phone number. It's the first thing a vet or shelter checks.", "catflap": "A microchip cat flap only opens for your own cat, and can keep them in at night.", "tag": "A collar tag with your phone number lets a neighbour call you straight away."},
        "partner_default": {"tracker": "GPS trackers", "catflap": "Microchip cat flaps", "tag": "ID tags"},
        "partner_see": "See {name}",
        "partner_note": "Affiliate links: CatMap may earn a small commission, at no extra cost to you. It helps keep CatMap free.",
        "support": "CatMap is free and has no ads.",
        "support_link": "Buy us a coffee",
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
        "safe_title": "Hou je kat veilig",
        "safe": {"tracker": "Een gps-tracker aan een veiligheidshalsband toont waar je kat rondzwerft, en vindt ze snel terug als ze niet thuiskomen.", "chip": "Controleer of de chip geregistreerd is, met je huidige telefoonnummer. Dat is het eerste wat een dierenarts of asiel nakijkt.", "catflap": "Een kattenluik met chipherkenning gaat alleen open voor je eigen kat, en kan ze 's nachts binnenhouden.", "tag": "Een penning met je telefoonnummer aan de halsband laat een buur je meteen bellen."},
        "partner_default": {"tracker": "Gps-trackers", "catflap": "Kattenluiken met chip", "tag": "Naampenningen"},
        "partner_see": "Bekijk {name}",
        "partner_note": "Affiliatelinks: CatMap kan een kleine commissie krijgen, zonder extra kosten voor jou. Zo blijft CatMap gratis.",
        "support": "CatMap is gratis en zonder advertenties.",
        "support_link": "Trakteer ons op een koffie",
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
        "safe_title": "Protégez votre chat",
        "safe": {"tracker": "Un traceur GPS sur un collier de sécurité montre où votre chat se promène, et le retrouve vite s'il ne rentre pas.", "chip": "Vérifiez que la puce est enregistrée, avec votre numéro de téléphone actuel. C'est la première chose que vérifie un vétérinaire ou un refuge.", "catflap": "Une chatière à puce ne s'ouvre que pour votre chat, et peut le garder à l'intérieur la nuit.", "tag": "Une médaille avec votre numéro de téléphone permet à un voisin de vous appeler tout de suite."},
        "partner_default": {"tracker": "Traceurs GPS", "catflap": "Chatières à puce", "tag": "Médailles d'identité"},
        "partner_see": "Voir {name}",
        "partner_note": "Liens affiliés : CatMap peut toucher une petite commission, sans frais pour vous. Cela aide à garder CatMap gratuit.",
        "support": "CatMap est gratuit et sans publicité.",
        "support_link": "Offrez-nous un café",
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
        "safe_title": "So bleibt deine Katze sicher",
        "safe": {"tracker": "Ein GPS-Tracker am Sicherheitshalsband zeigt, wo deine Katze unterwegs ist, und findet sie schnell, wenn sie nicht heimkommt.", "chip": "Prüfe, ob der Mikrochip registriert ist, mit deiner aktuellen Telefonnummer. Das prüft ein Tierarzt oder Tierheim zuerst.", "catflap": "Eine Mikrochip-Katzenklappe öffnet sich nur für deine Katze und kann sie nachts drinnen lassen.", "tag": "Eine Marke mit deiner Telefonnummer am Halsband, und ein Nachbar kann dich sofort anrufen."},
        "partner_default": {"tracker": "GPS-Tracker", "catflap": "Mikrochip-Katzenklappen", "tag": "Adressanhänger"},
        "partner_see": "{name} ansehen",
        "partner_note": "Affiliate-Links: CatMap erhält eventuell eine kleine Provision, ohne Mehrkosten für dich. Das hilft, CatMap kostenlos zu halten.",
        "support": "CatMap ist kostenlos und werbefrei.",
        "support_link": "Spendier uns einen Kaffee",
    },
}

CSS = """
:root{--ink:#1b2440;--muted:#4d5574;--amber:#f2b33d;--bg:#fbf6ec;--line:#e7dfcc}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:#fffdf8}
.top{padding:12px 20px;border-bottom:1px solid var(--line);background:var(--bg)}
.brand{display:inline-flex;align-items:center;gap:8px;font-weight:800;color:var(--ink);text-decoration:none;font-size:19px;letter-spacing:-.01em}.brand img{border-radius:8px}
main{max-width:860px;margin:0 auto;padding:20px}
h1{font-size:clamp(1.6rem,4vw,2.2rem);line-height:1.2;margin:.2em 0 .3em;letter-spacing:-.01em}
h2{margin:1.6em 0 .6em;font-size:1.25rem}
.lead{color:var(--muted);font-size:1.05rem;margin-top:0}
.crumbs{margin:0;font-size:14px;color:var(--muted)}.crumbs a{color:inherit}
.stats{display:flex;flex-wrap:wrap;gap:8px;list-style:none;padding:0;margin:16px 0}
.stats li{background:var(--bg);border-radius:12px;padding:8px 14px;color:var(--muted)}
.stats b{color:var(--ink);font-size:1.3rem;margin-right:4px}
.cta{display:flex;flex-wrap:wrap;gap:8px}
.btn{display:inline-block;padding:10px 16px;border-radius:999px;border:1px solid var(--line);color:var(--ink);text-decoration:none;font-weight:700}
.btn.primary{background:var(--amber);border-color:var(--amber)}
.cards{list-style:none;padding:0;margin:0;display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}
.card{display:flex;gap:12px;padding:10px;border:1px solid var(--line);border-radius:14px;color:inherit;text-decoration:none;height:100%}
.card:hover,.card:focus-visible{border-color:var(--amber)}
.card img{width:96px;height:96px;object-fit:cover;border-radius:10px;flex-shrink:0;background:#f3ecdc}
.card span{display:flex;flex-direction:column;min-width:0}.card small{color:var(--muted)}
.card p{margin:4px 0 0;font-size:14px;color:var(--muted);overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
.card .quote{font-style:italic}
.tips{padding-left:1.2em}.tips li{margin:.4em 0}
.safe{padding-left:1.2em}.safe li{margin:.4em 0}.safe a{font-weight:600;white-space:nowrap}
.note{color:var(--muted);font-size:13px}
.towns{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}
.towns li{border:1px solid var(--line);border-radius:999px;padding:4px 12px}
.towns a{color:var(--ink);font-weight:600}.towns small{color:var(--muted)}
footer{max-width:860px;margin:30px auto;padding:0 20px 30px;color:var(--muted);font-size:14px}
footer a{color:inherit}.osm{font-size:12px}
a:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
"""
