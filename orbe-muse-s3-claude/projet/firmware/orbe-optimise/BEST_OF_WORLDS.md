# Intégration du meilleur des mondes

Objectif : combiner les briques disponibles (SNN, world model, Transformer
propre, TinyTalk 2, JEPA) en un assistant embarqué qui choisit le bon modèle
selon le contexte et les ressources, avec speculative decoding.

## 1. Composants et leurs forces

| Brique | Force | Faiblesse | Rôle |
|---|---|---|---|
| **SNN (200 cellules)** | Anticipation, 11 taux, 7,3 Ko, en ligne | Pas de texte, pas de causalité démontrée | Contexte / anticipation |
| **World model** | Phase + demande 5 ressources, planification | Mémoire non prouvée | Planificateur de ressources |
| **Transformer propre** (328 k, 1,74 b/o) | Tiny, export C OK, 340 Ko Q8 | Texte incohérent au-delà de quelques mots | Brouillon rapide / fallback |
| **TinyTalk 2** (8 M Q4) | 5 t/s sur S3, chat EN simple | 4–4,5 Mo flash, anglais, pas de mémoire | Modèle principal (si ressources) |
| **PFor-180M** (MoE+PLE, W1.58A8) | 9 tok/s sur P4, agent + chat, 181 M params, ctx 1024 | 44 Mo (SD card), instable, entraînement limité | Meilleur LLM embarqué (P4, 32 Mo PSRAM) |
| **RWKV** (RNN, O(1) mémoire) | Pas de KV-cache, matvec uniquement, rapide CPU | Entraînement from scratch, qualité à valider | Alternative au Transformer (économie RAM majeure) |
| **GRU** (42 k, 2,29 b/o) | Très compact, 42 Ko | Qualité inférieure | Mode ultra-bas (repos profond) |
| **JEPA** (critique) | Score de cohérence latent | Expérimental sur texte | Critique / regret |

## 2. Architecture hybride (speculative decoding)

```
Observation Muse (10 Hz)
        |
   SNN -> 11 taux + anticipation
        |
   World model -> phase + demande 5 ressources (horizon 1s)
        |
   Garde deterministe (heap, DMA, PSRAM, files audio, deadlines)
        |
   +-- si repos profond + blocs faibles -> GRU (42 Ko, 2.29 b/o)
   +-- si repos + blocs moyens -> Transformer propre (340 Ko, 1.74 b/o)  [draft]
   +-- si repos + blocs suffisants -> TinyTalk 2 (4.5 Mo, chat)        [verify]
        |
   Speculative decoding : draft (Transformer) genere K tokens,
   verify (TinyTalk) accepte/rejette en batch -> gain vitesse
        |
   JEPA critique -> score de coherence -> journal (regret)
        |
   Sortie courte + mise a jour world model
```

## 2b. Accélération XespV (ESP32-P4)

Le P4 possède des instructions SIMD custom (xesppie/PIE) qui accélèrent
les multiplications matricielles jusqu'à 30x. Les noyaux Xtensa (ESP32-S3)
ne sont pas réutilisables, mais Espressif fournit `esp-dl` et `esp-dsp`
qui abstraient ces instructions pour le P4. Utiliser ces bibliothèques
plutôt que du code PIE spécifique.

## 3. Speculative decoding (draft + verify)

- **Draft** : Transformer propre (328 k, rapide, ~ms/token) propose 4–8 tokens.
- **Verify** : TinyTalk (8 M, plus lent) évalue les K tokens en un seul forward.
- **Acceptation** : tokens acceptés tant que la distribution du verify matche le draft ; le premier rejet tronque.
- **Gain** : vitesse ~2–3× si le draft est bon ; qualité = celle du verify.
- **Condition** : le draft doit être "assez bon" (top-1 > 20 %) ; sinon, désactiver le speculative decoding et utiliser le verify seul.

## 4. Gestion mémoire (reutilisation predictive)

- **Un seul modèle actif à la fois** (lazy loading) : GRU (42 Ko) / Transformer (340 Ko) / TinyTalk (4,5 Mo) swappés selon la phase.
- **Buffer unique** de 4,5 Mo (taille max) réutilisé pour tous (pas d'allocation par modèle).
- **Prefetch predictif** : le world model prédit la phase suivante → charger les poids du modèle correspondant depuis la flash (mmap) avant la demande.
- **Cache de poids** : embedding + première couche en PSRAM (LRU 64 Ko) ; le reste en flash.
- **Quantification** : INT4 bloc pour les poids denses, INT8 pour biais/normes, cache KV INT8.

## 5. Conditionnement SNN -> LLM

- Injecter les 11 taux SNN + phase world model comme **prefix numérique** au prompt :
  `"[ctx: phase=IDLE, rates=0.12,0.08,..., load=low] " + user_prompt`.
- Le LLM génère une réponse courte conditionnée par cet état.
- Le SNN ne rédige jamais ; il contextualise.

## 6. JEPA comme critique

- Encodeur EMA sur la réponse générée + observation (11 taux + phase).
- Score de cohérence = erreur de prédiction dans l'espace latent.
- Journaliser : observation -> prédiction -> recommandation -> action -> résultat -> regret.
- Si le score est bas : rejeter la réponse, utiliser une réponse pré-enregistrée.

## 7. Plan d'exécution

1. **PC** : distillation TinyTalk-style (pas disponible) → utiliser notre Transformer comme draft ; QAT INT4 sur le Transformer ; export C.
2. **PC** : implémenter speculative decoding (draft+verify) en NumPy ; mesurer gain vitesse/qualité.
3. **PC** : JEPA critique (encodeur EMA) sur le Transformer ; score de cohérence.
4. **Firmware** : composant `lang_model` avec lazy loading + prefetch ; intégration world model.
5. **Firmware** : flash des poids (Transformer 340 Ko + TinyTalk 4,5 Mo) ; mesure latence.

## 8. Métriques de succès

- Latence decode < 200 ms/token (speculative decoding).
- b/o <= 1.5 (actuel 1,74).
- Top-1 >= 35 %.
- Taille totale < 5 Mo (Transformer 0,34 + TinyTalk 4,5).
- Gain cognitif prouvé sur 3 sessions réservées (sinon garder référence).

## 9. Ce qui reste conditionnel

- TinyTalk est anglais ; le français nécessite un entraînement dédié (notre Transformer sur CATIE est un début).
- Pas de build ESP-IDF ni flash ici ; P3 conditionné au SDK Muse épinglé.
- JEPA sur texte reste expérimental (LLM-JEPA 2025).