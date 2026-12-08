# Radar annonces motos et voitures

Scanne Leboncoin chaque jour (voitures et motos, 100-1500 EUR, rayon de 300 km)
et classe les annonces par meilleur rapport km/prix.

## Installation
1. Edite `config.yaml` : ta ville, ton code postal, ta latitude et longitude.
2. Cree un depot GitHub, envoie-y ces fichiers.
3. Reglages du depot > Pages > Source : branche `main`, dossier `/docs`.
4. Onglet Actions > "Scan quotidien" > Run workflow pour tester.
5. Ton tableau de bord est sur https://TON-PSEUDO.github.io/NOM-DU-DEPOT/

## Test local
    pip install -r requirements.txt
    python run.py --demo     # donnees fictives, ouvre docs/index.html
    python run.py            # vraies annonces

## Calcul du score
cout par 1000 km = prix / (duree de vie estimee - km) x 1000. Plus c'est bas, mieux c'est.
Duree de vie : 300 000 km (voiture), 100 000 km (moto), modifiable dans la config.
Les annonces a moins de 3 000 km sont marquees "a verifier".
