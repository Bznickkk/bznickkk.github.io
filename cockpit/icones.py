"""Petites icônes des médias (favicons), pour reconnaître une source d'un coup d'œil.

Récupérées une fois sur le site de chaque média puis gardées dans data/icones/,
et servies depuis notre propre site : le navigateur du lecteur ne contacte
aucun service tiers.
"""

import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import urljoin

import requests

from .collecte import ENTETES
from .config import DOSSIER_DATA

DOSSIER = DOSSIER_DATA / "icones"
TYPES = {"image/png": "png", "image/x-icon": "ico", "image/vnd.microsoft.icon": "ico", "image/svg+xml": "svg",
         "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


def slug(nom):
    t = "".join(c for c in unicodedata.normalize("NFD", nom.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def existante(nom):
    for f in DOSSIER.glob(slug(nom) + ".*"):
        return f.name
    return None


def _une(media):
    try:
        _une_sans_garde(media)
    except Exception:
        pass  # une icône manquante ne doit jamais bloquer la mise à jour


def _une_sans_garde(media):
    site = media.get("site")
    if not site or existante(media["nom"]):
        return
    candidats = []
    try:
        r = requests.get(site, headers=ENTETES, timeout=12)
        for balise in re.findall(r"<link[^>]+>", r.text[:200000], re.I):
            if re.search(r'rel=["\'][^"\']*icon', balise, re.I):
                m = re.search(r'href=["\']([^"\']+)', balise, re.I)
                if m:
                    taille = re.search(r'sizes=["\'](\d+)', balise)
                    candidats.append((int(taille.group(1)) if taille else 16, urljoin(r.url, unescape(m.group(1)))))
    except requests.RequestException:
        pass
    candidats.sort(key=lambda c: abs(c[0] - 64))
    urls = [u for _, u in candidats] + [urljoin(site, "/favicon.ico")]
    for u in urls[:4]:
        try:
            r = requests.get(u, headers=ENTETES, timeout=12)
            ctype = r.headers.get("content-type", "").split(";")[0].strip()
            if r.ok and ctype in TYPES and 0 < len(r.content) < 300_000:
                DOSSIER.mkdir(parents=True, exist_ok=True)
                (DOSSIER / f"{slug(media['nom'])}.{TYPES[ctype]}").write_bytes(r.content)
                return
        except requests.RequestException:
            continue


def recuperer(medias):
    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(_une, medias))
    print(f"[icônes] {len(list(DOSSIER.glob('*')))} icônes de médias disponibles" if DOSSIER.exists() else "[icônes] aucune")
