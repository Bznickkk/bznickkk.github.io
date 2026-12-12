"""Propriétaire final de chaque média.

Source : jeu de données « Médias français : qui possède quoi ? » publié sur
data.gouv.fr (licence ODC-BY), construit à partir de la carte d'Acrimed et du
Monde diplomatique. Téléchargé à chaque mise à jour, copie locale en secours.
Seuls les médias qui y figurent ont un propriétaire affiché : on n'invente rien.
"""

import csv
import io
import re
import unicodedata

import requests

from .config import DOSSIER_DATA

URL = "https://www.data.gouv.fr/api/1/datasets/r/b6f3f5ae-6a2d-4a64-bae6-a15d273add34"
PAGE = "https://www.data.gouv.fr/datasets/medias-francais-qui-possede-quoi"
CACHE = DOSSIER_DATA / "proprietaires.csv"


def _cle(nom):
    t = "".join(c for c in unicodedata.normalize("NFD", nom.lower()) if unicodedata.category(c) != "Mn")
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    t = re.sub(r"^(le|la|les|l) ", "", t.strip())
    return t.replace(" ", "")


def charger():
    """Renvoie {clé normalisée: propriétaire final}."""
    texte = ""
    try:
        r = requests.get(URL, timeout=30, headers={"User-Agent": "LibraMediaBot/1.0"})
        r.raise_for_status()
        texte = r.content.decode("utf-8-sig")
        if texte.lstrip().startswith("<"):
            raise ValueError("page HTML reçue au lieu du CSV")  # ne pas écraser la bonne copie locale
        DOSSIER_DATA.mkdir(exist_ok=True)
        CACHE.write_text(texte, encoding="utf-8")
    except Exception as e:
        print(f"[propriétaires] téléchargement impossible ({e.__class__.__name__}), copie locale utilisée")
        texte = CACHE.read_text(encoding="utf-8") if CACHE.exists() else ""
    if not texte:
        return {}
    try:
        dialecte = csv.Sniffer().sniff(texte[:2000], delimiters=",;\t")
        lignes = list(csv.reader(io.StringIO(texte), dialecte))
    except csv.Error as e:
        # Bloc facultatif (les propriétaires de config/medias.yaml prennent le relais) :
        # une source illisible ne doit pas arrêter la mise à jour du site.
        print(f"[propriétaires] source illisible ({e}), propriétaires du fichier de configuration seuls")
        return {}
    res = {}
    for l in lignes[1:]:
        if len(l) >= 2 and l[0].strip() and l[1].strip():
            res[_cle(l[0])] = l[1].strip()
    print(f"[propriétaires] {len(res)} médias avec leur propriétaire")
    return res


# Nos noms de médias qui diffèrent de ceux du jeu de données (même titre, ou même groupe documenté)
ALIAS = {
    "Le Nouvel Obs": "L'Obs", "Le JDD": "Le Journal du Dimanche", "TF1 Info": "TF1",
    "LCP": "LCP Public Sénat", "Public Sénat": "LCP Public Sénat", "Dernières Nouvelles d'Alsace": "DNA",
    "Le Journal de Saône-et-Loire": "Le Progrès", "i24NEWS (français)": "i24",
    "Outre-mer la 1ère": "France 3", "Guadeloupe la 1ère": "France 3", "Martinique la 1ère": "France 3",
    "Guyane la 1ère": "France 3", "Réunion la 1ère": "France 3", "Mayotte la 1ère": "France 3",
}


def proprietaire(nom_media, table):
    """Cherche le propriétaire d'un média, nom exact d'abord, puis sans les précisions (« France 3 Bretagne » → « France 3 »)."""
    cle = _cle(ALIAS.get(nom_media, nom_media))
    if cle in table:
        return table[cle]
    for k, v in table.items():
        if len(k) >= 5 and cle.startswith(k):
            return v
    return None
