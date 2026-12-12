"""Intentions de vote à la présidentielle 2027, d'après les sondages publiés.

Source : jeu de données ouvert « Présidentielle 2027 : sondages, candidatures et
projection départementale » (association Repère 2027, data.gouv.fr, Licence
Ouverte 2.0), construit à partir des notices de la Commission des sondages.
Téléchargé à chaque mise à jour, copie locale en secours.

Loi n° 77-808 du 19 juillet 1977 : chaque sondage est affiché avec l'institut,
le commanditaire, les dates, l'échantillon et le lien vers sa notice, et aucun
sondage n'est publié la veille ni le jour d'un tour de scrutin.
"""

import csv
import io
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import DOSSIER_DATA

URL = "https://www.data.gouv.fr/api/1/datasets/r/54d50b8c-828d-472e-9685-d658790e5558"
PAGE = "https://www.data.gouv.fr/datasets/presidentielle-2027-sondages-candidatures-et-projection-departementale"
CACHE = DOSSIER_DATA / "sondages.csv"
PARIS = ZoneInfo("Europe/Paris")
# Périodes sans aucun sondage : du vendredi 22 h (marge pour la mise à jour horaire)
# jusqu'à la fermeture des derniers bureaux de vote le dimanche à 20 h, heure de Paris.
SILENCE = [(datetime(2027, 4, 16, 22, tzinfo=PARIS), datetime(2027, 4, 18, 20, 30, tzinfo=PARIS)),
           (datetime(2027, 4, 30, 22, tzinfo=PARIS), datetime(2027, 5, 2, 20, 30, tzinfo=PARIS))]


def periode_de_silence(maintenant=None):
    m = maintenant or datetime.now(PARIS)
    return any(debut <= m <= fin for debut, fin in SILENCE)


def _n(t):
    t = "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def _colonne(entetes, *motifs, sauf=()):
    for motif in motifs:
        for e in entetes:
            if motif in _n(e) and not any(s in _n(e) for s in sauf):
                return e
    return None


def _nombre(v):
    try:
        return float(str(v).replace(",", ".").replace("%", "").strip())
    except ValueError:
        return None


def _date(v):
    v = (v or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S", "%d-%m-%Y"):
        try:
            return datetime.strptime(v[:len(fmt) + 2].strip(), fmt).date()
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", v)
    return datetime(int(m[1]), int(m[2]), int(m[3])).date() if m else None


def _texte():
    try:
        r = requests.get(URL, timeout=30, headers={"User-Agent": "LibraMediaBot/1.0"})
        r.raise_for_status()
        texte = r.content.decode("utf-8-sig")
        if texte.lstrip().startswith("<"):
            raise ValueError("page HTML reçue au lieu du CSV")  # ne pas écraser la bonne copie locale
        DOSSIER_DATA.mkdir(exist_ok=True)
        CACHE.write_text(texte, encoding="utf-8")
        return texte
    except Exception as e:
        print(f"[sondages] téléchargement impossible ({e.__class__.__name__}), copie locale utilisée")
        return CACHE.read_text(encoding="utf-8") if CACHE.exists() else ""


def _dialecte(texte):
    """Dialecte CSV : d'abord le détecteur de Python (comportement d'origine),
    puis, s'il échoue (textes pleins de virgules comme « 32,5 »), le séparateur
    le plus fréquent dans la ligne d'en-tête, hors des champs entre guillemets."""
    try:
        return csv.Sniffer().sniff(texte[:4000], delimiters=",;\t")
    except csv.Error:
        pass
    entete = texte.splitlines()[0] if texte.strip() else ""
    hors_guillemets = "".join(morceau for i, morceau in enumerate(entete.split('"')) if i % 2 == 0)
    compte = {s: hors_guillemets.count(s) for s in (";", ",", "\t")}
    meilleur = max(compte, key=compte.get)
    if not compte[meilleur]:
        return None

    class Dialecte(csv.excel):
        delimiter = meilleur
        skipinitialspace = True
    return Dialecte


def charger():
    """Renvoie {"sondages": [...], "candidats": [...], "maj": date} ou None si rien d'exploitable.

    Les sondages sont un bloc facultatif : une source illisible ne doit jamais
    empêcher la mise à jour du reste du site.
    """
    try:
        return _charger()
    except Exception as e:
        print(f"[sondages] source illisible ({e.__class__.__name__}: {e}), bloc non affiché")
        return None


def _charger():
    texte = _texte()
    if not texte.strip():
        return None
    texte = texte.lstrip("﻿")
    dialecte = _dialecte(texte)
    if not dialecte:
        print("[sondages] séparateur introuvable, bloc non affiché")
        return None
    lignes = list(csv.DictReader(io.StringIO(texte), dialect=dialecte))
    if not lignes:
        return None
    E = list(lignes[0].keys())
    print(f"[sondages] colonnes : {E}")
    col = {
        "institut": _colonne(E, "institut"),
        "commanditaire": _colonne(E, "commanditaire", "client", "media"),
        "fin": _colonne(E, "date_fin", "fin_terrain", "terrain_fin", "fin"),
        "debut": _colonne(E, "date_debut", "debut_terrain", "terrain_debut", "debut"),
        "date": _colonne(E, "publication", "date"),
        "echantillon": _colonne(E, "echantillon", "taille", "nb_interroges", "n_"),
        "tour": _colonne(E, "tour"),
        "hypothese": _colonne(E, "hypothese", "scenario", "configuration", "hyp"),
        "candidat": _colonne(E, "candidat", "personnalite", "nom"),
        "score": _colonne(E, "score", "intention", "pourcentage", "pct", "valeur", "resultat"),
        "notice": _colonne(E, "notice", "url", "lien", "source"),
        "marge": _colonne(E, "marge"),
    }
    if not (col["institut"] and col["candidat"] and col["score"]):
        print(f"[sondages] colonnes non reconnues, rien n'est affiché : {col}")
        return None

    sondages = {}
    for l in lignes:
        score = _nombre(l.get(col["score"]))
        if score is None:
            continue
        if score <= 1:  # proportions écrites 0,32 au lieu de 32
            score *= 100
        tour = l.get(col["tour"], "1") if col["tour"] else "1"
        tour = "2" if "2" in str(tour) else "1"
        fin = _date(l.get(col["fin"] or col["date"] or "", ""))
        cle = (l.get(col["institut"], ""), str(fin), tour, l.get(col["hypothese"], "") if col["hypothese"] else "")
        s = sondages.setdefault(cle, {
            "institut": l.get(col["institut"], "").strip(),
            "commanditaire": (l.get(col["commanditaire"]) or "").strip() if col["commanditaire"] else "",
            "debut": _date(l.get(col["debut"], "")) if col["debut"] else None,
            "fin": fin,
            "echantillon": (l.get(col["echantillon"]) or "").strip() if col["echantillon"] else "",
            "marge": (l.get(col["marge"]) or "").strip() if col["marge"] else "",
            "tour": tour,
            "hypothese": (l.get(col["hypothese"]) or "").strip() if col["hypothese"] else "",
            "notice": (l.get(col["notice"]) or "").strip() if col["notice"] else "",
            "scores": [],
        })
        s["scores"].append({"candidat": l.get(col["candidat"], "").strip(), "score": round(score, 1)})
    liste = [s for s in sondages.values() if s["fin"] and s["institut"]]
    for s in liste:
        s["scores"].sort(key=lambda x: -x["score"])
        if not s["notice"].startswith(("https://", "http://")):
            s["notice"] = ""
    liste.sort(key=lambda s: (s["fin"], s["institut"]), reverse=True)
    if not liste:
        return None

    # Fourchette par candidat au 1er tour, sur les sondages des 30 jours précédant le plus récent
    dernier = liste[0]["fin"]
    recents = [s for s in liste if s["tour"] == "1" and s["fin"] >= dernier - timedelta(days=30)]
    par_candidat = {}
    for s in recents:
        for x in s["scores"]:
            par_candidat.setdefault(x["candidat"], []).append(x["score"])
    candidats = [{"nom": n, "min": min(v), "max": max(v), "moyenne": round(sum(v) / len(v), 1), "nb": len(v)}
                 for n, v in par_candidat.items() if n and not re.search(r"blanc|nul|abstention|autre|nsp", _n(n))]
    candidats.sort(key=lambda c: -c["moyenne"])
    instituts = sorted({s["institut"] for s in recents})
    print(f"[sondages] {len(liste)} hypothèses de sondage, dernier terrain le {dernier}")
    return {"sondages": liste[:40], "candidats": candidats, "dernier": dernier, "instituts": instituts,
            "nb_recents": len(recents), "source": PAGE}
