"""Calcul du rapport kilometrage / prix.

Idee : une annonce est bonne si tu paies peu par kilometre de vie restante.
    km_restants = duree_de_vie_estimee - km
    cout_par_1000km = prix / km_restants * 1000      (plus bas = mieux)
Le score (0-100) est le rang percentile de ce cout, par type (voiture / moto).
"""


def enrich(ads, cfg):
    out = []
    for ad in ads:
        if not ad["price"]:
            continue
        km = ad["km"]
        if km is None:
            if not cfg.get("keep_without_km"):
                continue
            ad["cost_per_1000km"] = None
        else:
            remaining = max(ad["lifespan_km"] - km, 5000)
            ad["cost_per_1000km"] = round(ad["price"] / remaining * 1000, 2)
        ad["suspicious"] = km is not None and km < cfg["suspicious_km_below"]
        out.append(ad)

    for kind in {a["type"] for a in out}:
        group = [a for a in out if a["type"] == kind and a["cost_per_1000km"] is not None]
        group.sort(key=lambda a: a["cost_per_1000km"], reverse=True)  # pire -> meilleur
        n = max(len(group) - 1, 1)
        for rank, a in enumerate(group):
            a["score"] = round(rank / n * 100)
    for a in out:
        a.setdefault("score", 0)
        if a["suspicious"]:
            a["score"] = min(a["score"], 10)  # ne pas mettre en tete les annonces louches
    out.sort(key=lambda a: a["score"], reverse=True)
    return out
