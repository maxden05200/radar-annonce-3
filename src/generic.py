"""Lecteur generique d'annonces : marche avec une adresse de recherche copiee
depuis n'importe quel site (AutoScout24, ParuVendu, La Centrale...).

Il cherche les annonces dans les donnees cachees de la page :
  1. le JSON __NEXT_DATA__ (sites Next.js, ex. AutoScout24),
  2. le JSON-LD (donnees structurees schema.org).
Avec --debug, le HTML de chaque page est sauvegarde dans le dossier debug/
pour qu'on puisse comprendre pourquoi un site ne donne rien.
"""
import json
import os
import re
import time
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

try:
    from curl_cffi import requests as http
    IMPERSONATE = {"impersonate": "chrome"}
except ImportError:
    import requests as http
    IMPERSONATE = {}

HEADERS = {"Accept-Language": "fr-FR,fr;q=0.9"}
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
JSON_LD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)


# ---------- petits utilitaires ----------
def to_int(v):
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        d = re.sub(r"[^\d]", "", v.split(",")[0].split(".")[0] if re.search(r"[,.]\d{1,2}\s*(€|eur|$)", v, re.I) else v)
        return int(d) if d else None
    return None


def walk(node):
    """Parcourt tout le JSON (dicts et listes)."""
    yield node
    if isinstance(node, dict):
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def find_key(node, predicate):
    """Premiere valeur dont le nom de cle verifie predicate (recherche en profondeur)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if predicate(k.lower()) and v not in (None, "", [], {}):
                return v
        for v in node.values():
            r = find_key(v, predicate)
            if r is not None:
                return r
    elif isinstance(node, list):
        for v in node:
            r = find_key(v, predicate)
            if r is not None:
                return r
    return None


def first_text(v):
    """Premier texte exploitable dans une valeur (str, dict ou liste)."""
    if isinstance(v, str):
        return v
    if isinstance(v, list) and v:
        return first_text(v[0])
    if isinstance(v, dict):
        for k in ("url", "src", "thumb", "large", "small", "name", "value"):
            if k in v:
                return first_text(v[k])
    return None


# ---------- normalisation d'une annonce ----------
def normalize(item, base_url, src):
    if "list_id" in item and "subject" in item:  # annonce Leboncoin
        from .leboncoin import _parse
        a = _parse(item, {"name": src.get("type", "Voiture"),
                          "lifespan_km": src.get("lifespan_km", 300000)})
        a["id"] = f"{src['name']}-{item['list_id']}"
        a["source"] = src["name"]
        return a if a["url"] else None
    price = None
    p = item.get("price") if isinstance(item.get("price"), (dict, int, float, str, list)) else None
    if isinstance(p, list) and p:
        p = p[0]
    if isinstance(p, dict):
        p = find_key(p, lambda k: k in ("priceraw", "raw", "value", "amount", "price", "priceformatted", "formatted"))
    price = to_int(p)
    if price is None:
        price = to_int(find_key(item.get("offers", {}), lambda k: k in ("price", "lowprice")))
    if price is None:
        price = to_int(find_key(item, lambda k: k in ("priceraw", "price")))

    km = to_int(find_key(item, lambda k: "mileage" in k or "kilomet" in k or k in ("km", "odometer")))
    if isinstance(find_key(item, lambda k: "mileage" in k), dict):
        km = to_int(find_key(find_key(item, lambda k: "mileage" in k), lambda k: k == "value"))

    year_raw = find_key(item, lambda k: "firstregistration" in k or "regdate" in k
                        or "productiondate" in k or "modeldate" in k or k in ("year", "annee"))
    m = re.search(r"(19|20)\d{2}", str(year_raw or ""))
    year = int(m.group(0)) if m else None

    title = item.get("title") or item.get("name") or item.get("subject")
    if not isinstance(title, str):
        veh = item.get("vehicle") if isinstance(item.get("vehicle"), dict) else item
        parts = [str(veh.get(k, "")) for k in ("make", "model", "modelVersionInput", "version") if isinstance(veh.get(k), (str, int))]
        title = " ".join(p for p in parts if p) or "Annonce"

    url = first_text(item.get("url") or item.get("href") or item.get("link") or item.get("@id"))
    if not url:
        return None
    url = urljoin(base_url, url)

    city = find_key(item, lambda k: k in ("city", "cityname", "city_label", "addresslocality", "ville"))
    if isinstance(city, dict):
        city = first_text(city)
    image = first_text(item.get("images") or item.get("image") or item.get("pictures") or item.get("thumbnail"))

    return {
        "id": f"{src['name']}-{item.get('id') or url}",
        "source": src["name"],
        "type": src.get("type", "Voiture"),
        "lifespan_km": src.get("lifespan_km", 300000),
        "title": str(title)[:120],
        "price": price, "km": km, "year": year,
        "city": city if isinstance(city, str) else None,
        "url": url,
        "image": urljoin(base_url, image) if image else None,
        "published": item.get("firstPublicationDate") or item.get("datePosted"),
    }


# ---------- extraction depuis le HTML ----------
def from_next_data(html):
    m = NEXT_DATA.search(html)
    if not m:
        return []
    try:
        data = json.loads(m.group(1))
    except ValueError:
        return []
    best = []
    for node in walk(data):  # la plus grande liste d'objets qui ont url + prix
        if isinstance(node, list) and len(node) >= 3 and all(isinstance(x, dict) for x in node):
            ok = [x for x in node if ("url" in x or "href" in x) and ("price" in x or "offers" in x or "priceRaw" in x)]
            if len(ok) >= 3 and len(ok) > len(best):
                best = ok
    return best


def from_json_ld(html):
    items = []
    for block in JSON_LD.findall(html):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        for node in walk(data):
            if isinstance(node, dict) and str(node.get("@type", "")).lower() in (
                    "car", "vehicle", "motorcycle", "product", "listitem"):
                it = node.get("item", node)
                if isinstance(it, dict) and ("offers" in it or "price" in it):
                    items.append(it)
    return items


def extract(html, base_url, src):
    if 'class="blocAnnonce' in html:  # ParuVendu
        from . import paruvendu
        ads = paruvendu.parse(html, src)
        if ads:
            return "ParuVendu HTML", ads
    for name, fn in (("__NEXT_DATA__", from_next_data), ("JSON-LD", from_json_ld)):
        raw = fn(html)
        ads = [normalize(i, base_url, src) for i in raw]
        ads = list({a["id"]: a for a in ads if a}.values())  # sans doublons
        if ads:
            return name, ads
    return None, []


# ---------- telechargement ----------
def with_page(url, param, n):
    u = urlparse(url)
    q = dict(parse_qsl(u.query))
    q[param] = str(n)
    return urlunparse(u._replace(query=urlencode(q)))


def fetch(cfg, debug=False):
    ads = []
    for i, src in enumerate(cfg.get("sources") or []):
        param = src.get("page_param", "page")
        for n in range(1, cfg["max_pages"] + 1):
            url = with_page(src["url"], param, n)
            try:
                r = http.get(url, headers=HEADERS, timeout=30, **IMPERSONATE)
            except Exception as e:  # reseau
                print(f"[{src['name']}] page {n} : erreur reseau ({e})")
                break
            if debug:
                os.makedirs("debug", exist_ok=True)
                with open(f"debug/{src['name']}-{i}-p{n}.html", "w", encoding="utf-8") as fh:
                    fh.write(r.text)
            if r.status_code != 200:
                print(f"[{src['name']}] page {n} : HTTP {r.status_code}")
                break
            how, page = extract(r.text, url, src)
            print(f"[{src['name']}] page {n} : {len(page)} annonces ({how or 'rien trouve'})")
            if not page:
                break
            ads += page
            time.sleep(2)
    lo, hi = cfg["price"]["min"], cfg["price"]["max"]
    return [a for a in ads if a["price"] and lo <= a["price"] <= hi]
