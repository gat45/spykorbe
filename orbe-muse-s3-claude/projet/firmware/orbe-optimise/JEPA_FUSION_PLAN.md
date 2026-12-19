# Fusion LLM / SNN / ANN / langage / world model / JEPA

Objectif : optimiser le modele de langage d'Orbe en combinant les briques
disponibles (SNN sensoriel, ANN Transformer, world model de ressources,
JEPA pour la prediction dans l'espace latent) sans pretendre a un LLM
generatif sur MCU.

## 1. Ce que la recherche dit (2025-2026)

### SNN pour le langage (nouveau)
- **SpikeGPT** (46M/216M) : plus grand SNN generatif entraine par backprop, performance comparable aux ANN. Utilise des surrogate gradients.
- **NeuronSpark** (0.9B) : SNN language model avec gradients surrogates, sans distillation Transformer.
- **SymbolicLight** : SNN pur remplacant l'attention dense, sparsite d'activation 85%.
- **BiSpikCLM** : distillation ANN->SNN (SpAD framework), performance comparable aux ANN counterparts.
- **LSNN** : neurones adaptatifs recurrents, memoire temporelle.
- **Conclusion** : les SNN peuvent faire du langage. La distillation (BiSpikCLM) et les gradients surrogates (SpikeGPT) sont les techniques cles.

### MoE et optimisation
- **HobbyLM** : petit MoE entraine from scratch avec quelques centaines de dollars de GPU.
- **DeaMoE** : experts groupes en departements, -50.9% de poids charges.
- **FORGE** : generation procedurale de poids, O(log^2 d) params par couche.
- **BitNet 1.58-bit** : poids ternaires, 8x compression.
- **ButterflyMoE** : base ternaire partagee + matrices Butterfly.

- **JEPA (LeCun)** : prediction dans l'espace latent (pas de reconstruction
  pixel/token). Energie = erreur de prediction de representation. Abandon des
  methodes contrastives au profit de methodes regularisees (VICReg/SIGReg).
  Source : College de France 2024, arXiv 2509.14252 (LLM-JEPA), 2512.10942
  (VL-JEPA), 2610.06805 (H-JEPA).
- **LLM-JEPA** : ajoute une perte JEPA a un LLM (paires text/code comme deux
  vues) ; ameliore le raisonnement sans changer l'architecture generative.
- **T-JEPA / self-supervised text JEPA** : encodeur Transformer (DistilBERT)
  avec encodeur cible EMA ; prediction de concepts abstraits, pas de tokens.
- **SNN-ANN hybride** : conversion ANN->SNN (FAS), spiking transformers
  (NeurTransformer, TTFS), fusion multi-modale ; SNN pour l'efficience
  energetique, ANN pour la precision.
- **World model + JEPA** : planification par imagination (rollout d'actions
  candidates dans l'espace latent), H-JEPA hierarchique (token -> semantique).
- **Conclusion pour Orbe** : le SNN reste le **capteur/anticipateur**, le
  Transformer reste le **generateur**, le world model reste le **planificateur
  de ressources**, et JEPA sert de **critique/representation** (pas de
  generation).

## 2. Architecture cible (fusion)

```
Observation Muse (etat, audio, IMU, batterie)  [10 Hz]
        |
   SNN (200 cellules)  -> 11 taux + anticipation (contexte)
        |
   World model (phase, demande 5 ressources, horizon 1s) -> planification
        |
   Garde deterministe (heap, DMA, PSRAM, files audio, deadlines)
        |
   [si repos + blocs OK]
        |
   Transformer (prefill+decode, INT4 bloc + QAT) -> reponse courte
        |
   JEPA critique (espace latent) -> score de coherence / regret
        |
   Journal : observation -> prediction -> recommandation -> action -> resultat
```

Roles stricts :
- SNN = contexte/anticipation, jamais redaction.
- Transformer = generation courte, jamais controle audio/appels.
- World model = planificateur de ressources, jamais predicteur de texte.
- JEPA = critique de coherence (score), jamais generateur.

## 3. Optimisations concretes (a faire)

### A. Cote modele de langage (PC, lang-fr)
1. **Distillation** : distiller le Transformer (327 k p) vers un modele plus
   petit (ex. GRU 40 k p) avec soft targets + temperature. Gain attendu :
   -20 a -40 % de b/o avec 8x moins de parametres.
2. **Quantization-aware training (QAT)** : deja applique MLP (2.6489 -> 2.5861) ;
   etendre au Transformer (INT4 bloc) + export C.
3. **Pruning structurel** : supprimer 30-50 % des tetes/FFN avec masque,
   fine-tune. Gain memoire/vitesse.
4. **Knowledge distillation + JEPA** : ajouter une perte JEPA (prediction de
   representation cible EMA) au Transformer pour ameliorer la coherence
   semantique sans augmenter la taille.
5. **Tokenizer binaire compact** : BPE1 (deja implemente) ; reduire JSON.
6. **Corpus de dialogues** : deja 2 260 CATIE ; ajouter Claire (auth) et
   evaluer sur phrases libres (P1).

### B. Cote fusion SNN/ANN (langage)
7. **Conditionnement** : injecter les 11 taux SNN + phase world model comme
   prefix de prompt au Transformer (contexte numerique).
8. **Gating** : le world model decide quand lancer le prefill (repos + blocs
   suffisants) ; sinon reponse pre-enregistree.
9. **JEPA critique** : encodeur EMA sur la reponse generee + observation ;
   score de coherence ; journaliser le regret.

### C. Cote embarque (firmware)
10. **INT4 bloc** pour les poids denses (flash mmap) ; INT8 pour biais/normes.
11. **Cache KV quantifie** (INT8) pour le decode.
12. **Planification par imagination** : le world model roule des sequences
    d'actions (suspendre challenger, cadence rendu) et choisit la meilleure
    selon le score JEPA.

## 4. Ordre d'execution

1. Distillation Transformer -> GRU (PC, 1 jour).
2. QAT Transformer INT4 bloc + export C (PC, 1 jour).
3. JEPA critique (encodeur EMA) sur le Transformer (PC, 2 jours).
4. Conditionnement SNN/world model (PC, 1 jour).
5. Pruning structurel (PC, 1 jour).
6. Integration firmware (P3, 3 semaines, necessite SDK Muse epingle).

## 5. Metriques de succes

- b/o sur test < 1.5 (actuel 1.74) apres distillation+QAT.
- Top-1 > 35 % (actuel 27.7 %).
- Taille totale < 200 Ko (actuel 340 Ko).
- Latence decode < 200 ms/token sur S3 (a mesurer).
- Gain cognitif prouve sur 3 sessions reservees (sinon garder reference).

## 6. Risques

- Distillation peut degrader si le teacher est trop faible (327 k p).
- JEPA sur texte reste experimental (LLM-JEPA 2025, T-JEPA).
- Pas de build ESP-IDF ici : P3 conditionne a un environnement avec SDK.

## Sources
- arXiv 2509.14252 (LLM-JEPA), 2512.10942 (VL-JEPA), 2610.06805 (H-JEPA),
  2606.00091 (JEPA masked diffusion), 2504.10512 (JEPA4Rec).
- arXiv 2502.04405 (FAS ANN->SNN), 2510.00133 (NeurTransformer), 2609.05151
  (TTFS LLM).
- College de France 2024 (LeCun JEPA), GitHub Griffith-7/H-JEPA-LM,
  Rajat25022005/self-supervised-text-jepa.