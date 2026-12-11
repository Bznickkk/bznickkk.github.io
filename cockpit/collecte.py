"""Collecte des flux RSS de tous les médias.

On ne garde que le titre, le lien, la date et un court extrait.
L'extrait sert uniquement en interne (regroupement et résumé) : il n'est
jamais affiché sur le site, pour respecter le droit voisin des éditeurs de presse.
"""

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import unescape
from urllib.parse import urljoin

import feedparser
import requests

from .config import DOSSIER_ARTICLES, DOSSIER_DATA, JOURS_CONSERVATION, charger_medias

ENTETES = {
    # Identification honnête, au format attendu par les serveurs (certains refusent les robots sans « Mozilla »)
    "User-Agent": "Mozilla/5.0 (compatible; LibraMediaBot/1.0; +https://libra-media.github.io/sources.html)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.6",
}
# Ancienne identification, qui fonctionnait avec certains sites : essayée si la première est refusée
ENTETES_SECOURS = {"User-Agent": "LibraMediaBot/1.0 (agregateur de titres et de liens; respecte robots.txt)"}
DELAI = 20


def _telecharger(url):
    try:
        r = requests.get(url, headers=ENTETES, timeout=DELAI)
        r.raise_for_status()
        return r
    except requests.HTTPError:
        r = requests.get(url, headers=ENTETES_SECOURS, timeout=DELAI)
        r.raise_for_status()
        return r


def _nettoyer(texte, limite=400):
    texte = re.sub(r"<[^>]+>", " ", unescape(texte or ""))
    texte = re.sub(r"\s+", " ", texte).strip()
    return texte[:limite]


def _date(entree):
    for cle in ("published_parsed", "updated_parsed"):
        t = entree.get(cle)
        if t:
            d = datetime(*t[:6], tzinfo=timezone.utc)
            # Certains flux annoncent des dates dans le futur : on les ramène à maintenant
            return min(d, datetime.now(timezone.utc))
    return datetime.now(timezone.utc)


SUFFIXES_FLUX = ["/rss.xml", "/rss", "/feed", "/rss/une.xml", "/arc/outboundfeeds/rss/?outputType=xml", "/spip.php?page=backend"]


def decouvrir_flux(site):
    """Cherche le flux RSS/Atom déclaré dans la page d'accueil d'un site."""
    try:
        r = _telecharger(site)
    except requests.RequestException:
        return None
    for balise in re.findall(r"<link[^>]+>", r.text, flags=re.I):
        if re.search(r"application/(rss|atom)\+xml", balise, re.I):
            m = re.search(r'href=["\']([^"\']+)', balise, re.I)
            if m:
                return urljoin(site, unescape(m.group(1)))
    return None


def lire_flux(media):
    """Renvoie (liste d'articles, url utilisée, erreur éventuelle)."""
    flux_conf = media.get("flux") or []
    if isinstance(flux_conf, str):
        flux_conf = [flux_conf]
    essais = [u for u in flux_conf if u]
    url = essais[0] if essais else ""
    if media.get("site"):
        essais.append("__decouverte__")
        # Adresses de flux les plus courantes, essayées en dernier recours
        base = media["site"].rstrip("/")
        essais += [base + suffixe for suffixe in SUFFIXES_FLUX]

    derniere_erreur = "aucun flux"
    for essai in essais:
        if essai == "__decouverte__":
            essai = decouvrir_flux(media["site"])
            if not essai or essai == url:
                continue
        try:
            r = _telecharger(essai)
            flux = feedparser.parse(r.content)
        except requests.RequestException as e:
            derniere_erreur = e.__class__.__name__
            continue
        if not flux.entries:
            derniere_erreur = "flux vide ou illisible"
            continue
        # Seuls les liens web classiques sont gardés (jamais de « javascript: » ou « data: » venus d'un flux)
        return [_article(media, e) for e in flux.entries
                if e.get("link", "").strip().lower().startswith(("https://", "http://"))], essai, None
    return [], None, derniere_erreur


def _article(media, e):
    lien = e.get("link", "").strip()
    return {
        "id": hashlib.sha1(lien.encode()).hexdigest()[:16],
        "titre": _nettoyer(e.get("title"), 300),
        "lien": lien,
        "date": _date(e).isoformat(),
        "media": media["nom"],
        "type": media.get("type", "national"),
        "region_source": media.get("region") or "",
        "extrait": _nettoyer(e.get("summary") or e.get("description")),
    }


def charger_articles(jours=JOURS_CONSERVATION):
    """Charge tous les articles stockés sur les N derniers jours."""
    limite = datetime.now(timezone.utc) - timedelta(days=jours)
    articles = {}
    for fichier in sorted(DOSSIER_ARTICLES.glob("*.json")):
        for a in json.loads(fichier.read_text(encoding="utf-8")):
            if datetime.fromisoformat(a["date"]) >= limite:
                articles[a["id"]] = a
    return list(articles.values())


def enregistrer(nouveaux):
    """Range les articles par jour de publication, sans doublon."""
    DOSSIER_ARTICLES.mkdir(parents=True, exist_ok=True)
    par_jour = {}
    for a in nouveaux:
        par_jour.setdefault(a["date"][:10], []).append(a)
    ajoutes = 0
    for jour, liste in par_jour.items():
        chemin = DOSSIER_ARTICLES / f"{jour}.json"
        existants = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else []
        index = {a["id"]: a for a in existants}
        for a in liste:
            if a["id"] not in index:
                ajoutes += 1
            index[a["id"]] = {**index.get(a["id"], {}), **a}
        chemin.write_text(json.dumps(list(index.values()), ensure_ascii=False, indent=0), encoding="utf-8")
    return ajoutes


def purger():
    """Supprime les fichiers d'articles plus vieux que la durée de conservation."""
    limite = (datetime.now(timezone.utc) - timedelta(days=JOURS_CONSERVATION)).date().isoformat()
    for fichier in DOSSIER_ARTICLES.glob("*.json"):
        if fichier.stem < limite:
            fichier.unlink()


def collecter(medias=None, threads=12):
    medias = medias or charger_medias()
    debut = time.time()
    rapport, tous = [], []
    with ThreadPoolExecutor(max_workers=threads) as pool:
        for media, (articles, url, err) in zip(medias, pool.map(lire_flux, medias)):
            tous.extend(articles)
            rapport.append({"media": media["nom"], "flux_utilise": url, "articles": len(articles), "erreur": err})
    ajoutes = enregistrer(tous)
    purger()
    DOSSIER_DATA.mkdir(exist_ok=True)
    (DOSSIER_DATA / "rapport_flux.json").write_text(
        json.dumps({"date": datetime.now(timezone.utc).isoformat(), "sources": rapport}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    ok = sum(1 for r in rapport if r["articles"])
    print(f"[collecte] {ok}/{len(medias)} sources actives, {len(tous)} articles lus, {ajoutes} nouveaux ({time.time()-debut:.0f}s)")
    return rapport
