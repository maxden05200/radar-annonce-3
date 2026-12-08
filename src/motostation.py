# -*- coding: utf-8 -*-
"""Récupérateur Moto Station / Moto Revue pour le radar.

À placer dans le dossier src/ du projet. Utilisation depuis generic.py :
    from src import motostation
    annonces = motostation.fetch(cfg, debug=debug)

Le parseur accepte aussi un fichier HTML local pour les tests :
    python3 src/motostation.py motostation-5-p1.html
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

import requests
from bs4 import BeautifulSoup

DEFAULT_URL = "https://www.moto-station.com/motos"
BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _clean(value):
    return re.sub(r"\s+", " ", value or "").strip()


def _number(value):
    """Convertit un prix ou kilométrage français en entier."""
    if not value:
        return None
    value = value.replace("\u202f", " ").replace("\xa0", " ")
    match = re.search(r"\d[\d .]*", value)
    if not match:
        return None
    digits = re.sub(r"\D", "", match.group(0))
    try:
        return int(digits) if digits else None
    except ValueError:
        return None


def _set_page(url, page):
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["page"] = str(page)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def parse_html(html, page_url, debug=False):
    """Extrait les annonces des cartes li.list-items__item."""
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("li.list-items__item")
    ads = []

    for card in cards:
        link = card.select_one("a.list-items__link[href]")
        if not link:
            # Repli si le site modifie légèrement le lien principal.
            link = card.select_one("a[href*='/motos/']")
        if not link:
            continue

        url = urljoin(page_url, link.get("href", ""))
        image_tag = card.select_one(".list-items__picture img[src], img[src]")
        image = urljoin(page_url, image_tag.get("src")) if image_tag else None
        image_alt = _clean(image_tag.get("alt", "")) if image_tag else ""

        fields = {}
        for item in card.select(".list-items__listing li"):
            label = item.select_one(".item-data-label")
            value = item.select_one(".item-data")
            if label and value:
                key = _clean(label.get_text(" ", strip=True).replace("\xa0", " ").replace("\u202f", " ")).rstrip(":").strip().lower()
                fields[key] = _clean(value.get_text(" ", strip=True))

        title = " ".join(x for x in (fields.get("constructeur"), fields.get("modèle")) if x)
        if not title:
            title = image_alt.split(" - ", 1)[-1] if " - " in image_alt else image_alt
        if not title:
            title = _clean(card.get_text(" ", strip=True))[:140]

        price_node = card.select_one(".list-items__price")
        price = _number(price_node.get_text(" ", strip=True) if price_node else "")

        year_match = re.search(r"\b(?:19|20)\d{2}\b", fields.get("année", ""))
        year = int(year_match.group(0)) if year_match else None

        # Le kilométrage n'est pas affiché dans l'extrait HTML fourni.
        # Il reste None plutôt que d'inventer une valeur.
        text = _clean(card.get_text(" ", strip=True))
        km_match = re.search(r"([\d .\u00a0\u202f]+)\s*km\b", text, re.I)
        km = _number(km_match.group(1)) if km_match else None

        ad_id = re.search(r"(?:/|=)(WT\d+)(?:\.html)?", url, re.I)
        ad_id = ad_id.group(1) if ad_id else url
        category = fields.get("catégorie", "Moto")
        city = fields.get("localisation")

        ads.append({
            "id": f"motostation-{ad_id}",
            "source": "Motostation",
            "type": "Moto",
            "lifespan_km": 100000,
            "title": title or "Moto d'occasion",
            "price": price,
            "km": km,
            "year": year,
            "city": city,
            "url": url,
            "image": image,
            "published": datetime.now().isoformat(timespec="seconds"),
            "category": category,
        })

    if debug:
        total = soup.select_one(".ttl-beta--search")
        total_text = _clean(total.get_text(" ", strip=True)) if total else "total non indiqué"
        print(f"[Motostation] {total_text} ; {len(ads)} annonces extraites sur cette page")
        if not cards:
            print("[Motostation] Aucun bloc li.list-items__item : HTML différent ou page de protection.")
    return ads


def _source_config(cfg):
    """Retrouve les paramètres Motostation dans les formats de config usuels."""
    sources = cfg.get("sources", []) if isinstance(cfg, dict) else []
    if isinstance(sources, dict):
        for name, value in sources.items():
            if isinstance(value, dict) and any(x in (str(name) + " " + str(value.get("url", ""))).lower() for x in ("motostation", "moto-station", "moto station")):
                return value
    elif isinstance(sources, list):
        for value in sources:
            if isinstance(value, dict):
                name = " ".join(str(value.get(k, "")) for k in ("name", "source", "site", "id", "url")).lower()
                if any(x in name for x in ("motostation", "moto-station", "moto station")):
                    return value
    return {}


def fetch(cfg, debug=False):
    """Télécharge les pages Motostation et renvoie la liste au format du radar."""
    source_cfg = _source_config(cfg or {})
    url = (source_cfg.get("url") or source_cfg.get("start_url") or
           source_cfg.get("search_url") or (cfg or {}).get("motostation_url") or DEFAULT_URL)
    max_pages = int(source_cfg.get("max_pages", source_cfg.get("pages", (cfg or {}).get("motostation_pages", 6))) or 6)
    max_pages = max(1, min(max_pages, 30))
    delay = float(source_cfg.get("delay", 1.0) or 0)
    timeout = float(source_cfg.get("timeout", 20) or 20)

    session = requests.Session()
    session.headers.update(BASE_HEADERS)
    all_ads, seen = [], set()

    for page in range(1, max_pages + 1):
        page_url = _set_page(url, page)
        try:
            response = session.get(page_url, timeout=timeout)
            if debug:
                print(f"[Motostation] page {page} : HTTP {response.status_code}")
            response.encoding = response.apparent_encoding or "utf-8"
            if debug and page == 1:
                path = Path(__file__).resolve().parent.parent / "motostation-live-p1.html"
                path.write_text(response.text, encoding="utf-8")
                print(f"[Motostation] URL demandée : {page_url}")
                print(f"[Motostation] URL reçue : {response.url}")
                print(f"[Motostation] HTML sauvegardé : {path} ({len(response.text)} caractères)")
            response.raise_for_status()
            page_ads = parse_html(response.text, response.url, debug=debug)
        except requests.RequestException as exc:
            if debug:
                print(f"[Motostation] page {page} : erreur réseau : {exc}")
            break

        if not page_ads:
            if debug:
                print(f"[Motostation] page {page} : arrêt, aucune annonce extraite")
            break

        new_count = 0
        for ad in page_ads:
            if ad["id"] not in seen:
                seen.add(ad["id"])
                all_ads.append(ad)
                new_count += 1
        if debug:
            print(f"[Motostation] page {page} : {new_count} nouvelles annonces")

        # La présence d'un lien de page suivante est le meilleur indicateur de pagination.
        soup = BeautifulSoup(response.text, "html.parser")
        next_link = soup.select_one(".paginator a.next-page[href]")
        if not next_link or new_count == 0:
            break
        next_url = urljoin(response.url, next_link.get("href", ""))
        # Le lien suivant conserve les filtres du site ; on l'utilise directement.
        url = next_url
        if delay:
            time.sleep(delay)

    return all_ads


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage : python3 src/motostation.py fichier.html")
        raise SystemExit(2)
    path = Path(sys.argv[1])
    html = path.read_text(encoding="utf-8", errors="replace")
    result = parse_html(html, DEFAULT_URL, debug=True)
    print(json.dumps(result, ensure_ascii=False, indent=2))
