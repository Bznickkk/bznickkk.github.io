"""Génère une version de démonstration du site avec des médias et articles FICTIFS.

Usage : LIBRA_DEMO=1 python -m tests.demo   → site dans le dossier demo-public/
"""

import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import cockpit.collecte as collecte
import cockpit.config as config
import cockpit.localisation as localisation
import cockpit.resume as resume
import cockpit.site as site
from tests.test_hors_ligne import Reponse

MAINTENANT = datetime.now(timezone.utc)
SORTIE = Path(__file__).resolve().parent.parent / "demo-public"

# (titre, extrait, heures)
A = {
    "Le Quotidien national (démo)": ("national", "", [
        ("Budget 2027 : l'Assemblée adopte la première partie du projet de loi de finances", "Les députés ont voté la partie recettes du budget après trois semaines de débats.", 3),
        ("Carburant : les prix à la pompe repartent à la hausse avant les fêtes", "Le gazole gagne plusieurs centimes en une semaine selon les relevés officiels.", 5),
        ("Sommet européen à Bruxelles : accord trouvé sur le budget de défense commun", "Les Vingt-Sept se sont entendus sur un financement commun de la défense.", 7),
        ("Grève à la SNCF : trafic perturbé ce week-end sur plusieurs lignes TGV", "Les syndicats appellent à la grève pour les salaires.", 9),
        ("Présidentielle 2027 : les parrainages, mode d'emploi", "Les candidats ont jusqu'au 12 mars pour réunir 500 signatures d'élus.", 20),
    ]),
    "L'Hebdo du soir (démo)": ("national", "", [
        ("Budget : les députés votent la partie recettes du projet de loi de finances 2027", "Vote de la première partie du budget à l'Assemblée nationale.", 4),
        ("Prix des carburants : nouvelle hausse du gazole cette semaine", "Hausse de plusieurs centimes sur le gazole et l'essence.", 6),
        ("Défense européenne : les Vingt-Sept s'accordent sur un budget commun à Bruxelles", "Accord au sommet de Bruxelles sur la défense.", 8),
    ]),
    "Radio Info démo": ("public", "", [
        ("Assemblée nationale : feu vert à la partie recettes du budget 2027", "Les députés adoptent la première partie du texte budgétaire.", 2),
        ("Grève SNCF : quelles lignes TGV perturbées ce week-end ?", "Prévisions de trafic pour la grève des cheminots.", 8),
        ("Sommet de Bruxelles : un budget commun de défense pour l'Union européenne", "Les dirigeants européens trouvent un accord sur la défense.", 9),
        ("Canicule tardive ? Non, mais des températures douces pour décembre dans le Sud", "Météo exceptionnellement douce dans le sud de la France.", 12),
    ]),
    "Le Petit Méridional (démo)": ("regional", "76", [
        ("Perpignan : un entrepôt détruit par un incendie dans la zone industrielle", "Les pompiers des Pyrénées-Orientales ont lutté toute la nuit contre l'incendie à Perpignan.", 2),
        ("Béziers : la cour d'assises condamne l'accusé à 25 ans de réclusion pour meurtre", "Verdict de la cour d'assises de l'Hérault dans l'affaire du meurtre de Béziers.", 5),
        ("Perpignan : le conseil municipal vote le nouveau plan de circulation du centre-ville", "Le plan de circulation entrera en vigueur au printemps à Perpignan.", 10),
        ("Narbonne : le marché de Noël attire une foule record", "Affluence exceptionnelle au marché de Noël d'Narbonne.", 14),
        ("Montpellier : la ligne 5 du tramway accueille ses premiers voyageurs", "Mise en service de la ligne 5 du tramway à Montpellier.", 16),
    ]),
    "Midi Actu démo": ("regional", "76", [
        ("Incendie à Perpignan : un entrepôt ravagé par les flammes, pas de blessé", "Important incendie dans un entrepôt à Perpignan cette nuit.", 3),
        ("Meurtre à Béziers : 25 ans de réclusion criminelle requis puis prononcés", "La cour d'assises a suivi les réquisitions dans ce dossier de meurtre à Béziers.", 6),
        ("Montpellier : premiers voyageurs sur la ligne 5 du tramway", "La ligne 5 du tramway de Montpellier est en service.", 15),
        ("Toulouse : la mairie annonce un plan vélo de 40 millions d'euros", "Plan vélo pour la ville de Toulouse.", 18),
    ]),
    "L'Écho de l'Est (démo)": ("regional", "44", [
        ("Strasbourg : le marché de Noël renforce sa sécurité", "Dispositif de sécurité renforcé au marché de Noël de Strasbourg.", 4),
        ("Metz : fermeture annoncée d'une usine, 200 emplois menacés", "Les salariés de l'usine de Metz inquiets pour leur avenir.", 7),
        ("Mulhouse : un trafic de stupéfiants démantelé, six interpellations", "Six personnes interpellées à Mulhouse dans une affaire de trafic de stupéfiants.", 11),
        ("Metz : condamné à 5 ans de prison pour viol par la cour criminelle", "La cour criminelle de Moselle a condamné l'accusé à 5 ans de prison pour viol.", 6),
    ]),
    "Nord Dépêche (démo)": ("regional", "32", [
        ("Lille : la métropole lance la gratuité des transports pour les moins de 18 ans", "Transports gratuits pour les jeunes à Lille.", 6),
        ("Dunkerque : nouvel investissement dans le port", "Le port de Dunkerque annonce un investissement.", 13),
        ("Viol à Metz : l'accusé condamné à 5 ans de prison", "Verdict de la cour criminelle de Moselle dans cette affaire de viol à Metz.", 5),
    ]),
    "Le Courrier de l'Ouest démo": ("regional", "53", [
        ("Rennes : le métro fermé dimanche pour travaux", "Fermeture de la ligne a du métro de Rennes dimanche.", 5),
        ("Brest : tempête attendue sur le Finistère, vigilance orange", "Météo-France place le Finistère en vigilance orange.", 3),
    ]),
    "Monde Hebdo international (démo)": ("international", "", [
        ("Bruxelles : les Européens s'entendent sur la défense commune", "Accord sur un budget européen de défense.", 9),
        ("Afrique de l'Ouest : élections sous haute tension dans un pays du Sahel", "Scrutin présidentiel tendu, observateurs internationaux déployés.", 6),
        ("Sahel : un scrutin présidentiel sous surveillance internationale", "Élections dans un pays du Sahel, forte présence d'observateurs.", 8),
        ("Élections au Sahel : les observateurs internationaux signalent des irrégularités", "Rapport préliminaire des observateurs sur le scrutin présidentiel.", 4),
    ]),
    "Écho du Sud international (démo)": ("international", "", [
        ("Sahel : le scrutin présidentiel se déroule sous tension, des irrégularités signalées", "Les observateurs internationaux pointent des irrégularités dans l'élection.", 5),
    ]),
    "Afrique Hebdo (démo)": ("international", "", [
        ("Présidentielle au Sahel : les observateurs internationaux dénoncent des irrégularités", "Les observateurs internationaux signalent des irrégularités lors du scrutin présidentiel.", 3),
    ]),
}

MEDIAS, FLUX = [], {}
for i, (nom, (type_, region, articles)) in enumerate(A.items()):
    url = f"https://demo{i}.test/rss"
    MEDIAS.append({"nom": nom, "type": type_, "region": region, "flux": url, "site": url})
    corps = "".join(
        f"<item><title>{t}</title><link>https://demo{i}.test/a{j}</link><description>{d}</description>"
        f"<pubDate>{(MAINTENANT - timedelta(hours=h)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate></item>"
        for j, (t, d, h) in enumerate(articles))
    FLUX[url] = f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{corps}</channel></rss>'.encode()

COMMUNES = [
    ("Perpignan", "66136", "66", "76", 120000, 42.699, 2.895), ("Béziers", "34032", "34", "76", 79000, 43.344, 3.216),
    ("Narbonne", "11262", "11", "76", 55000, 43.184, 3.004), ("Montpellier", "34172", "34", "76", 300000, 43.611, 3.877),
    ("Toulouse", "31555", "31", "76", 500000, 43.604, 1.444), ("Strasbourg", "67482", "67", "44", 290000, 48.573, 7.752),
    ("Metz", "57463", "57", "44", 120000, 49.120, 6.176), ("Mulhouse", "68224", "68", "44", 108000, 47.750, 7.336),
    ("Lille", "59350", "59", "32", 236000, 50.629, 3.057), ("Dunkerque", "59183", "59", "32", 86000, 51.034, 2.377),
    ("Rennes", "35238", "35", "53", 222000, 48.112, -1.680), ("Brest", "29019", "29", "53", 140000, 48.390, -4.486),
    ("Paris", "75056", "75", "11", 2100000, 48.857, 2.352), ("Lyon", "69123", "69", "84", 520000, 45.764, 4.836),
    ("Marseille", "13055", "13", "93", 870000, 43.296, 5.370), ("Bordeaux", "33063", "33", "75", 260000, 44.838, -0.579),
]
REFERENTIEL = {
    "communes": [{"nom": n, "code": c, "codeDepartement": d, "codeRegion": r, "population": p, "lat": la, "lon": lo}
                 for n, c, d, r, p, la, lo in COMMUNES],
    "departements": {"66": "Pyrénées-Orientales", "11": "Aude", "34": "Hérault", "31": "Haute-Garonne", "67": "Bas-Rhin", "57": "Moselle",
                     "68": "Haut-Rhin", "59": "Nord", "35": "Ille-et-Vilaine", "29": "Finistère", "75": "Paris",
                     "69": "Rhône", "13": "Bouches-du-Rhône", "33": "Gironde"},
}


def faux_get(url, **kw):
    return Reponse(FLUX[url]) if url in FLUX else Reponse(b"", 404)


def faux_generer(prompt, systeme="", max_tokens=0):
    lignes = re.findall(r"- \[([^\]]+)\] (.+) : (.*)", prompt)
    titre = min((l[1] for l in lignes), key=len)
    medias = sorted({l[0] for l in lignes})
    faits = lignes[0][2].rstrip(".")
    return (f"TITRE: {titre}\nRÉSUMÉ: {faits}. L'information est rapportée par {len(medias)} sources "
            f"({', '.join(medias)}), qui concordent sur l'essentiel des faits.\nDIVERGENCES: aucune notable")


def main():
    tmp = SORTIE.parent / ".demo-data"
    shutil.rmtree(tmp, ignore_errors=True)
    with mock.patch.object(config, "DOSSIER_DATA", tmp), \
         mock.patch.object(collecte, "DOSSIER_DATA", tmp), \
         mock.patch.object(collecte, "DOSSIER_ARTICLES", tmp / "articles"), \
         mock.patch.object(resume, "CACHE", tmp / "resumes.json"), \
         mock.patch.object(resume, "DOSSIER_DATA", tmp), \
         mock.patch.object(resume, "PAUSE_ENTRE_APPELS", 0), \
         mock.patch.object(resume, "generer", faux_generer), \
         mock.patch.object(site, "DOSSIER_SITE", SORTIE), \
         mock.patch.object(site, "charger_medias", lambda: MEDIAS), \
         mock.patch.object(localisation, "charger_referentiel", lambda: REFERENTIEL), \
         mock.patch.object(collecte.requests, "get", faux_get):
        from cockpit import pipeline
        with mock.patch.object(pipeline, "collecter", lambda: collecte.collecter(MEDIAS, threads=4)):
            pipeline.main([])
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Démo générée dans {SORTIE}")


if __name__ == "__main__":
    main()
