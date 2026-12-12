"""Vérifications de faits publiées par les rédactions (« fact-checking »).

Ces rubriques ne sont pas comptées comme des médias à part (Les Décodeurs sont
au Monde, CheckNews à Libération…) : elles ont leur propre page, « Vrai ou faux ».
Comme pour les autres flux, seuls le titre, le lien et la date sont gardés.
Bloc facultatif : une source en panne est simplement ignorée.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import feedparser
import requests

from .collecte import _nettoyer

SOURCES = [
    {"nom": "Les Décodeurs (Le Monde)", "flux": "https://www.lemonde.fr/les-decodeurs/rss_full.xml", "chemin": "/les-decodeurs/"},
    {"nom": "CheckNews (Libération)", "flux": "https://www.liberation.fr/arc/outboundfeeds/rss/category/checknews/?outputType=xml"},
    {"nom": "Vrai ou Fake (franceinfo)", "flux": "https://www.francetvinfo.fr/vrai-ou-fake.rss"},
    {"nom": "Fake Off (20 Minutes)", "flux": "https://www.20minutes.fr/feeds/rss-fake-off.xml"},
]
JOURS = 21  # au-delà, une vérification sort de la page


def _lire(source):
    try:
        r = requests.get(source["flux"], timeout=20, headers={"User-Agent": "LibraMediaBot/1.0"})
        r.raise_for_status()
        flux = feedparser.parse(r.content)
    except Exception as e:
        print(f"[vérifications] {source['nom']} indisponible ({e.__class__.__name__})")
        return []
    limite = datetime.now(timezone.utc) - timedelta(days=JOURS)
    res = []
    for e in flux.entries:
        lien = (e.get("link") or "").strip()
        t = e.get("published_parsed") or e.get("updated_parsed")
        if not lien.lower().startswith(("https://", "http://")) or not t:
            continue
        if source.get("chemin") and source["chemin"] not in lien:  # flux qui mêle d'autres articles
            continue
        date = datetime(*t[:6], tzinfo=timezone.utc)
        if date < limite:
            continue
        res.append({"source": source["nom"], "titre": _nettoyer(e.get("title"), 300), "lien": lien,
                    "date": min(date, datetime.now(timezone.utc)).isoformat()})
    return res


def charger(sources=SOURCES):
    """Renvoie les vérifications récentes, les plus récentes d'abord (liste vide en cas de panne)."""
    try:
        with ThreadPoolExecutor(4) as ex:
            items = [v for lot in ex.map(_lire, sources) for v in lot if v["titre"]]
    except Exception as e:  # le site doit se publier quoi qu'il arrive
        print(f"[vérifications] ignorées ({e.__class__.__name__})")
        return []
    vus, uniques = set(), []
    for v in sorted(items, key=lambda v: v["date"], reverse=True):
        if v["lien"] not in vus:
            vus.add(v["lien"])
            uniques.append(v)
    print(f"[vérifications] {len(uniques)} vérifications récentes")
    return uniques
