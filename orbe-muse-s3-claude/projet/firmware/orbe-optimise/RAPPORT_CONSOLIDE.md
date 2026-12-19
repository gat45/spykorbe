# Rapport consolide Orbe / lang-fr

Date : 17 decembre 2026
Emplacement : firmware/orbe-optimise/RAPPORT_CONSOLIDE.md

## Ce qui est bon (prouve)
- World model Plus2 : tests host OK ; 74/81 phases exactes en synthetique ; gain temps calcul au repos (2190/1973/2044 us vs 3172/2267/2592 us) ; NVS versionnee refusee si invalide.
- SNN : 200 cellules (50 LIF, 50 ALIF, 50 MN, 50 RF), 1000 synapses, 4 entrees, 11 taux, NLMS/RLS38, poids fixes exportes (cortex.h, SHA bd1dfb60...10194115), 4 banques INT2/4/8/16.
- lang-fr : MLP 2.56 b/o, GRU 2.291 b/o, Transformer 1.740 b/o Q8 (327 840 p) ; export C bit-exact (MLP 32/32, GRU 16/16, Transformer 26/26, ecarts < 3e-6) ; 24 tests pytest verts.
- Memoire temporelle : tanh 1181-1200/1200, regle 1200/1200.
- Routeur : 21/24 intentions.
- Budget SNN : suspension challenger = -38.5 % de mises a jour cellulaires ; pic 300->100 = -66.7 %.

## Ce qui est mauvais / non prouve
- Aucun gain memoire prouve (metriques quasi constantes au repos).
- Premier run M5 : MAE temps calcul 13 570 us vs 13 256 us (pas de gain).
- Aucune validation conversation reelle ; corpus synthetique (1 000 recits TinyStories) ; generation encore incoherente au-dela de quelques mots.
- Q2 inutilisable en per-tenseur (7.70 b/o) ; Q4 per-tenseur degrade (2.86 vs 2.58) ;
  mais Q4 par bloc (group 32) recupere : 2.6489 b/o (+0.07 vs FP32). QAT a faire.
- Aucun build ESP-IDF ni flash ; aucune mesure materielle (RAM/latence/energie).
- SNN ne redige pas de texte ; pas d'attention ni de dialogue ; LLM = tete conditionnee.
- RLS38 : resultats synthetiques uniquement ; bruit (+1.78 % MSE) et repeat (+20.51 %) se degradent.
- World model : demande moyenne non bornee (pas de pire cas) ; concurrence NVS non garantie ; snapshot non atomique.

## Angles morts
- Cout total non mesure : le world model ne voit que orb_step + snapshot, pas scene(), LVGL, audio, reseau.
- Pas de causalite demontree pour le SNN ni pour le LLM ; pas de test humain sur phrases libres.
- Pas de gestion NaN en entree (B1) avant toute extension.
- Pas de corpus de dialogues ni de split par histoires pour l'evaluation cognitive.
- Pas de tokenizer binaire compact (JSON ~10.5 Ko) ni de quantification par canal pour le MLP.
- Pas de reprise HFP reelle (plus2_hfp_select refuse si requested).
- Masque de spikes residuel apres gap (39 bits actifs, 0 spikes effectifs).

## Consommation CPU / RAM (estimations)
- World model : 2 176 o PSRAM + 892 o NVS.
- SNN (Orb) : 7 296 o + 6 000 o etats.
- MLP Q8 : 25 612 o.
- GRU Q8 : 42 461 o + ~10.5 Ko tokenizer.
- Transformer Q8 : 339 981 o + tokenizer JSON.
- Audio capture : 32 001 + 64 001 o (16 kHz PCM16).
- MP3 TTS : 128 Ko differe.
- SRAM interne libre au repos : ~56 707 o (min 45 660).
- PSRAM libre au repos : ~192 948 o.
- Total modeles : ~410 Ko (flash/PSRAM).
- Budget disponible : 8 Mo PSRAM / 32 Mo flash.

Conclusion : les modeles tiennent largement en flash/PSRAM, mais la SRAM interne (blocs DMA, pile worker) est la contrainte reelle.

## Rapport de bugs du debut (audit initial, issue #1 / contre-audit M4.4)

P0 - a corriger avant d'etendre
1. B1 - Entrees non finies : orb_clip laisse passer NaN ; 48/64 poids elus finis juste apres, 0/64 apres 300 pas sains, checksum valide. Sanitation des 4 entrees a la frontiere de orb_step, bornes + isfinite avant orb_save, preserver le dernier checkpoint NVS.
2. Banc predictif causal : comparer la prediction du pas precedent a l'observation courante avant orb_step ; exclure les pas a travers un gap.
3. Variantes compilees : empreinte du header, macros, compteurs population/challenger ; ne pas confondre blocage d'election et suspension du challenger.
4. RLS numerique : covariance symetrique, definie positive, conditionnement, saturation, stress 270 k pas + ASan/UBSan.
5. Masque de spikes residuel apres gap : orb_gap efface les cellules mais conserve fired et rates (39 bits actifs, 0 spikes).
6. Lissage d'observation invalide : level peut rester NaN apres echantillon non fini.
7. Reprise HFP en appel : plus2_hfp_select refuse la selection si requested reste vrai.
8. A2DP maintient 100 neurones entre les reponses (budget non libere).

P1 - Ressources et decisions
- RLS38 : 14 192 o vs 7 296 o NLMS ; macro desactivee par defaut ; ne pas activer sans mesure.
- NVS : confirmer persistance sur materiel (interruption, restauration, reprise).
- Distinguer casque connecte de communication effective.

P2 - Materiel
- M4.4 non qualifiee stable ; HFP mSBC/CVSD, micro Shokz, latence, reprise non valides.
- Pas de flash experimental sans autorisation et plan de retour.

Verdict initial : a reviser ; M4.4 non qualifiee stable ; aucun gain cognitif etabli.