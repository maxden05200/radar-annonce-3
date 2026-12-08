"""Calcul du rapport kilometrage / prix.

Idee : une annonce est bonne si tu paies peu par kilometre de vie restante.
    km_restants = duree_de_vie_estimee - km
    cout_par_1000km = prix / km_restants * 1000      (plus bas = mieux)
Le score (0-100) est le rang percentile de ce cout, par type (voiture / moto).
"""


import re
import unicodedata
from datetime import datetime

RULES = [
    ("pieces", "Pour pièces", r"\b(?:pour pieces|vendu pour pieces|vente de pieces|epave)\b", 30),
    ("lot", "Vente en lot", r"\b(?:en lot|lot de|vente par lot)\b", 25),
    ("pro", "Vente pro à vérifier", r"\b(?:vente a marchand|reserve aux professionnels|marchands uniquement)\b", 25),
    ("accident", "Accident à vérifier", r"\b(?:accidente[e]?|sinistre[e]?|choc avant|choc arriere)\b", 25),
    ("nonroulant", "Non roulant à vérifier", r"\b(?:non roulant[e]?|ne roule pas|ne demarre pas|moteur hs)\b", 30),
    ("encheres", "Enchères / prix de départ", r"\b(?:encheres?|mise a prix|prix de depart)\b", 25),
]

def classify(ad):
    text = ''.join(c for c in unicodedata.normalize('NFD', ' '.join(str(ad.get(k) or '') for k in ('title','description')).lower()) if not unicodedata.combining(c))
    flags = [{'id': key, 'label': label} for key,label,pattern,penalty in RULES if re.search(pattern,text)]
    penalty = sum(p for key,_,_,p in RULES if any(f['id']==key for f in flags))
    if ad['price'] <= (200 if ad['type'].lower() == 'moto' else 300):
        flags.append({'id':'prix','label':'Prix très bas : à vérifier'})
        penalty += 20
    ad['flags'] = flags
    if ad['km'] is None:
        ad['deal_score'] = None
        return
    year = ad.get('year')
    age_bonus = max(-8, min(8, (year - 2005)*0.4)) if isinstance(year,int) and 1900 <= year <= datetime.now().year else 0
    ad['deal_score'] = max(0,min(100,round(ad['score'] + age_bonus - penalty)))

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
    for a in out:
        classify(a)
    out.sort(key=lambda a: a["score"], reverse=True)
    return out
