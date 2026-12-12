"""Regroupe les articles qui parlent du même événement.

Sans IA payante : on compare les titres et extraits (TF-IDF + similarité cosinus).
Un article rejoint un sujet existant si sa ressemblance moyenne avec les
articles du sujet dépasse un seuil et s'il a été publié à moins de 36 h d'écart.
"""

import hashlib
import unicodedata
from datetime import datetime

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

STOPWORDS = sorted(set("""
a au aux avec ce ces cet cette dans de des du elle en et eux il ils je la le les leur lui ma mais me même mes moi mon
ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous
été être avoir ont est sont fait faire plus après avant contre entre sans sous selon depuis comme alors aussi
encore très tout tous toute toutes déjà ans an jour jours hier aujourd demain via vidéo direct info infos
""".split()))
STOPWORDS = sorted({"".join(c for c in unicodedata.normalize("NFD", m) if unicodedata.category(c) != "Mn") for m in STOPWORDS})

SEUIL = 0.35
ECART_MAX_H = 36


def _id_sujet(articles):
    base = "|".join(sorted(a["id"] for a in articles[:5]))
    return hashlib.sha1(base.encode()).hexdigest()[:12]


def regrouper(articles):
    """Renvoie une liste de sujets triés du plus couvert au moins couvert."""
    if not articles:
        return []
    textes = [f"{a['titre']} {a['titre']} {a.get('extrait', '')}" for a in articles]
    vect = TfidfVectorizer(stop_words=STOPWORDS, ngram_range=(1, 1), max_df=0.5 if len(articles) > 20 else 1.0,
                           sublinear_tf=True, strip_accents="unicode", lowercase=True)
    try:
        X = vect.fit_transform(textes).astype(np.float32)
    except ValueError:
        return []
    S = (X @ X.T).toarray()
    dates = np.array([datetime.fromisoformat(a["date"]).timestamp() for a in articles])

    n = len(articles)
    etiquettes = np.full(n, -1)
    nb_sujets = 0
    for i in np.argsort(-dates):  # du plus récent au plus ancien
        deja = etiquettes >= 0
        proches = deja & (np.abs(dates - dates[i]) <= ECART_MAX_H * 3600)
        if proches.any():
            sommes = np.bincount(etiquettes[proches], weights=S[i, proches], minlength=nb_sujets)
            comptes = np.bincount(etiquettes[proches], minlength=nb_sujets)
            moyennes = np.divide(sommes, comptes, out=np.zeros_like(sommes), where=comptes > 0)
            k = int(np.argmax(moyennes))
            if moyennes[k] >= SEUIL:
                etiquettes[i] = k
                continue
        etiquettes[i] = nb_sujets
        nb_sujets += 1

    resultat = []
    for k in range(nb_sujets):
        arts = sorted((articles[i] for i in np.where(etiquettes == k)[0]), key=lambda a: a["date"], reverse=True)
        medias = sorted({a["media"] for a in arts})
        resultat.append({
            "id": _id_sujet(arts),
            "titre": arts[-1]["titre"],
            "articles": arts,
            "medias": medias,
            "nb_medias": len(medias),
            "date": arts[0]["date"],
        })
    resultat.sort(key=lambda s: (s["nb_medias"], len(s["articles"]), s["date"]), reverse=True)
    return resultat
