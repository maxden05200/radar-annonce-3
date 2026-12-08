"""Leboncoin via un vrai navigateur (Chrome/Chromium piloté par Playwright).

La fenêtre s'ouvre à l'écran : c'est voulu, c'est ce qui permet de passer la
protection anti-robot. Si une vérification ("je ne suis pas un robot") apparaît,
résous-la à la main dans la fenêtre : le script attend jusqu'à 3 minutes.
La session est conservée dans le dossier .browser-profile, donc la vérification
n'est en général demandée qu'une fois.
"""
import json
import os
import random
import re
import time
from urllib.parse import quote

from .leboncoin import _parse

PROFILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".browser-profile")
NEXT_DATA = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


def search_url(cfg, category, page):
    home = cfg["home"]
    loc = "{}_{}__{}_{}_{}_{}".format(
        quote(home["city"]), home["zipcode"], home["lat"], home["lng"],
        5000, int(home["radius_km"] * 1000),
    )
    return (
        "https://www.leboncoin.fr/recherche?category={}&price={}-{}"
        "&locations={}&sort=time&order=desc&page={}"
    ).format(category["id"], cfg["price"]["min"], cfg["price"]["max"], loc, page)


def extract_ads(html):
    """Lit les annonces dans le JSON embarqué dans la page (None si absent)."""
    m = NEXT_DATA.search(html)
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
        return data["props"]["pageProps"]["searchData"]["ads"] or []
    except (KeyError, TypeError, ValueError):
        return None


def _wait_for_ads(page, timeout_s=180):
    """Attend que la page contienne les annonces (laisse le temps au captcha)."""
    start = time.time()
    warned = False
    while time.time() - start < timeout_s:
        ads = extract_ads(page.content())
        if ads is not None:
            return ads
        if not warned and time.time() - start > 8:
            print("  -> Si une verification apparait dans la fenetre, resous-la.")
            warned = True
        time.sleep(2)
    return None


def fetch(cfg):
    from playwright.sync_api import sync_playwright

    ads = []
    with sync_playwright() as p:
        opts = dict(user_data_dir=PROFILE, headless=False, locale="fr-FR",
                    viewport={"width": 1280, "height": 900})
        try:
            ctx = p.chromium.launch_persistent_context(channel="chrome", **opts)
        except Exception:  # Chrome absent : on prend le Chromium de Playwright
            ctx = p.chromium.launch_persistent_context(**opts)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        for cat in cfg["categories"]:
            for n in range(1, cfg["max_pages"] + 1):
                print(f"{cat['name']} - page {n}")
                page.goto(search_url(cfg, cat, n), wait_until="domcontentloaded")
                found = _wait_for_ads(page)
                if found is None:
                    print("  Page illisible ou bloquee, on passe a la suite.")
                    break
                ads += [_parse(a, cat) for a in found]
                if len(found) < 20:  # derniere page
                    break
                time.sleep(random.uniform(3, 6))  # rythme humain
        ctx.close()
    return ads
