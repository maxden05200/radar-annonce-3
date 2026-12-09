"""Point d'entree : python run.py [--demo]"""
import json
import os
import random
import sys
from datetime import datetime, timezone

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


def mark_new(ads, path=SEEN, now=None):
    now = datetime.now(timezone.utc).timestamp() if now is None else now
    old = json.load(open(path)) if os.path.exists(path) else {}
    # Legacy IDs have no known detection date: do not mark them new again.
    seen = dict.fromkeys(old, 0) if isinstance(old, list) else old
    initialized = bool(seen)
    for a in ads:
        ident = a['id']
        first = ident not in seen
        if first:
            seen[ident] = now if initialized else 0
        a['is_first_detection'] = first and initialized
        a['is_new'] = 0 < seen[ident] <= now and now - seen[ident] < 86400
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w') as f:
        json.dump(seen, f, sort_keys=True)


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

    mark_new(ads)

    dashboard.build(ads)
    print(f"{len(ads)} annonces ecrites dans docs/index.html")


if __name__ == "__main__":
    main()
