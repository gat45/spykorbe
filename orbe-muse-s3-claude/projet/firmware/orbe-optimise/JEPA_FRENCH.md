# JEPA pour le français — découvertes

Date : 17 decembre 2026

## 1. Pioupiou JEPA 1.8 (ricuicui/pioupiou-jepa)

- Modèle français qui tourne sur CPU, sans transformer.
- Prédit des significations, pas des tokens.
- Encodeur → 384 nombres (sens). Pas de vocabulaire → typos et noms inconnus OK.
- Routeur décide qui répond (plusieurs réseaux votent, seuil de confiance).
- Spécialistes : lettres, maths, code, logique, documents, sécurité.
- Vérifications : règles (pas de réseau de neurones) avant affichage.
- Noms, montants, dates copiés de la requête, pas générés (évite hallucination).
- Score : 64,7/100 sur son propre benchmark (1 700 questions, 17 tests).
- 57 fichiers GGUF v3, 1,93 Go. Engine Rust (MIT), poids CC BY-NC 4.0.
- Temps : 56 s pour 1 700 questions (vs 5 284 s pour Mistral 7B). Énergie : 0,18 Wh.
- Mémoire pic : 2,5 Go (vs 5,9 Go pour Mistral 7B).
- French et English uniquement.

### Pertinence pour ORBE
- Architecture sans transformer → compatible embarqué.
- Prédiction de significations → plus efficace que la prédiction de tokens.
- Copie des entités (noms, montants, dates) → évite hallucination.
- Vérifications par règles → contrôle déterministe.
- Non-commercial (CC BY-NC 4.0) → à respecter.
- Taille 1,93 Go → trop gros pour le P4 (32 Mo PSRAM). Mais l'architecture est réutilisable.

## 2. Pantagruel (PantagrueLLM)

- Encodeur français text+speech, JEPA / data2vec 2.0.
- Disponible sur HuggingFace (PantagrueLLM/text-base-wiki, speech-large-14K).
- Apprend des représentations contextualisées, pas de génération.
- Utile comme teacher pour la distillation.

## 3. T-JEPA (self-supervised-text-jepa)

- JEPA pour le texte : prédit des concepts abstraits dans l'espace latent.
- Encodeur Transformer (DistilBERT) masqué + encodeur cible EMA.
- Opère entièrement dans l'espace d'embedding, sans décodage génératif.
- Momentum encoders (teacher-student).

## 4. LLM-JEPA (arXiv 2509.14252)

- Ajoute une perte JEPA à un LLM (paires text/code comme deux vues).
- Améliore le raisonnement sans changer l'architecture générative.
- Applicable au fine-tuning et au pretraining.

## 5. Application à ORBE

### Architecture JEPA pour ORBE (inspirée de Pioupiou)
```
Entrée (texte ou observation)
        |
   Encodeur -> 384-dim (signification)
        |
   Routeur -> seuil de confiance -> spécialiste
        |
   Spécialistes : lettres, maths, code, logique, documents, sécurité
        |
   Vérifications (règles, pas de réseau)
        |
   Copie des entités (noms, montants, dates)
        |
   Sortie
```

### Avantages pour l'embarqué
- Pas de transformer → moins de calcul.
- Prédiction de significations → plus efficace que la prédiction de tokens.
- Copie des entités → évite hallucination.
- Vérifications par règles → contrôle déterministe.
- Encodeur compact (384-dim) → petite mémoire.

### Inconvénients
- Taille 1,93 Go (Pioupiou) → trop gros pour P4.
- Non-commercial (CC BY-NC 4.0).
- Pas de génération libre (choisit parmi ce qu'il connaît).
- Français et anglais uniquement.

### Plan pour ORBE
1. Utiliser Pantagruel comme teacher pour la distillation (représentations françaises).
2. Implémenter un encodeur JEPA compact (384-dim) en C pour le P4.
3. Router vers des spécialistes (lettres, maths, code, etc.).
4. Vérifications par règles (pas de réseau).
5. Copie des entités depuis la requête.
6. Entraîner sur un corpus français (TinyStories + CATIE + PIAF).

## Sources
- Pioupiou JEPA : https://github.com/ricuicui/pioupiou-jepa
- Pantagruel : https://huggingface.co/PantagrueLLM
- T-JEPA : https://github.com/Rajat25022005/self-supervised-text-jepa
- LLM-JEPA : https://arxiv.org/abs/2509.14252
- JEPA (LeCun) : https://www.turingpost.com/p/jepa