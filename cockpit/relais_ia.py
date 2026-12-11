"""
Module de relais entre fournisseurs d'IA gratuits pour Libra Média.

Le script essaie les fournisseurs dans l'ordre. Quand l'un renvoie une erreur
de quota (429) ou tombe en panne, il est mis en pause un moment et le suivant
prend le relais. Ollama (modèle local sur le PC) sert de dernier recours.

Tous ces fournisseurs acceptent le même format de requête (compatible OpenAI),
donc un seul code suffit.

Configuration : mettre les clés et les noms de modèles dans des variables
d'environnement (ou dans les "Secrets" de GitHub Actions), jamais dans le code.
Les noms de modèles gratuits changent souvent : vérifier la liste à jour sur
le site de chaque fournisseur avant de les renseigner.

    GEMINI_API_KEY, GEMINI_MODEL
    GROQ_API_KEY, GROQ_MODEL
    MISTRAL_API_KEY, MISTRAL_MODEL
    OPENROUTER_API_KEY, OPENROUTER_MODEL
    OLLAMA_MODEL            (ex. le nom du modèle installé avec "ollama pull")

Dépendance : pip install requests
"""

import os
import re
import time
import requests

FOURNISSEURS = [
    {
        "nom": "Gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "cle": "GEMINI_API_KEY",
        "modele": "GEMINI_MODEL",
    },
    {
        "nom": "Groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "cle": "GROQ_API_KEY",
        "modele": "GROQ_MODEL",
    },
    {
        "nom": "Mistral",
        "url": "https://api.mistral.ai/v1/chat/completions",
        "cle": "MISTRAL_API_KEY",
        "modele": "MISTRAL_MODEL",
    },
    {
        "nom": "OpenRouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "cle": "OPENROUTER_API_KEY",
        "modele": "OPENROUTER_MODEL",
    },
    {
        "nom": "Ollama (PC local)",
        "url": "http://localhost:11434/v1/chat/completions",
        "cle": None,  # pas de clé pour le modèle local
        "modele": "OLLAMA_MODEL",
    },
]

# Temps de pause d'un fournisseur après une erreur de quota, en secondes
PAUSE_QUOTA = 15 * 60
PAUSE_PANNE = 5 * 60

# Moment jusqu'auquel chaque fournisseur est en pause
_en_pause_jusqua = {}


class AucunFournisseurDisponible(Exception):
    pass


_modeles_auto = {}


def _modele(f):
    """Nom du modèle : variable d'environnement, sinon choix automatique pour Gemini."""
    if os.getenv(f["modele"]):
        return os.getenv(f["modele"])
    if f["nom"] != "Gemini" or not os.getenv(f["cle"] or ""):
        return None
    if "Gemini" not in _modeles_auto:
        _modeles_auto["Gemini"] = None
        try:
            r = requests.get(f["url"].replace("/chat/completions", "/models"),
                             headers={"Authorization": f"Bearer {os.getenv(f['cle'])}"}, timeout=30)
            ids = [m["id"].split("/")[-1] for m in r.json().get("data", [])]
            exclus = ("image", "tts", "audio", "live", "embedding", "thinking", "exp", "preview")
            candidats = [i for i in ids if "flash" in i and not any(x in i for x in exclus)]
            # Les modèles « gemini-x.y-flash » d'abord (les plus récents en tête), puis les variantes
            candidats.sort(key=lambda i: (not i.startswith("gemini-"), "lite" in i, [-int(n) for n in re.findall(r"\d+", i)]))
            _modeles_auto["Gemini"] = candidats[0] if candidats else None
            _modeles_auto["Gemini_suivants"] = candidats[1:6]
            print(f"[relais] modèles Gemini disponibles : {candidats[:6]}, choisi : {_modeles_auto['Gemini']}")
        except Exception as e:
            print(f"[relais] impossible de lister les modèles Gemini ({e.__class__.__name__})")
    return _modeles_auto["Gemini"]


def _disponible(f):
    if f["cle"] and not os.getenv(f["cle"]):
        return False  # clé non renseignée : on saute ce fournisseur
    if not _modele(f):
        return False
    return time.time() >= _en_pause_jusqua.get(f["nom"], 0)


def generer(prompt, systeme="Tu es un rédacteur neutre et factuel.", max_tokens=600, essai=0):
    """Envoie le prompt au premier fournisseur disponible et renvoie le texte."""
    erreurs = []
    for f in FOURNISSEURS:
        if not _disponible(f):
            continue

        entetes = {"Content-Type": "application/json"}
        if f["cle"]:
            entetes["Authorization"] = f"Bearer {os.getenv(f['cle'])}"

        corps = {
            "model": _modele(f),
            "messages": [
                {"role": "system", "content": systeme},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.2,
        }

        try:
            r = requests.post(f["url"], headers=entetes, json=corps, timeout=120)
        except requests.RequestException as e:
            _en_pause_jusqua[f["nom"]] = time.time() + PAUSE_PANNE
            erreurs.append(f"{f['nom']} : injoignable ({e.__class__.__name__})")
            continue

        if r.status_code >= 500 and essai == 0:
            # Surcharge passagère : on réessaie une fois après une courte pause
            time.sleep(10)
            return generer(prompt, systeme, max_tokens, essai=1)
        if r.status_code in (429, 500, 502, 503, 504) and f["nom"] == "Gemini" and not os.getenv(f["modele"]) \
                and _modeles_auto.get("Gemini_suivants"):
            # Quota épuisé ou modèle surchargé : on essaie le modèle Gemini suivant
            _modeles_auto["Gemini"] = _modeles_auto["Gemini_suivants"].pop(0)
            print(f"[relais] quota atteint, passage au modèle {_modeles_auto['Gemini']}")
            return generer(prompt, systeme, max_tokens)
        if r.status_code == 429:
            _en_pause_jusqua[f["nom"]] = time.time() + PAUSE_QUOTA
            erreurs.append(f"{f['nom']} : quota atteint")
            continue
        if r.status_code >= 500:
            _en_pause_jusqua[f["nom"]] = time.time() + PAUSE_PANNE
            erreurs.append(f"{f['nom']} : erreur serveur {r.status_code}")
            continue
        if r.status_code != 200:
            erreurs.append(f"{f['nom']} : erreur {r.status_code} {r.text[:200]}")
            continue

        texte = (r.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
        if not texte.strip():
            erreurs.append(f"{f['nom']} : réponse vide")
            continue
        print(f"[relais] résumé produit par {f['nom']}")
        return texte

    raise AucunFournisseurDisponible(" | ".join(erreurs) or "aucune clé configurée")


if __name__ == "__main__":
    # Petit test : python relais_ia.py
    print(generer("Résume en une phrase : la mairie d'Perpignan inaugure un nouveau parc."))
