"""Chemins, chargement de la configuration et référentiel des régions."""

from pathlib import Path
import yaml

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_CONFIG = RACINE / "config"
DOSSIER_DATA = RACINE / "data"
DOSSIER_ARTICLES = DOSSIER_DATA / "articles"
DOSSIER_SITE = RACINE / "public"
DOSSIER_TEMPLATES = RACINE / "site" / "templates"
DOSSIER_STATIC = RACINE / "site" / "static"

# Durée de conservation des articles (titre + lien + date uniquement)
JOURS_CONSERVATION = 30  # au-delà, les articles sont effacés pour de bon
# Fenêtre utilisée pour construire les sujets du moment
HEURES_SUJETS = 36

NOM_SITE = "Libra Média"
SIGNALER = "https://github.com/libra-media/libra-media.github.io/issues/new"  # signalement public d'une erreur
SLOGAN = "Toute l'actualité française, toutes les sources, au même endroit."

REGIONS = {
    "11": ("Île-de-France", "ile-de-france"),
    "24": ("Centre-Val de Loire", "centre-val-de-loire"),
    "27": ("Bourgogne-Franche-Comté", "bourgogne-franche-comte"),
    "28": ("Normandie", "normandie"),
    "32": ("Hauts-de-France", "hauts-de-france"),
    "44": ("Grand Est", "grand-est"),
    "52": ("Pays de la Loire", "pays-de-la-loire"),
    "53": ("Bretagne", "bretagne"),
    "75": ("Nouvelle-Aquitaine", "nouvelle-aquitaine"),
    "76": ("Occitanie", "occitanie"),
    "84": ("Auvergne-Rhône-Alpes", "auvergne-rhone-alpes"),
    "93": ("Provence-Alpes-Côte d'Azur", "provence-alpes-cote-d-azur"),
    "94": ("Corse", "corse"),
    "01": ("Guadeloupe", "guadeloupe"),
    "02": ("Martinique", "martinique"),
    "03": ("Guyane", "guyane"),
    "04": ("La Réunion", "la-reunion"),
    "06": ("Mayotte", "mayotte"),
}

TYPES_MEDIA = {
    "national": "Média national privé",
    "regional": "Presse régionale",
    "public": "Service public",
    "pure_player": "Média 100 % en ligne",
    "international": "Média international",
    "agence": "Institution / source officielle",
}


def charger_yaml(nom):
    with open(DOSSIER_CONFIG / nom, encoding="utf-8") as f:
        return yaml.safe_load(f)


def charger_medias():
    return charger_yaml("medias.yaml")["medias"]


def charger_peines():
    return charger_yaml("peines.yaml")
