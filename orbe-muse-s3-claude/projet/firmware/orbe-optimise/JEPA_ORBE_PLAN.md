# Plan JEPA pour ORBE (francais)

Date : 17 decembre 2026
Synthese de la recherche (memellm, gat45/p4).

## 1. JEPA pour le francais — decouvertes

### Pioupiou JEPA 1.8 (ricuicui/pioupiou-jepa)
- Modele francais sans transformer, predit des significations (384-dim).
- Encodeur -> 384 nombres. Pas de vocabulaire -> typos et noms inconnus OK.
- Routeur -> seuil de confiance -> specialistes (lettres, maths, code, logique, documents, securite).
- Verifications par regles (pas de reseau) avant affichage.
- Noms, montants, dates copies de la requete, pas generes.
- Score : 64,7/100 sur son propre benchmark (1 700 questions, 17 tests).
- 57 fichiers GGUF v3, 1,93 Go. Engine Rust (MIT), poids CC BY-NC 4.0.
- Temps : 56 s pour 1 700 questions. Energie : 0,18 Wh. RAM pic : 2,5 Go.
- French et English uniquement.

### Pantagruel (PantagrueLLM)
- Encodeur francais text+speech, JEPA / data2vec 2.0.
- Disponible sur HuggingFace (text-base-wiki, speech-large-14K).
- Apprend des representations contextualisees, pas de generation.
- Utile comme teacher pour la distillation.

### T-JEPA (self-supervised-text-jepa)
- JEPA pour le texte : predit des concepts abstraits dans l'espace latent.
- Encodeur Transformer masque + encodeur cible EMA.
- Opere entierement dans l'espace d'embedding, sans decodage generatif.

### LLM-JEPA (arXiv 2509.14252)
- Ajoute une perte JEPA a un LLM (paires text/code comme deux vues).
- Ameliore le raisonnement sans changer l'architecture generative.

## 2. Architecture JEPA pour ORBE

```
Entree (texte ou observation)
        |
   Encodeur JEPA -> d-dim (signification)
        |
   Routeur -> seuil de confiance -> specialiste
        |
   Specialistes : lettres, maths, code, logique, documents, securite
        |
   Verifications (regles, pas de reseau)
        |
   Copie des entites (noms, montants, dates)
        |
   Sortie
```

## 3. Dimensionnement (a tester)

| Dimension latente | MAC/projection | Cout relatif |
|---:|---:|---:|
| 32 | 4 096 | 1x |
| 64 | 8 192 | 2x |
| 128 | 16 384 | 4x |
| 256 | 32 768 | 8x |
| 384 | 49 152 | 12x |

Projection dense 384x384 = 144x plus de MAC qu'une projection 32x32.
Tester les dimensions 32, 64, 128, 256, 384 avant de selectionner.

## 4. Fusion JEPA + SNN + MoE + PLE + Engram

Architecture proposee (ORBE Fusion) :

```
SNN sensoriel (perception, etat temporel)
        |
   Encodeur JEPA -> espace latent partage
        |
   Router MoE (conditionne par SNN)
        |
   +-- Expert langage (dialogue, francais)
   +-- Expert raisonnement (calcul, logique)
   +-- Expert perception (prediction, memoire)
   +-- Expert agent (outils, actions)
   +-- Expert commun (partage, patterns generaux)
        |
   JEPA / World model (prediction des etats futurs)
        |
   Tete de langage (generation locale)
        |
   Verificateur deterministe (regles)
        |
   Copie des entites + reponse
```

Objectif JEPA : lambda1 L_JEPA + lambda2 L_token + lambda3 L_intent
+ lambda4 L_distill + lambda5 L_balance

## 5. Plan experimental

Variantes a tester (ablation) :
- J00 : ORBE Verified seul (reference)
- J01 : Encodeur ANN + routeur
- J02 : JEPA + routeur
- J03 : JEPA + SNN
- J04 : JEPA + PLE
- J05 : JEPA + Engram
- J06 : JEPA + MoE
- J07 : JEPA + regles
- J08 : JEPA + generateur Verified
- J09 : Fusion complete

Metriques : precision intentions, extraction entites, raisonnement,
generation, RAM max, cycles/requete, energie/reponse (tasks/joule).

## 6. Red team

- J01 : Pioupiou complet ne tient pas sur le P4 (1,93 Go vs 32 Mo PSRAM).
- J02 : dimension 384 non justifiee (tester 32/64/128/256/384).
- J03 : licence Pioupiou non commerciale (CC BY-NC 4.0).
- J04 : entrainement Pioupiou non reproductible.
- J05 : JEPA ne garantit pas la generation (c'est un encodeur).
- J06 : risque d'effondrement latent (variance, rang effectif).
- J07 : risque de mauvais routage (expert sature).
- J08 : gains energetiques P4 non mesures.
- J09 : SNN toujours a valider.
- J10 : distillation potentiellement insuffisante.
- J11 : comparaison JEPA/LLM non generalisable.
- J12 : T-JEPA et LLM-JEPA a verifier en detail.

## 7. Implementation

1. Entrainer un encodeur JEPA compact (dim 32/64/128/256/384) sur French text.
2. Utiliser Pantagruel comme teacher (representations francaises).
3. Comparer les dimensions latentes.
4. Ajouter le routeur MoE (conditionne par SNN).
5. Ajouter les specialistes (langage, maths, code, logique, documents, securite).
6. Ajouter les verifications par regles.
7. Ajouter la copie des entites.
8. Integrer avec ORBE Verified (generateur).
9. Mesurer la precision et l'energie.

## 8. Sources

- Pioupiou JEPA : https://github.com/ricuicui/pioupiou-jepa
- Pantagruel : https://huggingface.co/PantagrueLLM
- T-JEPA : https://github.com/Rajat25022005/self-supervised-text-jepa
- LLM-JEPA : https://arxiv.org/abs/2509.14252
- JEPA (LeCun) : https://www.turingpost.com/p/jepa
- data2vec 2.0 : https://arxiv.org/abs/2212.07525