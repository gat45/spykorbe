# ORBE V2 — correction, entraînement, mesures et choix P4

17 décembre 2026. Cible: LilyGO T-Display ESP32-P4, 32 Mio PSRAM,
16 Mio flash, C6 stock. Aucune carte physique disponible. Ne pas confondre
Mini V1 (24 576 p), Cortex Fusion V1 (327 064 p), Transformer dense
(327 840 p). Ce rapport compare Mini V1 à V2.

## Protocole reproductible
Corpus TinyStories-French snapshot SHA256
743722d08f1ccad03282cb9b0f9fef3809437a4b45b19bff18ad8b9d86fc2a71.
100 récits apprentissage, 20 récits du split held-out (900/100), tokenizer
BPE260 appris uniquement sur les 100 récits; 83 088 tokens apprentissage
par époque, 34 000 tokens / 36 030 octets test T16.
Même architecture dimensionnelle d32 H2 L2 F16 rank4 E4; variantes
Mini-V1 (bases indépendantes, FFN linéaire historique, pas PLE) et V2
(base unique par couche, deltas experts low-rank, ReLU et PLE gaté par couche
p8). V1 comparatif réentraîné avec gradients corrigés; ce n'est pas le
checkpoint historique. Même optimiseur Adam corrigé, clipping, 1300 pas,
3 époques FP32 (soft warmup, puis hard Top-1 STE) + 1 époque QAT Q4
en straight-through. Graines 0/1/2. Test déjà consulté, pas indépendant
pour sélection finale. Pas de corpus conversationnel ni vraie supervision SNN.

## Corrections
Flat schema 2: clés toutes couches/experts, shapes/dtypes/finitude vérifiées,
roundtrip exact. V2 26 240 paramètres réellement comptés (ancien 33 152
incluait PLE double compté et architecture différente); PLE réellement
par couche, gather par token et porte sigmoid. Shared base unique dans
chaque couche, delta d×r puis r×F par expert. Top-1 réellement sparse
en inférence; entraînement soft ou STE hard avec calcul temporaire de tous
les experts pour gradient routeur; loss auxiliaire de balance. SNN fixe
8 LIF -> 4 taux, pas de gradient dans les LIF. Entrées nulles pour langage,
donc les poids SNN ne sont pas entraînés pour des tâches capteurs.
LayerNorm gradient utilise la vraie activation normalisée; gradient routeur
corrigé; Adam bias correction. PLE et experts sauvegardés intégralement.

## Résultats, moyenne ± écart-type de 3 graines
| Modèle | Params | FP32 b/t | FP32 top1 | Q4 b/t | Q4 b/o | Q4 top1 | Poids packés |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mini V1 réentraîné | 24576 | 3.20581 ± .02180 | 35.52 ± .62% | 3.16517 ± .01372 | 2.98684 ± .01295 | 36.62 ± .26% | 17088 o |
| V2 corrigé | 26240 | 3.08265 ± .00677 | 37.55 ± .39% | 3.05074 ± .00264 | 2.87885 ± .00249 | 38.24 ± .29% | 18128 o |

Q4 V2: -3.62% b/t, +1.62 points top1, +6.09% stockage, +6.77% paramètres.
3/3 graines améliorées. Pas une preuve de qualité conversationnelle.
Le V1 historique b/t 3.6620, top1 28.36%, n'est pas directement comparable:
plus court entraînement et optimiseur différent. Le V2 init historique
8.1954 b/t et .36% top1 était aléatoire. Le nouveau V2 seed0 init 8.20657,
Q4 final 3.05366 et 38.132%. QAT simule un vrai Q4 group32 (échelles
FP32, vecteurs LN/biais FP32). Aucun gain causal du SNN démontré.

## Runtime C portable: poids const, KV-cache, pas de malloc interne
C99, -O3, FP32 KV, calcul d'une position par appel, Q4 packed + échelles
FP32, nibble pair, attention normalisée une fois, un seul expert sélectionné.
T16: contexte 9060 o, sorties 1040 o + routes 8 o; poids 18128 o (V2,
hors alignements, descripteurs, code); total brut si tout est en RAM
28236 o, hors pile, tokenizer, IDF, LVGL/audio/réseau. V1 27196 o.
Cœur P4 et C6 non modifiés. Les poids sont const et pourraient être mappés
en flash, sinon PSRAM, mémoire runtime interne si disponible.
W4A8 optionnelle: tête seulement, vecteur int8 de d=32 octets en pile
et scalaires, accumulation int32 par bloc et échelle séparée.

| Variante seed0 | C b/t | C top1 | médiane us PC | contexte | argmax C / Python |
|---|---:|---:|---:|---:|---:|
| V1 Q4 | 3.176330 | 36.826% | 24.0365 | 9060 | 1056/1056 |
| V2 Q4 | 3.053659 | 38.132% | 24.3250 | 9060 | 1056/1056 |
| V2 W4A8 tête | 3.053663 | 38.218% | 19.5590 | 9060 | 1050/1056 |
| V2 T64 Q4 | 3.361540 | 31.709% | 27.1690 | 33828 | 4224/4224 |

C Q4: parité routes 100%, max logits 5.96e-6 V2; C W4A8 écart max .04631.
Évaluation C texte intégrale (34k tokens T16, 33984 T64).
Mesures médianes PC via ctypes, 1024 tokens mesurés (T16) après 2
séquences d'échauffement, T64 4096 tokens. p95 variable, pas extrapolable au P4.
Le W4A8 est environ 1.24x plus rapide en médiane ici, non bitwise; mesure
device requise. T64 (batch4 même nombre de tokens par update) ne bat pas T16
au même budget, donc conserver T16 pour référence et entraîner T64 plus.
Les décodages s'arrêtent à T; aucune politique glissante automatique.
Test C avec données capteurs synthétiques et limites; 7 tests Python
(dérivées directionnelles soft toutes familles de paramètres, sauvegarde,
causalité, PLE/SNN influence fonctionnelle, quantification, validation NaN,
partage), sanitizer C ASAN/UBSAN (detect_leaks=0) PASS. STE hard n'est
pas gradient exact de l'argmax; non-régression empirique seulement.

## MTP vs DFlash (expérience séparée)
Tête MTP-lite gelée sur V2 Q4, rank8, 512 p, 320 o Q4, tête de vocab liée.
Entraînement supervisé t+2, 5 époques SGD, 31 875 cibles test.
Top1 t+2 21.782%, b/t 4.30736. Vérification greedy par target sur 1024
préfixes held-out: 375 acceptés (36.621%). Le draft coûte 8832 MAC dont
8320 pour la tête liée. Aucune implémentation de vérification parallèle;
aucun speedup revendiqué. Exemple d'un draft sans modification des poids
du target, pas entraînement conjoint MTP original.
DFlash = draft diffusion de bloc conditionné par features cible; demande
draft dédié, kernel batch verification et rollback KV/SNN. Gains GPU
publiés non extrapolables au P4. Pour ce petit modèle, coût du head de
vocab et vérification risquent d'annuler le bénéfice. Garder MTP
désactivé; prochain test: candidate shortlist, entraînement MTP conjoint
et vérification batch, mesurer cycles/tok et acceptation réelle.
Condition de rentabilité d'un bloc de deux tokens (approx greedy sans bonus):
C_draft + C_verify2 < (1 + acceptance) C_target1; à mesurer sur P4.

## Plan hardware
1. Préflight modèle/checkpoint schema 2, conserver firmware Recovery et C6
   stock; partition modèles sur SD, chargement/CRC validés; aucun flash ici.
2. Avec IDF, mesurer taille binaire, heap caps avant/après, largest block,
   pile, cycles/token, utilisation des cores, audio/LVGL/Wi-Fi/BLE.
3. Évaluer W4A8 head SIMD/PIE (esp-dsp) séparément, test de préemption.
4. Contextes 64/128/256 entraînés et test longs; KV FP16 à profiler,
   rappel inter-session avec mémoire déterministe. Remplacer corpus de
   narration par jeu français dialogue/tool-call indépendant.
5. Pour ORBE-M, augmenter d et PLE en faisant varier un seul facteur,
   benchmark commun, QAT et distillation avec vrais labels état/SNN.

## Reproduction
Depuis projects/orbe/lang-fr:
```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python test_orbe_v2.py
mkdir -p results
for seed in 0 1 2; do
  for v in v1 v2; do
    python orbe_v2_verified.py --variant "$v" --seed "$seed" --epochs 3 --qat 1 --out "results/${v}_${seed}.npz"
  done
done
python orbe_v2_verified.py --T 64 --batch 4 --out results/v2_ctx64.npz
python bench_orbe_v2.py results/v1_0.npz results/bench_v1
python bench_orbe_v2.py results/v2_0.npz results/bench_v2
python bench_orbe_v2.py results/v2_0.npz results/bench_w4a8 --w4a8
python bench_orbe_v2.py results/v2_ctx64.npz results/bench_ctx64
python bench_orbe_mtp.py results/v2_0.npz
cc -std=c99 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -I results/bench_v2 results/bench_v2/orbe_v2_runtime.c test_orbe_v2_runtime.c -lm -o /tmp/orbe_v2_san
ASAN_OPTIONS=detect_leaks=0 /tmp/orbe_v2_san
```
Le script produit les checkpoints entraînés schema 2 et tokenizer.
Le checkpoint artifacts/orbe_v2.npz de la branche parallèle (schema distinct)
n'est pas utilisable par le nouveau loader. Les checkpoints entraînés
locaux n'ont pas été versés: contrôle egress a bloqué l'upload binaire.
Les scripts, métriques JSON et tests sont indépendants des binaires.
SHA256 local V2 seed0:
210af4f40bc667754eb507508f7bf3fae8890a897a4623051d168d6d253b7e9a
(le hash de NPZ peut varier selon plateforme; comparer tenseurs/metrics).

Sources:
- https://arxiv.org/abs/2404.19737 MTP
- https://arxiv.org/abs/2412.19437 DeepSeek V3
- https://arxiv.org/abs/2602.06036 DFlash
- https://components.espressif.com/components/espressif/esp-dsp ESP-DSP

## Intégration concurrente
Pendant ces benchmarks, main a évolué vers af15f07 (autre implémentation,
orbe_v2.py/orbe_v2_train.py, annoncée à 3.0711 b/t et 37.85% top1).
Pour éviter de perdre ce travail, le présent V2 validé est commité sous
orbe_v2_verified.py, avec son propre schema. Les chiffres ci-dessus ne
sont pas ceux du commit parallèle; aucune fusion silencieuse.
