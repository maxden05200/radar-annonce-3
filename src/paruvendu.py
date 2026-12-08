"""Lecteur pour les pages de resultats ParuVendu (annonces en blocs HTML)."""
import html
import re

CARD_SPLIT = re.compile(r'(?=<div\s+class="blocAnnonce)')
RE_ID = re.compile(r'data-id="(\d+)"')
RE_URL = re.compile(r'<a\s+href="(https://www\.paruvendu\.fr/a/[^"]+)"\s+title="([^"]*)"')
RE_PRICE = re.compile(r'>\s*(\d[\d\s\xa0]*|\d[\d\s\xa0]*(?:&nbsp;)?\d*)\s*(?:&nbsp;)?\s*&euro;')
RE_KM = re.compile(r'>\s*(\d[\d\s\xa0]*)\s*km\s*<')
RE_YEAR = re.compile(r'Ann(?:&eacute;|é)e\s*((?:19|20)\d{2})')
RE_CITY = re.compile(r'alt="icone[^"]*">\s*([^<]+?)\s*</span>')
RE_IMG_JS = re.compile(r"imageElement\.src\s*=\s*'([^']+)'")
RE_IMG = re.compile(r'<img\s+src="(https://[^"]+)"')


def _digits(s):
    d = re.sub(r"\D", "", s.replace("&nbsp;", ""))
    return int(d) if d else None


def parse(page_html, src):
    ads = []
    for card in CARD_SPLIT.split(page_html)[1:]:
        m_url = RE_URL.search(card)
        if not m_url:
            continue
        m_id, m_price = RE_ID.search(card), RE_PRICE.search(card)
        m_km, m_year = RE_KM.search(card), RE_YEAR.search(card)
        m_city = RE_CITY.search(card)
        m_img = RE_IMG_JS.search(card) or RE_IMG.search(card)
        ads.append({
            "id": f"{src['name']}-{m_id.group(1) if m_id else m_url.group(1)}",
            "source": src["name"],
            "type": src.get("type", "Voiture"),
            "lifespan_km": src.get("lifespan_km", 300000),
            "title": html.unescape(m_url.group(2))[:120],
            "price": _digits(m_price.group(1)) if m_price else None,
            "km": _digits(m_km.group(1)) if m_km else None,
            "year": int(m_year.group(1)) if m_year else None,
            "city": " ".join(html.unescape(m_city.group(1)).split()) if m_city else None,
            "url": m_url.group(1),
            "image": m_img.group(1) if m_img else None,
            "published": None,
        })
    return ads
