# Plan d'integration : modele de langage dans Orbe

Objectif : passer de "aucun LLM dans le firmware" a un assistant dont
l'apport est **prouve** sur memoire de conversation reelle, charge totale et
gain cognitif, sans regression audio/Muse. Le world model (`orb_world.h`)
est le **planificateur** de l'inference, jamais le redacteur.

## 0. Etat de depart (verifie)

- `muse-spyke-orbe` : SNN 200 cellules (50 LIF/ALIF/MN/RF), 1000 synapses,
  4 entrees, 11 taux, NLMS/RLS38, poids fixes, aucun LLM.
- `lang-fr/` : MLP octet 25 600 p, GRU BPE 42 640 p (2,291 b/o Q8),
  Transformer causal avec cache KV (~326 k p, en cours), routeur (21/24),
  memoire temporelle 1 446 p, export C Q8 verifie (MLP 32/32, GRU 16/16).
- World model Plus2 : 74/81 phases exactes en synthetique, gain temps calcul
  au repos (2 190 vs 3 172 us) mais memoire quasi constante ; pas de gain
  prouve en conversation reelle.
- Cibles documentees : ESP32-S3 1.75C (8 Mo PSRAM, 32 Mo flash), TinyTalk 2
  (8 M Q4, ~5 t/s EN), Odo B (5,9 Mo), Ito INT8 (3,8 Mo).

## 1. Architecture cible (fusion world model <-> LLM)

```
Muse (etat, audio, appels, Wi-Fi/BT, IMU, batterie)
   -> adaptateur sensoriel horodate (10 Hz, pas de PCM/transcription)
   -> World model (phase, demande 5 ressources, horizon 1 s)
   -> Garde deterministe (heap, bloc DMA, PSRAM, files audio, deadlines)
   -> [si repos + blocs suffisants] LLM (prefill puis decode)
   -> Sortie courte + journal (observation -> prediction -> recommandation ->
      acceptation/refus -> action -> resultat -> mise a jour)
SNN = contexte/anticipation, jamais redaction.
```

Regles non negociables :
- Aucune action hors liste (suspendre challenger, cadence rendu 10->5 Hz,
  reporter NVS, reserver/liberer travail optionnel).
- Jamais de controle direct des appels, HP, PTT, volume, connexion.
- Pas d'allocation dans callback audio ; pas de transcription dans la memoire.
- Sortie visuelle 11 faces dynamique preservee.

## 2. Phases et criteres d'acceptation

### P0 - Fondations mesurables (host, 2 semaines)
- [ ] World model : snapshot atomique horodate (1 lecture des 5 grandeurs).
- [ ] Multi-horizon 100 ms / 1 s distincts (pas fusionnes).
- [ ] Prediction conditionnee par action (a, effet) + journal regret vs
  baseline/persistence.
- [ ] Garde deterministe bornee sur ressources reelles (pas moyenne seule).
- [ ] NaN/Inf a la frontiere `orb_step` ; `isfinite` + bornes avant `orb_save`.
- [ ] Tests host : causalite, conservation, checkpoints, budget, audio.
Critere : `test_world.c` etendu (phases + memoire + action) vert ; MAE modele
< MAE persistence sur sessions reservees.

### P1 - Banc conversationnel reel (host + cible, 3 semaines)
- [ ] Corpus de dialogues francais annote (pas TinyStories) : intents,
  contexte multi-tours, entites, reponses attendues.
- [ ] Split par histoires (train 80 / val 10 / test 10), graines 0-7 reglage,
  8-23 evaluation finale non vue.
- [ ] Evaluation automatique : exactitude intent, BLEU/chrF, taux de refus
  correct, latence prefill/decode, pics RAM, underruns.
- [ ] Mesures materiel : p50/p95/p99 PCM/I2S, pertes micro, heap min,
  bloc DMA, PSRAM, CPU worker, erreur MSE, calibrage prediction.
Critere : gain mesurable vs reference (persistance + regle) sur au moins 1
metrique avec p < 0,05 sur 3 sessions reservees ; sinon garder reference.

### P2 - Quantification et export (host, 2 semaines)
- [ ] Per-canal/per-groupe Q4/Q2 (deja per-ligne dans transformer) + QAT
  court pour Q4.
- [ ] Export C Q8 du Transformer (attention + cache KV) verifie bit-exact
  (argmax + logits < 5e-3) sur 32 sequences.
- [ ] Tokenizer binaire compact (table d'expansions) au lieu de JSON.
Critere : taille poids + tokenizer < 4 Mo ; inference C <= 2x Python.

### P3 - Integration firmware (cible, 3 semaines)
- [ ] ESP-IDF composant `lang_model` chargeant poids Q8 depuis flash mmap.
- [ ] Prefill et decode mesures sur 1.75C (TinyTalk-like : 5 t/s cible).
- [ ] Coexistence SNN (100 cellules) + LLM + audio DMA : A/B/A/B.
- [ ] World model declenche l'inference uniquement en repos + blocs OK.
Critere : aucune regression audio (underruns 0), pas de reset, heap min
documente, sortie graphique native identique pour memes etats.

### P4 - Amelioration cognitive (4+ semaines, conditionnel)
- [ ] Memoire de conversation persistante (NVS versionnee, reprise apres
  reboot) avec reutilisation verifiee.
- [ ] Evaluation humaine sur phrases libres (pas seulement 24 formulations).
- [ ] Si gain prouve : STDP/neuromodulation isolee, transfert de
  connaissance 100->200, homoeostasie ALIF par face.
- [ ] Si pas de gain : conserver le SNN comme experience, pas comme
  justification technique (decision issue 1).

## 3. Fusion pertinente des deux modeles

Oui, fusion pertinente **sous conditions** :
- World model = planificateur de ressources (quand lancer l'inference).
- LLM = generation de texte courte, conditionnee par l'etat SNN (intent,
  niveau, phase) via un prompt structure, jamais l'inverse.
- SNN = contexte/anticipation, jamais redaction.
- Garde deterministe toujours prioritaire sur les deux.

Non pertinent si : le world model devient un predicteur de texte, ou le LLM
controle l'audio/les appels. Dans ce cas, separation stricte.

## 4. Risques et sorties de secours

- Corpus minuscule (1000 recits synthetiques) -> resultats ne se transferent
  pas au dialogue libre. Mitigation : corpus de dialogues annote + test humain.
- Q4/Q2 s'effondrent en per-tenseur -> per-canal + QAT (P2).
- Pas d'ESP-IDF/flash disponible ici -> P3 conditionne a un environnement
  avec SDK Muse epingle (6.0.3) et carte 1.75C.
- Si le LLM ne bat pas la reference : garder le comportement de reference
  (regle issue 1), conserver le SNN comme experience.

## 5. Livrables attendus

- `lang-fr/INTEGRATION_PLAN.md` (ce document) + mise a jour README.
- `lang-fr/transformer.py` entraine sur 1000 recits, export C verifie.
- `firmware/m5stick-plus2` : world model ameliore (P0) + composant LLM (P3).
- Rapports MemLLM : mesures brutes, distinction host/carte, limites.

## 6. Prochaine action immediate

1. Entrainer le Transformer sur 1000 recits (background, ~10-20 min CPU).
2. Per-canal Q4 + test gradient.
3. Export C Q8 + harnais.
4. Etendre `test_world.c` (action + memoire).
5. Rediger le corpus de dialogues (P1) et le protocole de mesure materielle.