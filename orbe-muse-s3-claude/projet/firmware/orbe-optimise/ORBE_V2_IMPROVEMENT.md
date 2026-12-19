# Amelioration ORBE V2

Date : 17 decembre 2026

## 1. Constat actuel

| Config | Epoques | b/t | top-1 | Verdict |
|---|---:|---:|---:|---|
| V1 (24 576 p) | 1 | 3,6620 | 28,36 % | Reference |
| V2 (33 152 p) | 1 | 3,6099 | 30,50 % | +0,052 b/t |
| V2 (33 152 p) | 4 | 3,0711 | 37,85 % | Meilleur resultat |
| V2 (33 152 p) | 10 | 3,7483 | 30,88 % | Surapprentissage |

Le modele surapprend apres 4 epoques. Le corpus (100 histoires TinyStories) est trop petit.

## 2. Causes du surapprentissage

1. **Corpus trop petit** : 100 histoires, 83 104 tokens. Le modele memorise.
2. **Pas de regularisation** : pas de dropout, pas de weight decay.
3. **Pas de validation independante** : le test set est reutilise pour la selection.
4. **Modele trop grand pour le corpus** : 33 152 params pour 83 104 tokens = 0,4 token/param.

## 3. Ameliorations prioritaires

### P0 — Regularisation (impact immediat)
- **Dropout** : 0,1 sur les activations (attention + FFN). Simple a implementer.
- **Weight decay** : 0,01 sur les poids (decoupled, AdamW).
- **Early stopping** : arreter si le val b/t ne s'ameliore pas pendant 2 epoques.
- **Label smoothing** : 0,1 sur les targets (reduit la confiance excessive).

### P1 — Donnees (impact majeur)
- **Corpus plus riche** : French Instruct (275 600 conversations), SmolLM3 French (48 663), PIAF (questions/reponses).
- **Split par histoires** : train 80 %, val 10 %, test 10 % (jamais vu pendant la selection).
- **Augmentation** : paraphrase, back-translation, masquage aleatoire.
- **Deduplication** : supprimer les doublons (TinyStories a des repetitions).

### P2 — Architecture (impact moyen)
- **Engram dans les couches** : memoire conditionnelle (DeepSeek), pas seulement en sortie.
- **Recurrence gated** (RWKV-style) : etendre le contexte sans augmenter la memoire.
- **GQA** : reduire le cache KV (4 tetes Q, 2 KV).
- **MoE avec poids partages** (DeaMoE) : 50 % de parametres en moins.
- **PLE par couche** : deja implemente, mais a entraîner conjointement.

### P3 — Entrainement (impact moyen)
- **Distillation** depuis un modele francais plus puissant (CamemBERT, FlauBERT).
- **QAT** : deja fait pour MLP, a faire pour le Transformer.
- **Curriculum learning** : commencer par les histoires courtes, puis longues.
- **Mixed precision** : FP16 pour les activations, INT4 pour les poids.

### P4 — Evaluation (impact moyen)
- **Test set independant** : jamais vu pendant la selection.
- **Generation libre** : 100 phrases non vues, evaluation humaine.
- **Metriques** : chrF, BLEU, perplexite, taux de refus correct.
- **Ablations** : SNN on/off, MoE on/off, Engram on/off, PLE on/off.

## 4. Plan d'execution

1. Implementer dropout + weight decay + early stopping dans orbe_v2_train.py.
2. Fetcher French Instruct (sous-ensemble 5 000) et SmolLM3 French (sous-ensemble 2 000).
3. Re-entrainer avec le nouveau corpus (4 epoques, dropout 0,1, weight decay 0,01).
4. Evaluer sur un test set independant.
5. Implementer l'Engram dans les couches internes.
6. Implementer la recurrence gated.
7. Implementer GQA + cache KV FP16.
8. Implementer le MoE partage (DeaMoE).
9. Distillation depuis CamemBERT.
10. QAT sur le Transformer INT4.
11. Export C + validation.

## 5. Metriques de succes

- b/o < 2,5 sur test independant.
- top-1 > 40 %.
- Pas de surapprentissage (val b/o stable pendant 3 epoques).
- Latence < 200 ms/token sur P4.
- Taille < 100 Ko (INT4).

## 6. Ordre d'execution recommande

1. Regularisation (dropout + weight decay) — 1 jour.
2. Corpus plus riche — 1 jour (fetch + format).
3. Entrainement avec nouveau corpus — 1 jour.
4. Engram dans les couches — 2 jours.
5. Recurrence gated — 2 jours.
6. GQA + cache KV FP16 — 1 jour.
7. MoE partage — 2 jours.
8. Distillation — 2 jours.
9. QAT — 1 jour.
10. Export C + validation — 1 jour.

Total : ~13 jours de travail PC.