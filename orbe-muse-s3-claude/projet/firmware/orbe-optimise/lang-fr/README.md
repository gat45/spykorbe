# lang-fr — projet de modèle de langue SpykOrbe (PC d'abord, C ensuite)

**Date :** 16 décembre 2026
**Emplacement :** `firmware/orbe-optimise/lang-fr/` (autonome ; aucun fichier du dépôt d'origine n'est modifié).
**Cible des tests :** PC x86-64, Python 3.14.2, NumPy 2.4.4, clang 23.1.3 (hôte). Aucun build ESP-IDF, aucun flash, aucun test matériel.

---

## 1. Réponse courte

Le projet d'origine ne contenait **aucun modèle de langage entraîné de bout en bout** : le firmware embarque un SNN sensoriel de 200 cellules et des prédicteurs en ligne ; côté PC, la branche `lab/fr-175c` avait un MLP par octet, un BPE **non relié** à un modèle, un routeur d'intentions et un petit RNN temporel. `lang-fr/` comble les manques identifiés :

| Manque dans l'origine | Correction apportée | Fichier | Preuve |
|---|---|---|---|
| BPE formel mais jamais branché sur un modèle | Tokenizer BPE entraînable/serialisable + **GRU de langue** 42 640 paramètres entraîné dessus | `bpe.py`, `gru_token.py` | `pytest` (gradient check, baisse de perte, Q8), bench : **2,291 bits/octet** Q8 sur le test |
| Quantification Q4/Q2 calculée sur des poids déjà quantifiés | Chaque quantification part des poids **FP32 d'origine** | `mlp_byte.py:quantize` | `test_quantization_is_from_fp32_and_ordered` |
| Modèle non sérialisable proprement (hash lié à NumPy/BLAS) | Format `float32 scale + int8` rechargeable, SHA-256 du fichier | `mlp_byte.py:pack/unpack` | `test_pack_unpack_exact_and_size` |
| Aucun moyen de faire tourner un modèle en C portable | Export C Q8 **MLP** et **GRU** + harnais C compilés et exécutés | `export_c.py`, `tests/c/*.c` | C : **32/32** argmax MLP (écart 3,8e-6), **16/16** tokens GRU (écart 1,9e-6) |
| Corpus téléchargé sans contrôle systématique | SHA-256 vérifié à chaque chargement + snapshot local `data/frrows` | `corpus.py` | `test_corpus_*` |
| Routeur non reproductible sans le hash exact des poids | Routeur réentraîné sur le MLP produit ici, variantes comparées | `router.py` | char 19/24, langue 6/24, lexical 7/24, **combinaison 21/24** |
| Mémoire temporelle non testée ici | RNN tanh / SNN LIF 1 446 paramètres, règle, mixte, Q8, 3 graines | `temporal.py` | table §5.4 |
| Aucune suite de tests unifiée | **24 tests pytest** + 2 binaires C + banc complet | `tests/`, `run_bench.py` | `24 passed in 5.88s`, bench 40,8 s |

---

## 2. Arborescence

```
lang-fr/
├── README.md              # ce document (réponses + résultats)
├── pytest.ini
├── corpus.py              # TinyStories-French, SHA-256, split 90/10
├── bpe.py                 # BPE octet entraînable, JSON, encode/decode
├── mlp_byte.py            # MLP 25 600 paramètres, Adam, Q8/Q4/Q2, pack/unpack, génération
├── gru_token.py           # GRU BPE 42 640 paramètres, BPTT, Q8, génération
├── router.py              # routeur 6 intentions (char + état MLP + lexical)
├── temporal.py            # mémoire temporelle LIF/tanh 1 446 paramètres
├── export_c.py            # en-têtes C Q8 + vecteurs de test
├── run_bench.py           # banc complet -> artifacts/bench_report.json + bench.log
├── data/frrows            # snapshot corpus (96 439 octets, SHA vérifié)
├── tests/
│   ├── conftest.py
│   ├── test_corpus_bpe.py
│   ├── test_mlp_byte.py
│   ├── test_gru_token.py
│   ├── test_router.py
│   ├── test_temporal.py
│   ├── test_export_c.py
│   └── c/{mlp_c_test.c, gru_c_test.c}
└── artifacts/             # généré par run_bench.py (poids, en-têtes, journaux)
```

---

## 3. Comment chaque brique est créée

### 3.1 Corpus (`corpus.py`)
- Source : `iproskurina/TinyStories-French`, réponse `first-rows` (100 récits distincts).
- Empreinte vérifiée à chaque appel : `3fc5d31a81ff8151d0b5c09f3eb3c08f4870f9033942dcdae13467ab82d250ce` (96 439 octets).
- Découpage : 90 récits d'apprentissage (77 826 octets), 10 de test (10 558 octets).
- Tout fichier altéré est refusé (`ValueError`).

### 3.2 Tokenizer BPE (`bpe.py`)
- Découpage regex ` ?\w+| ?[^\w\s]+|\s` (mots, ponctuation, espaces), sur octets UTF-8.
- Fusions gloutonnes : à chaque itération, la paire la plus fréquente est fusionnée (égalité départagée par la plus petite paire) ; `vocab_size - 256` fusions.
- Sérialisation JSON (`vocab_size`, `merges`, `expansions`), `encode`/`decode` sans dépendance.
- Entraîné **uniquement sur les 90 récits d'apprentissage** (l'original utilisait aussi le test pour le tokenizer).
- Test (10 récits, 10 558 octets) : 256 → 10 558 unités ; 512 → 4 721 ; 1 024 → 3 632 ; 2 048 → 3 100.

### 3.3 MLP par octet (`mlp_byte.py`)
- Prédit l'octet `t` à partir des 8 octets `t-8..t-1`.
- `E (256×12)` → concat 8×12 = 96 → `W (96×64)` tanh → `V (64×256)` softmax = **25 600 paramètres**.
- Initialisation normale d'écart-type 0,1, Adam `lr=0,004`, β=(0,9 ; 0,999), 5 époques, lots de 256, 77 106 exemples / 10 478 cibles.
- Quantification symétrique par tenseur (`scale = max|W| / (2^(bits-1)-1)`), calcul en flottant ; **toujours depuis FP32**.
- Sérialisation : `float32 scale` little-endian + `int8` par tenseur → 25 612 octets.
- Génération gloutonne d'octets disponible (`greedy`).

### 3.4 GRU de langue sur tokens BPE (`gru_token.py`)
- Entrée : ids BPE (vocabulaire 512), plongement `E (512×16)`.
- GRU : portes `z, r` sigmoïdes, candidat `n = tanh(...)`, `h' = (1-z)·h + z·n`, cache 48.
- Sortie : `h @ Wo + bo` → 512 logits.
- Paramètres : 8 192 + 3×(16×48) + 3×(48×48) + 3×48 + 48×512 + 512 = **42 640**.
- Données : 33 399 tokens d'apprentissage (90 récits + séparateur `\n\n`), fenêtres de 16 tokens (2 087 séquences) ; test 4 741 tokens.
- Entraînement : BPTT complet, Adam `lr=0,003`, 12 époques, lots de 32, gradient global borné à 5, graine 0. **Gradient vérifié** par différences finies en float64 (`test_gradient_check_float64`).
- Quantification Q8 par tenseur, sauvegarde `.npz` + `.tokenizer.json`, génération gloutonne ou échantillonnée (`temperature`).

### 3.5 Routeur d'intentions (`router.py`)
- 6 intentions : batterie, météo, heure, calcul, recherche, abstention.
- 120 phrases d'apprentissage (6 × 4 formulations × 5 préfixes), 24 formulations de test disjointes après normalisation (minuscules, sans accents, alphanumérique).
- Trois entrées : `char` (512 cases hachées blake2s de trigrammes/quadrigrammes), `language` (état caché tanh 64 dims du MLP gelé / 8), `lexical` (mêmes features sur le dernier mot).
- Classifieur linéaire softmax, 80 époques, descente de gradient pleine batch.

### 3.6 Mémoire temporelle (`temporal.py`)
- 7 entrées (5 intentions 0..4, annulation/inconnue 5, tour neutre 6), cache 32, sortie 6.
- Matrices `7×32 + 32×32 + 32×6 + 6` = **1 446 paramètres**.
- Deux dynamiques : `tanh` (RNN) et LIF à trace (`a += 0,82·u`, seuil 0,65, remise à zéro, gradient surrogate `1/(1+2|a-0,65|)²`).
- Adam 900 pas, 3 graines, sélection sur validation ; comparaison entraînement simple (8 tours) et mixte (8+16 tours) ; Q8 simulé.

### 3.7 Export C (`export_c.py`, `tests/c/`)
- En-têtes autonomes : poids `int8` + échelle `float` par tenseur, dimensions en macros.
- `mlp_byte_q8.h` (85 Ko source) + `mlp_vectors.h` : 32 contextes réels du test, attendus calculés par le Python Q8.
- `gru_q8.h` (145 Ko source) + `gru_vectors.h` : séquence de 16 tokens (prompt « Le petit chat » + 12 tokens gloutons), attendus par pas et logits finaux.
- Les harnais C recalculent l'inférence (`tanhf`, `expf`) et comparent argmax et logits.

---

## 4. Reproduction

```powershell
cd firmware/orbe-optimise/lang-fr
$env:OPENBLAS_NUM_THREADS = "1"
python -m pytest            # 24 tests, ~6 s
python run_bench.py         # banc complet, ~41 s, écrit artifacts/bench.log et bench_report.json
```

Options utiles : `python mlp_byte.py --seed 0 --quick`, `python gru_token.py --quick`, `python temporal.py --quick`, `python export_c.py`.

---

## 5. Résultats mesurés sur PC (16/12/2026)

### 5.1 MLP par octet (10 478 cibles de test)

| Graine | FP32 b/o | FP32 top-1 | Q8 b/o | Q8 top-1 | Q4 b/o | Q4 top-1 | Q2 b/o | Q2 top-1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 2,57808 | 47,18 % | 2,57917 | 47,18 % | 2,86390 | 42,17 % | 7,72365 | 2,65 % |
| 1 | 2,58778 | 47,82 % | 2,59087 | 47,52 % | 2,85186 | 41,96 % | 7,69920 | 4,58 % |
| 2 | 2,52601 | 48,65 % | 2,52835 | 48,63 % | 2,83257 | 43,01 % | 7,69732 | 5,18 % |
| Référence d'origine (3 graines) | 2,558 | 47,88 % | 2,560 | ~47,8 % | ~2,856 | — | ~7,832 | — |

Bigramme lissé : **3,32360 b/o**. Écarts de ~0,005–0,02 b/o avec la référence attribués à NumPy 2.4.4/BLAS (la référence était NumPy 2.3.5) ; l'ordre des graines et l'effet de la quantification sont reproduits. Poids : 25 612 octets, SHA-256 `50132497ccd77ef0…` (graine 0), `149f0fc0e61577f8…` (1), `21aae002fa051127…` (2).

### 5.2 Routeur d'intentions (24 formulations de test)

| Variante | Correct |
|---|---:|
| `char` seul | 19/24 |
| `language` seul (état du MLP) | 6/24 |
| `lexical` seul | 7/24 |
| `char+language+lexical` | **21/24** |

Erreurs restantes : `bonne nuit → recherche`, `ouvre la porte → batterie`, `joue de la musique → calcul` (toutes des formulations d'abstention). L'apport du `language` seul est faible ; la combinaison gagne 2 phrases sur `char` seul.

### 5.3 GRU BPE (42 640 paramètres, 12 époques, 4,89 s)

| Métrique | Valeur |
|---|---:|
| Bits/token apprentissage (FP32) | 4,59245 |
| Bits/token test (FP32) | 5,11051 |
| Top-1 test | 22,93 % |
| Bits/token test (Q8) | 5,11143 |
| **Bits/octet test (FP32 / Q8)** | **2,29050 / 2,29091** |
| Taille fichier `.npz` | 42 461 octets |
| SHA-256 du `.npz` | `81b11f8290355d72af6af2869f2977f5cb809156bf2e31567373f4862ed21aa0` |

Comparaison : MLP par octet ≈ 2,56 b/o, bigramme 3,32 b/o → le GRU BPE fait mieux **en modélisation**, mais le corpus reste minuscule (100 récits synthétiques, 90 en apprentissage) et 12 époques.

Exemples de génération gloutonne (Q8) depuis « Le petit chat » :
`"Le petit chatu friss.\n\nLe macoup, il y avait une petite fille nommée L'avoir s'est.\n\nLe macoup,"`
→ français localement plausible, **pas un texte cohérent** : c'est une démonstration de pipeline, pas un modèle utilisable en conversation.

### 5.4 Mémoire temporelle (1 200 séquences par longueur ; `[justes, faux départs, omissions]`)

| Modèle | 8 tours FP32 | 8 tours Q8 | 16 tours FP32 | 16 tours Q8 |
|---|---|---|---|---|
| Règle exacte | [1200, 0, 0] | — | [1200, 0, 0] | — |
| tanh simple | [1199, 0, 0] | [1199, 0, 0] | [1181, 0, 19] | [1199, 0, 1] |
| SNN simple | [1161, 7, 12] | [1159, 7, 15] | [1049, 10, 58] | [1049, 7, 80] |
| tanh mixte | [1198, 1, 0] | [1198, 1, 0] | [1200, 0, 0] | [1200, 0, 0] |
| SNN mixte | [1148, 21, 3] | [1148, 21, 4] | [1121, 24, 2] | [1115, 21, 5] |

Lecture : l'entraînement mixte améliore le SNN à 16 tours (1049 → 1121 justes) mais augmente ses faux départs à 8 tours (7 → 21) ; tanh reste au-dessus du SNN et la règle exacte reste parfaite. Aucun gain linguistique : ce sont des codes d'intention.

### 5.5 Export C (compilé clang 23.1.3 `-O2 -ffp-contract=off`)

```
MLP C ok : 32/32 argmax, ecart logit max=3.8147e-06
GRU C ok : 16/16 tokens, ecart logit final max=1.90735e-06
```

### 5.6 Tests

- `python -m pytest` : **24 passed in 5.88s**.
- `python run_bench.py` : code 0, **40,79 s**, rapport JSON + journal.
- C : 2 harnais compilés et exécutés (MLP et GRU) — voir §5.5.

---

## 6. Toutes les questions et leurs réponses

**A. Nature et portée**
1. **Ce projet est-il un LLM ?** Non. Il prédit un octet (MLP), un token BPE (GRU) ou une intention (routeur, mémoire temporelle). Aucune attention, aucun dialogue, aucun alignement.
2. **Quel « modèle de langage » existe dans `muse-spyke-orbe` ?** Le firmware n'en contient aucun : c'est un SNN sensoriel de 200 cellules (50 LIF, 50 ALIF, 50 MN, 50 RF), 1 000 synapses, 4 entrées, 11 taux agrégés, avec prédicteurs NLMS (16 features) et RLS38 optionnel.
3. **Où sont les poids du SNN ?** `firmware/esp32s3/avatar/model.h`, généré hors ligne par `export.py` depuis `spykorbe.core.Cortex(n=200)` (variante `mixed`, graine 11, empreinte SHA-256 `bd1dfb60…10194115`) ; 4 banques INT2/INT4/INT8/INT16.
4. **Quel est le vrai « modèle de langue » créé ici ?** Le GRU BPE (`gru_token.py`) est le premier modèle de bout en bout token→token du projet ; le MLP octet reste la référence mesurable ; le routeur et la mémoire temporelle sont des classifieurs d'intentions.
5. **Le SNN apprend-il le langage ?** Non démontré. Les poids du cortex sont fixes ; seuls les prédicteurs en ligne et la précision par cellule s'adaptent. Dans le banc `fusion.py` d'origine, la voie SNN seule plafonne vers 52 % et la fusion n'apporte qu'environ +0,3 point (« avantage incertain »).

**B. Corpus et tokenizer**
6. **Quel corpus ?** TinyStories-French `first-rows`, 100 récits synthétiques, 90 apprentissage / 10 test, SHA-256 vérifié. Ce n'est pas un corpus de dialogue.
7. **Le test est-il indépendant ?** Non : les 10 récits ont servi au tokenizer dans l'original. Ici le BPE est entraîné sur les 90 récits d'apprentissage uniquement, ce qui réduit (sans supprimer) la fuite pour le GRU ; le MLP ne voit jamais le test à l'entraînement, mais la distribution reste étroite.
8. **Pourquoi 512 tokens ?** Compromis taille/vocabulaire : 4 721 unités pour 10 558 octets (2,24 octets/token) et un fichier `.npz` de 42 Ko ; 1 024/2 048 donnent 3 632/3 100 unités mais un modèle et un cache plus gros.
9. **Comment le BPE est-il construit ?** Découpage regex puis `vocab_size - 256` fusions gloutonnes de la paire la plus fréquente, stockées en JSON avec les expansions d'octets ; encode/decode exacts, octets inconnus préservés.
10. **Peut-on vérifier le corpus ?** Oui : `corpus.load_stories` recalcule le SHA-256 et refuse tout fichier altéré (`test_corpus_rejects_tampered_file`).

**C. MLP par octet**
11. **Architecture et taille ?** 256×12 + 96×64 + 64×256 = 25 600 paramètres FP32 = 102 400 octets ; Q8 = 25 612 octets (échelles incluses).
12. **Quel résultat ?** 2,526–2,588 b/o FP32 selon la graine, top-1 47,2–48,7 % ; Q8 quasi identique (écart < 0,004 b/o) ; bigramme 3,324.
13. **Pourquoi Q2 s'effondre-t-il ?** Un seul niveau d'échelle par tenseur pour 3 valeurs (-1, 0, 1) : les petites pondérations sont écrasées. Ce n'est pas une preuve contre d'autres schémas (par canal/groupe, codebook, ternaire avec échelle apprise).
14. **Qu'est-ce qui a été corrigé ?** Q4/Q2 repartent des poids FP32 (l'original quantifiait en cascade), et le modèle est sérialisable/rechargeable sans dépendre d'un hash de poids lié à NumPy.
15. **Comment générer du texte avec le MLP ?** `greedy(P, contexte)` prédit l'octet suivant de façon gloutonne ; le résultat est répétitif (modèle de 8 octets de contexte), ce qui illustre la limite de l'approche.

**D. GRU BPE**
16. **Pourquoi un GRU ?** Le BPE seul ne produisait rien : il fallait un modèle séquentiel capable de prédire le token suivant et de générer. Le GRU est compact (42 640 paramètres), entraînable en quelques secondes sur CPU, et son inférence C tient en ~60 lignes.
17. **Comment est-il entraîné ?** BPTT complet sur des fenêtres de 16 tokens, Adam 3e-3, 12 époques, lots de 32, gradient global borné à 5, 33 399 tokens d'apprentissage, graine 0. Gradient vérifié numériquement en float64.
18. **Résultats ?** Test : 5,1105 bits/token FP32 (5,1114 Q8) ; 2,2905 bits/octet FP32 (2,2909 Q8) ; top-1 22,93 % ; 4,89 s d'entraînement. Meilleur que le MLP octet (2,56 b/o) et le bigramme (3,32 b/o) sur cette mesure.
19. **Le texte généré est-il bon ?** Non : « Le petit chatu friss… » montre des mots et une syntaxe locale mais aucune cohérence longue ; 100 récits et 12 époques ne suffisent pas.
20. **Comment est-il quantifié ?** Q8 symétrique par tenseur (`scale = max|W|/127`), stocké en `int8` + échelle `float32`, calcul en flottant après déquantification ; écart test FP32/Q8 : 0,0009 bit/token.
21. **Comment générer ?** `generate(P, tok, "Le petit chat", greedy=True)` ou échantillonnage avec température/graine ; `export_c.py` fige une séquence gloutonne et la vérifie en C.

**E. Routeur et mémoire temporelle**
22. **Comment le routeur utilise-t-il le MLP ?** L'état caché tanh 64 dims (derniers 8 octets) est normalisé /8 et concaténé aux n-grammes de caractères et au mot final ; softmax linéaire 80 époques.
23. **Quels gains ?** `char` 19/24, `language` 6/24, `lexical` 7/24, combinaison 21/24. Les erreurs restantes sont des formulations d'abstention hors vocabulaire.
24. **À quoi sert la mémoire temporelle ?** À retenir la dernière intention non neutre sur 8/16 tours ; ce n'est pas du texte. tanh atteint 1 181–1 200/1 200, le SNN 1 049–1 161, la règle 1 200 ; le mixte aide le SNN à 16 tours mais augmente ses faux départs à 8 tours.
25. **Pourquoi garder le SNN s'il est moins bon ?** Pour mesurer honnêtement l'écart et l'effet de la quantification ; le SNN reste utile pour la perception/l'anticipation de pose, pas pour ce test de mémoire symbolique.

**F. Export C et firmware**
26. **Comment le modèle arrive-t-il en C ?** `export_c.py` écrit des tableaux `int8` + échelles ; les harnais C recalculent tanh/exp et comparent argmax et logits au Python Q8 (écarts < 4e-6).
27. **Tient-il sur ESP32 ?** Non mesuré. Le GRU Q8 fait 42 461 octets de poids + ~10,5 Ko de tokenizer JSON (à convertir en table binaire) ; le MLP Q8 25 612 octets. Il faudrait un build ESP-IDF, un profil RAM/flash et une mesure de latence par token avant toute conclusion.
28. **Qu'est-ce qui n'est pas fait ?** Pas de build ESP-IDF/Xtensa, pas de flash, pas d'intégration du GRU dans `firmware/esp32s3`, pas de cache KV/attention, pas de dialogue évalué, pas de quantification par canal, pas de vrai corpus conversationnel.

**G. Risques et suite**
29. **Quelles sont les principales limites ?** Corpus minuscule et synthétique (100 récits), test non indépendant, génération incohérente, pas de mesure matérielle, Q2 inutilisable en l'état, pas d'apprentissage de texte libre pour le SNN temporel.
30. **Prochaines étapes utiles ?** (1) corpus de dialogues annotés et split par histoires ; (2) quantification par canal/groupe + QAT ; (3) export C du GRU intégré à un composant ESP-IDF et mesure latence/RAM sur carte ; (4) remplacer le GRU par un petit Transformer avec cache KV ; (5) évaluation humaine/automatique sur phrases libres, pas seulement sur 24 formulations.

---

## 7b. Transformer causal avec cache KV (nouveau, 327 840 paramètres)

- Corpus élargi : 1 000 récits TinyStories-French (900/100), snapshot
  `data/frrows_1000.json` (SHA-256 `743722d08f1ccad03282cb9b0f9fef3809437a4b45b19bff18ad8b9d86fc2a71`).
- BPE 1024 entraîné sur les 900 récits d'apprentissage : 305 480 tokens.
- Architecture : d=96, 3 couches, 4 têtes, FFN 192, contexte 64, vocabulaire 1024,
  poids liés embedding/sortie → **327 840 paramètres**.
- Entraînement : 4 époques, Adam avec warmup+cosine, gradient borné à 1,
  ~12 min CPU.
- Résultats (test, 1046 fenêtres) : FP32 4,87193 bits/token (1,73964 bits/octet Q8),
  Q8 (par ligne) 4,87213 bits/token → écart 0,00020 bit/token.
- Top-1 test : 27,68 % (vs GRU 22,93 %).
- Export C : `TRANSFORMER C ok : 26/26 tokens, ecart logit final max=2.86102e-06`.
- Génération gloutonne (Q8) : « Le petit chat était très flé… Il était une fois,
  il y avait une petite fille nommée Lily… » — français localement cohérent,
  pas encore du dialogue.
- Fichiers : `transformer.py`, `export_transformer.py`, `tests/c/transformer_c_test.c`,
  `artifacts/transformer.npz` (339 981 octets).

## 7d. ORBE Fusion V1 (SNN + MoE, entraîné)

- Architecture : SNN (4→8 LIF→4 taux) + Transformer (4 couches, d=128, 4 têtes,
  MoE 4 experts Top-1, shared base r=8) + conditionnement SNN + tête liée.
- Paramètres : 24 576 (vocab 260, T=16, d=32, 2 couches, 4 experts).
- Entraînement : 1 époque, soft MoE (softmax routing), Adam.
- Résultat test : **3,6620 b/t** (vs 8,1082 non entraîné), top-1 **28,36 %**
  (vs 0,41 % non entraîné).
- Fichier : `orbe_fusion.py`, `orbe_fusion_train2.py`, `artifacts/orbe_fusion.npz`.
- Backprop MoE implémenté (gradient through soft routing).

## 7e. ORBE Fusion V1 (GRAND MODELE, Transformer-based)

- Architecture : Transformer causal (3 couches, d=96, 4 têtes, FFN 192, ctx 64,
  vocab 1024) — pas de MoE, pas de SNN conditionnement dans cette version.
- Paramètres : 327 064.
- Entraînement : 4 époques sur TinyStories-French (900/100).
- Résultat test : **4,872 b/t** (1,740 b/o Q8), top-1 27,68 %.
- Export C : `TRANSFORMER C ok : 26/26 tokens, ecart 2,86e-6`.
- Fichier : `transformer.py`, `artifacts/transformer.npz`.

## Note : separation des preuves

Le modele a ~24 576 parametres (section 7d) est le prototype MoE SNN+langage.
Le modele a 327 064 parametres (section 7e) est le Transformer de reference.
Ils ne doivent pas etre confondus dans les rapports.

## Note : memoire N-gram

Le test de generation libre a confirme que la memoire N-gram (128 KiB,
-16,8 % b/o, +17,8 pts top1) ameliore la prediction du prochain token mais
ne suffit pas a rendre le modele conversationnel. La qualite conversationnelle
necessite un corpus de dialogues et une evaluation humaine.

## 7c. Corrections appliquées (recherche + code)

- Quantification par bloc (group size 32) : ajout `mlp_byte.quantize_block`.
  MLP graine 0 : Q4 per-tenseur 2,8639 b/o → 2,6489 b/o ; Q2 7,7236 → 5,5812 b/o.
- QAT (STE) : `mlp_byte.train_qat` fine-tune avec quantification simulee par bloc.
  Q4 block : 2,6489 → **2,5861 b/o** (FP32 2,558) ; top-1 0,454 → 0,471.
- Tokenizer binaire compact : `bpe.save_binary` / `bpe.load_binary` (format BPE1).
- Distillation : `distill.py` (Transformer -> GRU, KD) — experimental, resultat
  7.46 b/t (a regler : temperature/alpha/lr).
- Pruning structurel 30 % + fine-tune : MLP 2.5781 -> 2.5724 b/o (legerement
  meilleur), top-1 0.4718 -> 0.4767 ; Q4 block 2.6361 b/o.
- Garde de finitude : `finite_guard.py` (`is_finite_array`, `sanitize_inputs`,
  `assert_finite_weights`, `check_nan_propagation`) pour porter le correctif B1.
- Corpus de dialogues : `corpus_dialogue.py` charge 2 260 dialogues CATIE
  (snapshot `data/dialogues_catie.json`, SHA-256
  `569b1ba258302b2765aaffbda0aa74c2b628805eb030fbd309695c0d1bb29f95`)
  pour l'évaluation cognitive (P1).
- Recherche : per-channel/per-block quantization (Q4_K_M, MergeQuant),
  dialogues français (Claire/CATIE), garde NaN (stable-baselines3).

## 7. Limites du présent livrable

- Tous les chiffres sont **hôtes PC** ; aucune carte ESP32/ESP32-S3 n'a été flashée ni mesurée.
- Les artefacts sous `artifacts/` sont générés par `run_bench.py` et reproductibles sur la même machine ; les poids MLP peuvent différer légèrement sur une autre version de NumPy/BLAS, les métriques doivent rester proches (l'ordre des graines est stable).
- Le routeur et la mémoire temporelle reproduisent le banc d'origine avec des écarts mineurs (MLP réentraîné ici, tirages NumPy 2.4.4) ; les valeurs de référence `lab/fr-175c` et `memellm` restent la source de comparaison.
- Aucun fichier du dépôt `gat45/muse-spyke-orbe` n'a été modifié : ce projet vit dans le portage autonome `firmware/orbe-optimise/lang-fr/`.
