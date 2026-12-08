"""Recuperation des annonces Leboncoin (API non officielle, au mieux).

Attention : Leboncoin protege son site contre les robots. Depuis les serveurs
GitHub, les requetes peuvent etre bloquees (403). Si c'est le cas, lance le
script depuis ton ordinateur ou un Raspberry Pi (adresse IP residentielle).
"""
import time

try:  # curl_cffi imite un vrai navigateur => bien moins de blocages
    from curl_cffi import requests as http
    IMPERSONATE = {"impersonate": "chrome"}
except ImportError:  # repli sur requests
    import requests as http
    IMPERSONATE = {}

URL = "https://api.leboncoin.fr/finder/search"
HEADERS = {
    "api_key": "ba0c2dad52b3ec",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Accept-Language": "fr-FR,fr;q=0.9",
    "Origin": "https://www.leboncoin.fr",
    "Referer": "https://www.leboncoin.fr/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
}


class BlockedError(RuntimeError):
    pass


def _payload(cfg, category, pivot=None):
    home = cfg["home"]
    body = {
        "limit": 35,
        "limit_alu": 3,
        "filters": {
            "category": {"id": category["id"]},
            "enums": {"ad_type": ["offer"]},
            "location": {
                "area": {
                    "lat": home["lat"],
                    "lng": home["lng"],
                    "radius": int(home["radius_km"] * 1000),
                }
            },
            "ranges": {
                "price": {"min": cfg["price"]["min"], "max": cfg["price"]["max"]}
            },
        },
        "sort_by": "time",
        "sort_order": "desc",
    }
    if pivot:
        body["pivot"] = pivot
    return body


def _attr(ad, key):
    for a in ad.get("attributes") or []:
        if a.get("key") == key:
            return a.get("value")
    return None


def _to_int(v):
    try:
        return int(str(v).replace(" ", ""))
    except (TypeError, ValueError):
        return None


def _parse(ad, category):
    price = ad.get("price")
    price = price[0] if isinstance(price, list) and price else _to_int(price)
    images = ad.get("images") or {}
    loc = ad.get("location") or {}
    return {
        "id": f"lbc-{ad.get('list_id')}",
        "source": "Leboncoin",
        "type": category["name"],
        "lifespan_km": category["lifespan_km"],
        "title": ad.get("subject", ""),
        "price": price,
        "km": _to_int(_attr(ad, "mileage")),
        "year": _to_int(_attr(ad, "regdate")),
        "city": loc.get("city_label") or loc.get("city"),
        "url": ad.get("url"),
        "image": images.get("thumb_url") or (images.get("urls") or [None])[0],
        "published": ad.get("first_publication_date"),
    }


def fetch(cfg):
    ads = []
    for cat in cfg["categories"]:
        pivot = None
        for _ in range(cfg["max_pages"]):
            r = http.post(URL, json=_payload(cfg, cat, pivot),
                          headers=HEADERS, timeout=30, **IMPERSONATE)
            if r.status_code in (403, 429):
                raise BlockedError(
                    f"Leboncoin a bloque la requete (HTTP {r.status_code}). "
                    "Essaie depuis ta propre connexion internet."
                )
            r.raise_for_status()
            data = r.json()
            page = data.get("ads") or []
            ads += [_parse(a, cat) for a in page]
            pivot = data.get("pivot")
            if not page or not pivot:
                break
            time.sleep(2)  # poli : evite de se faire bloquer
    return ads
