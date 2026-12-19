# N-gram lookup, Engram et experts deportes C6

Synthese des recherches (memellm, gat45/p4, gat45/memellm).

## 1. N-gram lookup table (resultats reels)

Corpus : 900 train + 100 held-out, hash 743722d08f1ccad03282cb9b0f9fef3809437a4b45b19bff18ad8b9d86fc2a71,
65 184 tokens / 182 611 octets de test. Fusion V1 checkpoint Q4 seed0.

| Table | Octets | Couverture | Draft hit | Accord top1 LLM | b/o mix .5 | top1 mix .5 |
|---|---:|---:|---:|---:|---:|---:|
| none | 0 | 0 % | - | - | 2.31696 | 15.67 % |
| 4096 | 32768 | 41.15 % | 52.98 % | 36.63 % | 2.05883 | 27.82 % |
| 8192 | 65536 | 48.32 % | 53.41 % | 33.40 % | 1.98786 | 30.90 % |
| 16384 | 131072 | 53.75 % | 53.96 % | 31.21 % | 1.92725 | 33.46 % |

- 128 KiB + V1 weights = 330 528 octets. -16.82 % b/o, +17.79 points top1.
- C/Python parity : 195552/195552 lookups sur les 3 tables.
- C99 -O3 -Wall -Wextra -Werror. Temps C via ctypes inclut overhead Python.
- Resultats descriptifs : pas de selection definitive sans second test independant.
- Tokenizer V2 4096 necessitera cle plus large ou hashing avec controle collision.

Format : enregistrement 8 octets (cle exacte 32 bits, token 16 bits, confiance 8 bits, count 8 bits).
Lookup par recherche binaire. Melange p'=(1-w)*pLM+w*onehot(candidate), w=alpha*confiance.

## 2. Trois mecanismes distincts

1. **N-gram statistique** : petit lexique, distribution mixte, gain de score mesure.
2. **Speculation N-gram (REST/CREST)** : proposer plusieurs tokens, verifier chacun par target. Aucune modification de distribution cible. Gain vitesse seulement si verification batch amortit le cout. ORBE decode un token a la fois, donc aucune acceleration prouvee. Accord hit 31.2-36.6 % avec greedy V1 : faible pour draft multi-token.
3. **Engram neuronal** : hash deterministe n-gram -> embeddings appris, projection gate dependant du hidden. Tables d=16/32 en Q4 avec echelle FP16 par ligne : 1024x16=10 KiB, 4096x16=40 KiB, 8192x32=144 KiB, 16384x32=288 KiB. Entrainees avec LM. Ne pas assimiler ngram statistique a Engram.

## 3. Experts deportes C6 — estimation

| Type | Matrices/couche | Q4 groupe32 | MAC min/activation | Destination |
|---|---:|---:|---:|---|
| Expert complet | 73728 | 40.5 KiB | 73728 | P4 |
| rang32 | 30720 | 16.875 KiB | 30720 | P4 ou C6 experimental |
| rang16 | 15360 | 8.4375 KiB | 15360 | C6 experimental |
| rang8 | 7680 | 4.21875 KiB | 7680 | C6 experimental |
| mini expert 16->32->8 | 768 | 432 B | 768 | C6 asynchrone |
| mini SNN 32-64 cellules | 256-512 synapses | variable | mesurer spikes | C6 asynchrone |

- Experts ORBE-M repartis sur 4 couches : expert complet = 294912 poids / 162 KiB, rang16 = 61440 / 33.75 KiB.
- Valeurs matrices seules, hors code, scales, activations, pile, transport.
- Mini expert 16->32->8 non compatible avec hidden d=192 (tete specialisee avec projections).

## 4. Lien SDIO (P4-C6)

- d=192 INT8 : 192 o send + 192 o retour (hors headers).
- FP16 : 384 + 384.
- 4 appels par token => 1536 o (INT8) payload.
- A 10 tok/s = 15.36 kB/s.
- SDIO Hosted utilise blocs 512 octets ; overhead et contention peuvent dominer.
- RTT p50/p95/p99 a mesurer, pas deduire du debit brut.
- Condition de gain synchrone : T_C6_calcul + RTT < T_P4_calcul.
- En parallele avec expert partage P4 : max(T_shared, T_C6+RTT) < T_shared+T_private_local.
- Exemple hypothetique (30 MMAC/s P4, 5 MMAC/s C6, RTT 1 ms) : expert complet local 2.46 ms vs distant 15.75 ms ; rang16 local 0.512 ms vs distant 4.072 ms ; shared (110592 MAC) 3.686 ms -> distant top1 parallelise 4.072 vs 4.198 local, gain marginal 0.126 ms avant couts additionnels. RTT 2 ms -> echec.
- Aucun debit C6 mesure. Les 160 MHz ne sont pas 160 MMAC/s ; budget 1 % CPU a 160 MHz = 1.6M cycles/s max.

## 5. Architecture choisie

Trois mecanismes distincts a combiner :
1. N-gram statistique (petit lexique, distribution mixte, gain mesure).
2. Speculation N-gram (REST/CREST) pour acceleration (si verification batch).
3. Engram neuronal (hash deterministe, embeddings appris, gate dependant du hidden).

Plus experts deportes sur C6 (asynchrone, mini-experts 768 MAC).

## 6. Validation requise

- Tables binaires triees, valider taille/version/hash tokenizer, integrite, ordre, bornes.
- Test de deduplication et corpus FR distinct.
- Mesurer RTT p50/p95/p99 SDIO.
- Comparer a augmentation parametres dense/MoE iso stockage/compute.
- Pas de C melange logits test ; a integrer.

## 7. Sources

- ngram_lookup.c/h, bench_ngram_lookup.py : dans lang-fr/.
- C6_DISTRIBUTED_ENGRAM.md : dans orbe-optimise/.
- gat45/memellm : commit 76defa7 (ngram lookup + C6 distributed experts).