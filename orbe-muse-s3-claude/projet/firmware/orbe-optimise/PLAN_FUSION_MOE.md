# Plan de fusion ORBE MoE — 2026-12-18
Archive privée, ASSISTANT_SUMMARY / HYPOTHESIS. Base : 8f8dd3f9ba031a9270c8d46831a8b4988ae7f370 (dernier commit vérifié précédent). Sources : [réconciliation](README.md), [concept](CONCEPT-FUSION-VOCALE.md), [convergence](RAPPORT-CONVERGENCE-ORBE.md). 2771 occurrences inventoriées historiquement, non relues exhaustivement. Aucun entraînement ou flash nouveau.

## Inventaire des 39 briques
| Brique | État / travail |
|---|---|
| minGRU | 331200 paramètres, INT3 hôte; exporter C |
| Transformer GPT | 327840 diagnostic; référence et attention locale |
| ANN | encodeurs/projections |
| RNN/GRU | état partagé |
| SSM | comparer minGRU |
| LIF | événements |
| ALIF | adaptation |
| Mihalas–Niebur | dynamique |
| Résonateur | temporalité |
| LSNN | mémoire SNN, piste |
| Cortex Fusion V1 | importer interfaces, causalité non démontrée |
| World Model | prédiction action-conditionnée |
| JEPA | auxiliaire latent |
| Engram | rappel appris |
| N-gram | lookup C historique |
| PLE | embeddings par couche, piste |
| MoE | routage et chargement |
| Deltas bas rang | experts compacts |
| MTP | gain non prouvé |
| ALGO | validation indépendante |
| Maths/FID | outils/méthodes |
| Personnalité | conditionnement |
| Mémoire temporelle | continuité |
| Tool calling parallèle | 9 tests hôte, non intégré |
| E-prop | adaptation locale |
| STDP | apprentissage |
| SOUP | données |
| Model Soups | poids |
| QAT | quantification |
| D2 | facultatif, contre-tests |
| SOSC | facultatif |
| ASR/STT | chaîne audio |
| TTS | sortie |
| Codec neuronal | voix directe, concept |
| Orbe 11 faces | visualisation causale |
| Hexora | cache/préchargement, transfert non prouvé |
| C6 | radio stock |
| LP | veille |
| Recovery | préserver |

## Architecture
```mermaid
flowchart TD
 I[Capteurs audio texte] --> S[SNN / ANN / RNN]
 S --> C[Cortex latent]
 C --> W[World Model JEPA]
 M[Engram et mémoire] <--> W
 W --> B[Socle minGRU + attention locale]
 B --> R[Routeur par segment]
 R --> A[Expert actif RAM]
 R --> P[Expert anticipé RAM]
 D[Flash / SD experts] --> A
 D --> P
 A --> H[Tête vocabulaire partagée]
 B --> H
 H --> V[ALGO / garde]
 V --> O[Voix Orbe outils]
 O --> M
```
16 experts candidats : dialogue FR, compréhension, personnalité, résumé, maths, logique, code, planification, mémoire, prédiction, perception, temporalité, outils, audio, contexte matériel, adaptation utilisateur. Ne pas forcer une fonction déterministe à devenir un réseau. ARN reste non résolu.

## Mémoire et runtime
SRAM interne : DMA, audio, piles, SNN critique, kernels. PSRAM : socle, état, slots experts A/B, scratch. Flash/SD : poids immuables, manifestes, checkpoints. C6 stock radio; LP veille. Préserver Recovery.
Format expert : version, dimensions, tokenizer, ID socle, quantification, alignement, longueur, hash, compatibilité. Préallouer slots, lire en blocs, vérifier intégrité, publier atomiquement, pin pendant inférence, LRU et hystérésis, repli socle. Aucun changement de poids récurrents en cours de segment sans test de continuité. Préférer deltas FFN sans état. Préchargement asynchrone sous budget audio.
Poids théoriques : p=b/8+2/32 octets/paramètre (G32 échelle FP16). Total=(B+N*E)*p; résident=(B+A*E)*p. MiB=octets/1048576. A=2, INT3 :
| Total M | B M | N x E M | résident Mio |
|---:|---:|---:|---:|
|5|1|8 x .5|.8345|
|19|3|16 x 1|2.0862|
|69|5|32 x 2|3.7551|
|330|10|64 x 5|8.3447|
|1010|10|100 x 10|12.517|
Ne comprend pas buffers, padding, états, tokenizer, audio, OS. Résident != actif calculé. Lecture expert 1M INT3 = .4172 Mio, 41.7 ms à 10 Mio/s hypothétiques. À 5 tok/s, 32 tokens/segment, amortissement ~1.3 ms/token; changement chaque token ~41.7 ms/token. Pas mesure P4.
Comparer dense, MoE top1 par token, expert par segment, adaptateurs FFN; cache oracle/LRU/prédit. MultiStrada : inspiration demandée, code et protocole exact non vérifiés ici.

## Entraînement
0 figer checkpoints historiques, tokenizer et corpus séparés train/validation/test par source et famille de tâches.
1 socle FR 1/3/5M, CE next-token, distillation logits enseignant si disponibles, mesurer PPL, rappel, qualité humaine, débit et mémoire. Comparer minGRU/Transformer/attention locale. Pas de JEPA/D2/SOSC imposés.
2 experts : geler socle, entraîner deltas FFN ou modules résiduels avec données spécialisées et exemples généraux, router supervisé par domaine puis par gain réel; expert neutre et rejet. Éviter experts récurrents incompatibles. Tester oracle avant routeur appris.
3 entraînement conjoint : CE + KD + routage + équilibre de charge + pénalité changement/coût mesuré. Comparer à dense de même calcul actif et même stockage. Distillation par expert; replay général; contrôler collapse et oubli.
4 ajouter SNN/ANN/JEPA par interfaces horodatées; pertes prédiction latente et action, ablations SNN réel, nul, bruit, oracle; éviter fuite du futur. Entraîner sur trajectoires capteurs/actions/effets réelles et synthétiques séparées.
5 QAT INT4/INT3/ternaire, calibrage, export C, parité logits/tokens, bench P4. Tester poids liés et PLE séparément. Model Soups seulement checkpoints compatibles, rollback.
6 voix modulaire ASR/TTS, ensuite codec neuronal si budget. Adaptation locale mémoire et routeur d'abord, e-prop borné, pas réentraînement complet sur MCU sans preuve.
7 déploiement slots atomiques, watchdog, panne SD, alimentation coupée, corruption, contention audio/radio/écran. Aucun flash ici.

## Angles morts et critères proposés
- Qualité : PPL synthétique ne garantit pas conversation; corpus FR externe, test aveugle, comparaison enseignant et dense.
- Routage : oracle upper bound, top1 accuracy, regret vs oracle, expert neutre, taux changement, collapse, déséquilibre.
- État : continuité minGRU, état par expert si nécessaire, reset/replay contrôlé, tokenizer unique.
- Mémoire : pic heap par région, fragmentation, double buffer, alignement, DMA, stack, marge réelle.
- Stockage : débit froid/chaud, p50/p95/p99, lectures aléatoires, contention, endurance et coupure.
- Calcul : MAC actifs, débit mémoire, déquantification, temps par token, énergie, température.
- Audio : underruns, latence premier audio, barge-in, bruit, coexistence radio.
- JEPA : collapse latent, fuite temporelle, prédiction action et incertitude calibrée.
- SNN : causalité vs oracle, spikes morts, criticité non imposée, 11 faces réelles.
- Apprentissage : oubli, données contaminées, dérive, version, rollback, séparation test.
- ALGO : faux acceptés historiques, validation indépendante, permissions outils.
- Matériel : variante PSRAM et débit SD exacts inconnus, C6 ne pas reflasher, Recovery intact.
- Comparaison : paramètres totaux != capacité active; pas de promesse tok/s.
Critères initiaux proposés : parité C/Python selon tolérance fixée avant test, aucun OOM/underrun dans scénario défini, p95 changement expert inférieur au budget mesuré, gain qualité sur test indépendant vs socle et dense à coût actif comparable, aucune régression critique. Seuils numériques à fixer après baseline.

## Ordre de livraison
P0 inventaire/checkpoints et baseline; P1 socle export C; P2 expert résiduel et 2 slots; P3 routage et stockage; P4 entraînement conjoint; P5 SNN/JEPA/mémoire; P6 audio/outils; P7 adaptation et quantification finale. Chaque étape : preuve, ablation, non-régression, rollback. Débuter 5M puis 19M, pas 330M avant preuve.
Limites : lecture ciblée de deux documents MemLLM; pas audit exhaustif code actuel, pas recherche externe nouvelle, pas mesure carte, pas validateur ALS exécuté. Verdict technique À RÉVISER.