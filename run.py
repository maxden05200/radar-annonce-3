"""Point d'entree : python run.py [--demo]"""
import json
import os
import random
import sys

import yaml

from src import dashboard, leboncoin, score, preferences

SEEN = "docs/seen.json"


def demo_ads():
    random.seed(1)
    ads = []
    for i in range(60):
        car = i % 3 != 0
        ads.append({
            "id": f"demo-{i}", "source": "Demo", "type": "Voiture" if car else "Moto",
            "lifespan_km": 300000 if car else 100000,
            "title": f"{'Renault Clio' if car else 'Yamaha XJ6'} exemple {i}",
            "price": random.randint(100, 1500),
            "km": random.randint(1000, 280000 if car else 90000),
            "year": random.randint(1998, 2012), "city": "Ville",
            "url": "https://example.org", "image": None,
            "published": f"2026-12-0{random.randint(1, 8)}T08:00:00",
        })
    return ads


def main():
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    pref = None if "--demo" in sys.argv else preferences.load()
    cfg = preferences.apply(cfg, pref)
    if "--demo" in sys.argv:
        ads = demo_ads()
    elif cfg.get("method") == "sources":
        from src import generic
        ads = generic.fetch(cfg, debug="--debug" in sys.argv)
    elif cfg.get("method") == "browser":
        from src import leboncoin_browser
        ads = leboncoin_browser.fetch(cfg)
    else:
        ads = leboncoin.fetch(cfg)
    ads = {a["id"]: a for a in ads}.values()  # dedoublonnage
    ads = [a for a in score.enrich(list(ads), cfg) if preferences.matches(a, pref)][: cfg["top_n"]]

    seen = set(json.load(open(SEEN))) if os.path.exists(SEEN) else set()
    for a in ads:
        a["is_new"] = a["id"] not in seen and bool(seen)
    os.makedirs("docs", exist_ok=True)
    json.dump(sorted(seen | {a["id"] for a in ads}), open(SEEN, "w"))

    dashboard.build(ads)
    print(f"{len(ads)} annonces ecrites dans docs/index.html")


if __name__ == "__main__":
    main()
