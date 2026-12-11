"""Repère les sujets qui parlent d'une condamnation et leur associe
le comparatif des peines maximales (France / autres pays)."""

import re
import unicodedata

from .config import charger_peines

# Mots qui indiquent qu'une décision de justice a été rendue
DECISION = re.compile(
    r"\b(condamn\w*|écop\w*|réclusion|ans de prison|ans ferme|peine de|perpétuité|verdict|jugé coupable|reconnu coupable)\b",
    re.I,
)


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def detecter(sujet, referentiel=None):
    ref = referentiel or charger_peines()
    texte = " ".join(f"{a['titre']} {a.get('extrait', '')}" for a in sujet["articles"][:10])
    if not DECISION.search(texte):
        return None
    t = _norm(texte)
    # On teste les infractions de la plus précise à la plus générale
    for inf in sorted(ref["infractions"], key=lambda i: -max(len(m) for m in i["mots_cles"])):
        if any(re.search(r"\b" + re.escape(_norm(m)) + r"\b", t) for m in inf["mots_cles"]):
            return inf["id"]
    return None


def tableau(referentiel=None):
    """Prépare les données du comparatif pour l'affichage."""
    ref = referentiel or charger_peines()
    lignes = []
    for inf in ref["infractions"]:
        fr = inf["peines"].get("FR") or {}
        cases = []
        for code, nom in ref["pays"].items():
            p = inf["peines"].get(code)
            if p:
                ecart = None
                if code != "FR" and fr.get("annees") and p.get("annees"):
                    if p["annees"] > fr["annees"]:
                        ecart = "plus"
                    elif p["annees"] < fr["annees"]:
                        ecart = "moins"
                    else:
                        ecart = "egal"
                cases.append({"code": code, "pays": nom, **p, "ecart": ecart})
            else:
                cases.append({"code": code, "pays": nom, "max": None})
        lignes.append({"id": inf["id"], "libelle": inf["libelle"], "cases": cases, "note": inf.get("note", "")})
    return lignes


NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
           "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
           "dix-huit": 18, "vingt": 20, "vingt-cinq": 25, "trente": 30}
_N = r"(\d+|" + "|".join(sorted(NOMBRES, key=len, reverse=True)) + r")"
PEINE_ANS = re.compile(_N + r"\s+ans?\s+(de prison|d'emprisonnement|de réclusion(?: criminelle)?|ferme|de détention)", re.I)
PEINE_MOIS = re.compile(_N + r"\s+mois\s+(de prison|d'emprisonnement|ferme)", re.I)
PERPETUITE = re.compile(r"(réclusion criminelle à perpétuité|prison à perpétuité|condamné à (?:la )?perpétuité)", re.I)
SURSIS = re.compile(r"avec sursis|\bsursis\b", re.I)


def _nombre(s):
    return float(s) if s.isdigit() else float(NOMBRES.get(s.lower(), 0))


def extraire_peine(sujet):
    """Cherche dans les titres et extraits la peine prononcée. Renvoie None si rien de clair."""
    for a in sujet["articles"][:10]:
        texte = f"{a['titre']} {a.get('extrait', '')}"
        if re.search(r"\b(requis|réclam|encour|risque)\w*", texte, re.I) and not DECISION.search(a["titre"]):
            continue  # réquisitions ou peine encourue, pas une décision
        m = PERPETUITE.search(texte)
        if m:
            return {"texte": "réclusion criminelle à perpétuité", "annees": 999, "sursis": False, "media": a["media"]}
        m = PEINE_ANS.search(texte)
        if m and _nombre(m.group(1)):
            return {"texte": m.group(0), "annees": _nombre(m.group(1)), "sursis": bool(SURSIS.search(texte)),
                    "media": a["media"]}
        m = PEINE_MOIS.search(texte)
        if m and _nombre(m.group(1)):
            return {"texte": m.group(0), "annees": round(_nombre(m.group(1)) / 12, 2),
                    "sursis": bool(SURSIS.search(texte)), "media": a["media"]}
    return None


def contexte(infraction_id, peine, referentiel=None):
    """Prépare l'encart affiché sous un article : peine prononcée, maximum français,
    maximums étrangers et autres infractions françaises punies autant ou plus."""
    ref = referentiel or charger_peines()
    ligne = next((l for l in tableau(ref) if l["id"] == infraction_id), None)
    if not ligne:
        return None
    fr = next((c for c in ligne["cases"] if c["code"] == "FR"), {})
    res = {"infraction": ligne, "fr": fr, "prononcee": peine}
    if peine and fr.get("annees") and fr["annees"] < 999 and peine["annees"] < 999:
        res["part_du_max"] = round(100 * peine["annees"] / fr["annees"])
    if fr.get("annees"):
        res["plus_lourdes"] = [e for e in ref.get("echelle_fr", [])
                               if e["annees"] >= fr["annees"] and _norm(e["libelle"].split(" (")[0])
                               not in _norm(ligne["libelle"])][:5]
    return res
