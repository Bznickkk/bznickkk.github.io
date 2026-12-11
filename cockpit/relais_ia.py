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


def _disponible(f):
    if f["cle"] and not os.getenv(f["cle"]):
        return False  # clé non renseignée : on saute ce fournisseur
    if not os.getenv(f["modele"]):
        return False
    return time.time() >= _en_pause_jusqua.get(f["nom"], 0)


def generer(prompt, systeme="Tu es un rédacteur neutre et factuel.", max_tokens=600):
    """Envoie le prompt au premier fournisseur disponible et renvoie le texte."""
    erreurs = []
    for f in FOURNISSEURS:
        if not _disponible(f):
            continue

        entetes = {"Content-Type": "application/json"}
        if f["cle"]:
            entetes["Authorization"] = f"Bearer {os.getenv(f['cle'])}"

        corps = {
            "model": os.getenv(f["modele"]),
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

        texte = r.json()["choices"][0]["message"]["content"]
        print(f"[relais] résumé produit par {f['nom']}")
        return texte

    raise AucunFournisseurDisponible(" | ".join(erreurs) or "aucune clé configurée")


if __name__ == "__main__":
    # Petit test : python relais_ia.py
    print(generer("Résume en une phrase : la mairie d'Alès inaugure un nouveau parc."))
