"""Public area pages: "Lost and found cats in {town}" (/lost-cats/{slug}).

Server-rendered so search engines index them: people whose cat goes missing
search for their town. Only public post content is shown (no contact
details, no exact locations: the town and a link into the map).
"""

from __future__ import annotations

import html
import json
import math
from collections import Counter
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..area_text import COUNTRIES, CSS, MONTHS, T
from ..config import get_settings
from ..database import get_db
from ..models import Sighting
from ..partners import DONATE_URL, TIPS, partner_links

router = APIRouter(tags=["areas"])
settings = get_settings()

LANGS = ("en", "nl", "fr", "de")
SPOTTED_DAYS = 60
INDEX_MIN_POSTS = 3  # fewer: the page works but asks not to be indexed
NEARBY_KM = 40
CACHE = "public, max-age=900"
esc = html.escape


def _site() -> str:
    return settings.public_site_url.rstrip("/")


def _lang(override: str | None, accept: str | None) -> str:
    if override in LANGS:
        return override
    for part in (accept or "").split(","):
        code = part.split(";")[0].strip().lower()[:2]
        if code in LANGS:
            return code
    return "en"


def _date(value: datetime | None, lang: str) -> str:
    if value is None:
        return ""
    return f"{value.day} {MONTHS[lang][value.month - 1]} {value.year}"


def _cats(tx: dict, n: int) -> str:
    return tx["cat"] if n == 1 else tx["cats"].format(n=n)


def _country(code: str, lang: str) -> str:
    return COUNTRIES.get(code, {}).get(lang) or code.upper()


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(
        (lng2 - lng1) / 2
    ) ** 2
    return 12742 * math.asin(math.sqrt(h))


def _happy():
    return (
        Sighting.kind == "missing",
        Sighting.status == "found",
        (Sighting.found_outcome.is_(None)) | (Sighting.found_outcome != "deceased"),
    )


def _areas(db: Session) -> list[dict]:
    """Every town with public posts: slug, name, country, centre, post count."""
    visible = (Sighting.status == "active") | (
        (Sighting.status == "found") & (Sighting.found_outcome != "deceased")
    )
    rows = db.execute(
        select(
            Sighting.place_slug,
            func.min(Sighting.place_name),
            func.min(Sighting.place_country),
            func.avg(Sighting.public_lat),
            func.avg(Sighting.public_lng),
            func.count(Sighting.id),
        )
        .where(Sighting.place_slug.is_not(None), visible)
        .group_by(Sighting.place_slug)
    ).all()
    return [
        {"slug": r[0], "name": r[1], "country": r[2], "center": (r[3], r[4]), "count": r[5]}
        for r in rows
    ]


def _page(*, lang: str, title: str, description: str, path: str, body: str,
          noindex: bool = False, image: str | None = None, jsonld: dict | None = None) -> str:
    site = _site()
    suffix = "" if lang == "en" else f"?lang={lang}"
    canonical = f"{site}{path}" + ("" if lang == "en" else f"?lang={lang}")
    alternates = "\n".join(
        f'  <link rel="alternate" hreflang="{code}" href="{esc(site + path)}'
        f'{"" if code == "en" else "?lang=" + code}" />'
        for code in LANGS
    )
    meta = [
        f'<meta name="description" content="{esc(description)}" />',
        f'<meta property="og:title" content="{esc(title)}" />',
        f'<meta property="og:description" content="{esc(description)}" />',
        f'<meta property="og:url" content="{esc(canonical)}" />',
        '<meta property="og:type" content="website" />',
        '<meta property="og:site_name" content="CatMap" />',
    ]
    if image:
        meta.append(f'<meta property="og:image" content="{esc(image)}" />')
    if noindex:
        meta.append('<meta name="robots" content="noindex, follow" />')
    ld = ""
    if jsonld:
        data = json.dumps(jsonld).replace("</", "<\\/")
        ld = f'<script type="application/ld+json">{data}</script>'

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(title)} · CatMap</title>
  {chr(10).join("  " + m for m in meta).strip()}
  <link rel="canonical" href="{esc(canonical)}" />
{alternates}
  <link rel="alternate" hreflang="x-default" href="{esc(site + path)}" />
  <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
  {ld}
  <style>{CSS}</style>
  <script src="/env-config.js"></script>
  <script src="/umami.js"></script>
</head>
<body>
  <header class="top"><a class="brand" href="/">
    <img src="/favicon.svg" alt="" width="28" height="28" />CatMap</a></header>
  <main>
{body}
  </main>
  <footer><a href="/lost-cats{suffix}">{esc(T[lang]["all_towns"])}</a>
    · <a href="/about">About</a> · <a href="/privacy.html">Privacy</a>
    <p class="support">{esc(T[lang]["support"])}
      <a href="{DONATE_URL}" rel="noopener" target="_blank" data-umami-event="support_coffee"
         data-umami-event-placement="town_page">{esc(T[lang]["support_link"])}</a></p>
    <p class="osm">{esc(T[lang]["osm"])}</p></footer>
</body>
</html>"""


def _safety(tx: dict) -> str:
    """"Keep your cat safe" tips, with affiliate partner links when configured."""
    links = partner_links()
    out = [f'    <h2>{esc(tx["safe_title"])}</h2>', '    <ul class="safe">']
    for key in TIPS:
        item = f"      <li>{esc(tx['safe'][key])}"
        if key in links:
            name = links[key]["name"] or tx["partner_default"][key]
            item += (
                f' <a href="{esc(links[key]["url"])}" rel="sponsored noopener" target="_blank"'
                f' data-umami-event="partner_click" data-umami-event-partner="{key}"'
                f' data-umami-event-placement="town_page">'
                f'{esc(tx["partner_see"].format(name=name))}</a>'
            )
        out.append(item + "</li>")
    out.append("    </ul>")
    if links:
        out.append(f'    <p class="note">{esc(tx["partner_note"])}</p>')
    return "\n".join(out)


def _card(s: Sighting, *, lang: str, line: str, title: str, quote: str | None = None) -> str:
    desc = (s.description or "").strip()
    if len(desc) > 140:
        desc = desc[:139] + "…"
    extra = f'<p class="quote">“{esc(quote)}”</p>' if quote else (
        f"<p>{esc(desc)}</p>" if desc else ""
    )
    return f"""      <li><a class="card" href="/s/{s.id}">
        <img src="/api/sightings/{s.id}/thumbnail" alt="" loading="lazy" width="96" height="96" />
        <span><strong>{esc(title)}</strong><small>{esc(line)}</small>{extra}</span>
      </a></li>"""


@router.get("/lost-cats/{slug}", response_class=HTMLResponse)
def area_page(
    slug: str,
    lang: str | None = Query(None),
    accept_language: str | None = Header(None),
    db: Session = Depends(get_db),
) -> Response:
    lg = _lang(lang, accept_language)
    tx = T[lg]
    here = Sighting.place_slug == slug[:120]
    since = datetime.now(UTC) - timedelta(days=SPOTTED_DAYS)
    seen = func.coalesce(Sighting.last_seen_at, Sighting.created_at)

    missing = db.execute(
        select(Sighting)
        .where(here, Sighting.kind == "missing", Sighting.status == "active")
        .order_by(Sighting.created_at.desc())
        .limit(24)
    ).scalars().all()
    spotted_q = select(Sighting).where(
        here, Sighting.kind == "sighting", Sighting.status == "active", seen >= since
    )
    found = db.execute(
        select(Sighting)
        .where(here, Sighting.kind == "found", Sighting.status == "active")
        .order_by(Sighting.created_at.desc())
        .limit(12)
    ).scalars().all()
    spotted_count = db.scalar(select(func.count()).select_from(spotted_q.subquery())) or 0
    spotted = db.execute(spotted_q.order_by(seen.desc()).limit(12)).scalars().all()
    reunited_count = db.scalar(select(func.count(Sighting.id)).where(here, *_happy())) or 0
    stories = db.execute(
        select(Sighting)
        .where(here, *_happy(), Sighting.story_public.is_(True), Sighting.found_story.is_not(None))
        .order_by(Sighting.resolved_at.desc())
        .limit(3)
    ).scalars().all()

    areas = _areas(db)
    area = next((a for a in areas if a["slug"] == slug), None)
    if area is None:
        raise HTTPException(status_code=404, detail="Unknown area.")
    place = area["name"]
    lat, lng = area["center"]

    stats = [
        (len(missing), tx["stat_missing"]),
        (spotted_count, tx["stat_spotted"]),
        (reunited_count, tx["stat_reunited"]),
    ]
    parts = [
        f'    <p class="crumbs"><a href="/lost-cats{"?lang=" + lg if lg != "en" else ""}">'
        f'{esc(tx["all_towns"])}</a> › {esc(_country(area["country"], lg))}</p>',
        f'    <h1>{esc(tx["title"].format(place=place))}</h1>',
        f'    <p class="lead">{esc(tx["intro"].format(place=place))}</p>',
        '    <ul class="stats">'
        + "".join(f"<li><b>{n}</b> {esc(label)}</li>" for n, label in stats)
        + "</ul>",
        '    <p class="cta">'
        f'<a class="btn primary" href="/?at={lat:.4f},{lng:.4f},13">'
        f'{esc(tx["open_map"].format(place=place))}</a>'
        f'<a class="btn" href="/?add=missing&at={lat:.4f},{lng:.4f},13">'
        f'{esc(tx["report_missing"])}</a>'
        f'<a class="btn" href="/?add=sighting&at={lat:.4f},{lng:.4f},13">'
        f'{esc(tx["report_sighting"])}</a>'
        f'<a class="btn" href="/?add=found&at={lat:.4f},{lng:.4f},13">'
        f'{esc(tx["report_found"])}</a></p>',
    ]
    if missing:
        heading = esc(tx["missing_now"].format(place=place))
        parts.append(f'    <h2>{heading}</h2>\n    <ul class="cards">')
        parts += [
            _card(
                s,
                lang=lg,
                title=s.cat_name or tx["unnamed"],
                line=tx["missing_since"].format(date=_date(s.seen_at or s.created_at, lg)),
            )
            for s in missing
        ]
        parts.append("    </ul>")
    if found:
        heading = esc(tx["found_here"].format(place=place))
        parts.append(f'    <h2>{heading}</h2>\n    <ul class="cards">')
        parts += [
            _card(
                s,
                lang=lg,
                title=s.cat_name or tx["found_cat"],
                line=tx["found_on"].format(date=_date(s.seen_at or s.created_at, lg)),
            )
            for s in found
        ]
        parts.append("    </ul>")
    if spotted:
        parts.append(f'    <h2>{esc(tx["spotted"])}</h2>\n    <ul class="cards">')
        parts += [
            _card(
                s,
                lang=lg,
                title=s.cat_name or tx["a_cat"],
                line=tx["seen_on"].format(date=_date(s.last_seen_at or s.created_at, lg)),
            )
            for s in spotted
        ]
        parts.append("    </ul>")
    if stories:
        parts.append(f'    <h2>{esc(tx["reunited"])}</h2>\n    <ul class="cards">')
        parts += [
            _card(
                s,
                lang=lg,
                title=s.cat_name or tx["a_cat"],
                line=_date(s.resolved_at, lg),
                quote=(s.found_story or "")[:200],
            )
            for s in stories
        ]
        parts.append("    </ul>")
    parts.append(f'    <h2>{esc(tx["tips_title"].format(place=place))}</h2>\n    <ol class="tips">')
    parts += [f"      <li>{esc(tip)}</li>" for tip in tx["tips"]]
    parts.append("    </ol>")
    parts.append(_safety(tx))

    near = sorted(
        (
            (_km(area["center"], a["center"]), a)
            for a in areas
            if a["slug"] != slug and a["country"] == area["country"]
        ),
        key=lambda x: x[0],
    )
    near = [a for d, a in near if d <= NEARBY_KM][:8]
    if near:
        parts.append(f'    <h2>{esc(tx["nearby"])}</h2>\n    <ul class="towns">')
        parts += [
            f'      <li><a href="/lost-cats/{esc(a["slug"])}{"?lang=" + lg if lg != "en" else ""}">'
            f'{esc(a["name"])}</a> <small>{esc(_cats(tx, a["count"]))}</small></li>'
            for a in near
        ]
        parts.append("    </ul>")

    title = tx["title"].format(place=place)
    first = (missing or spotted or [None])[0]
    page = _page(
        lang=lg,
        title=title,
        description=tx["meta"].format(missing=len(missing), spotted=spotted_count, place=place),
        path=f"/lost-cats/{slug}",
        body="\n".join(parts),
        noindex=area["count"] < INDEX_MIN_POSTS,
        image=f"{_site()}/api/sightings/{first.id}/thumbnail" if first else None,
        jsonld={
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "CatMap", "item": _site() + "/"},
                {"@type": "ListItem", "position": 2, "name": tx["all_towns"],
                 "item": _site() + "/lost-cats"},
                {"@type": "ListItem", "position": 3, "name": place,
                 "item": f"{_site()}/lost-cats/{slug}"},
            ],
        },
    )
    return HTMLResponse(page, headers={"Cache-Control": CACHE, "Vary": "Accept-Language"})


@router.get("/lost-cats", response_class=HTMLResponse)
def area_index(
    lang: str | None = Query(None),
    accept_language: str | None = Header(None),
    db: Session = Depends(get_db),
) -> Response:
    lg = _lang(lang, accept_language)
    tx = T[lg]
    areas = _areas(db)
    by_country: dict[str, list[dict]] = {}
    for a in areas:
        by_country.setdefault(a["country"], []).append(a)
    totals = Counter({c: sum(a["count"] for a in lst) for c, lst in by_country.items()})
    suffix = "" if lg == "en" else f"?lang={lg}"
    parts = [
        f'    <h1>{esc(tx["index_title"])}</h1>',
        f'    <p class="lead">{esc(tx["index_intro"])}</p>',
    ]
    for code, _ in totals.most_common():
        towns = sorted(by_country[code], key=lambda a: (-a["count"], a["name"]))
        parts.append(f"    <h2>{esc(_country(code, lg))}</h2>\n    <ul class=\"towns\">")
        parts += [
            f'      <li><a href="/lost-cats/{esc(a["slug"])}{suffix}">{esc(a["name"])}</a> '
            f'<small>{esc(_cats(tx, a["count"]))}</small></li>'
            for a in towns
        ]
        parts.append("    </ul>")
    page = _page(
        lang=lg,
        title=tx["index_title"],
        description=tx["index_intro"],
        path="/lost-cats",
        body="\n".join(parts),
    )
    return HTMLResponse(page, headers={"Cache-Control": CACHE, "Vary": "Accept-Language"})


@router.get("/sitemap.xml")
def sitemap(db: Session = Depends(get_db)) -> Response:
    site = _site()
    # (path, changefreq, priority, has a page per language)
    pages = [("/", "daily", "1.0", False), ("/about", "monthly", "0.7", False),
             ("/lost-cats", "daily", "0.8", True), ("/privacy.html", "monthly", "0.3", False)]
    pages += [
        (f"/lost-cats/{a['slug']}", "daily", "0.7", True)
        for a in sorted(_areas(db), key=lambda a: -a["count"])
        if a["count"] >= INDEX_MIN_POSTS
    ]

    def lang_url(path: str, code: str) -> str:
        return f"{site}{path}" + ("" if code == "en" else f"?lang={code}")

    body = ""
    for path, freq, prio, per_lang in pages:
        # Area pages exist in every language (?lang=xx); list each one with its alternates
        # so search engines find the Dutch, French and German pages, not only English.
        alternates = "".join(
            f'<xhtml:link rel="alternate" hreflang="{code}" href="{esc(lang_url(path, code))}"/>'
            for code in LANGS
        ) if per_lang else ""
        for code in (LANGS if per_lang else ("en",)):
            body += (
                f"  <url><loc>{esc(lang_url(path, code))}</loc>{alternates}"
                f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>\n"
            )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        f"{body}</urlset>\n"
    )
    return Response(xml, media_type="application/xml", headers={"Cache-Control": CACHE})

