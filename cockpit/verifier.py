"""Teste tous les flux de config/medias.yaml et affiche ceux qui ne marchent pas.

Usage : python -m cockpit.verifier
Le détail est enregistré dans data/rapport_flux.json.
"""

from concurrent.futures import ThreadPoolExecutor

from .collecte import lire_flux
from .config import charger_medias


def main():
    medias = charger_medias()
    with ThreadPoolExecutor(max_workers=12) as pool:
        resultats = list(pool.map(lire_flux, medias))
    ok, ko = 0, []
    for media, (articles, url, err) in zip(medias, resultats):
        if articles:
            ok += 1
            if url != media.get("flux"):
                print(f"  À METTRE À JOUR  {media['nom']} : flux trouvé automatiquement → {url}")
        else:
            ko.append((media["nom"], err))
    print(f"\n{ok}/{len(medias)} sources fonctionnent.")
    if ko:
        print("Sources sans flux exploitable :")
        for nom, err in ko:
            print(f"  - {nom} ({err})")


if __name__ == "__main__":
    main()
