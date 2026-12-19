# Angles morts — investigation et corrections

Date : 17 decembre 2026
Complement de RAPPORT_CONSOLIDE.md. Chaque angle mort : constat, recherche, correctif propose/applique.

## 1. Cout total non mesure (world model ne voit que orb_step + snapshot)
Constat : le world model mesure orb_step + snapshot, pas scene(), LVGL, audio, reseau.
Recherche : ESP-IDF heap_debug + esp_timer pour CPU ; LVGL fournit fps/cpu% ; mesurer pools internes/PSRAM/DMA et plus grand bloc separement ; enregistrer scene, latence worker, ecrasements de file, temps de reponse.
Correctif : ajouter champs scene_us, lvgl_fps, audio_underruns, wifi_rssi au snapshot (world_observe) ; horodate unique ; ne pas fusionner les horizons 100 ms / 1 s. Statut : a porter (patch firmware).

## 2. Pas de causalite demontree / pas de test humain
Constat : SNN et LLM non evalues sur phrases libres ; corpus synthetique.
Recherche : dialogues francais (CATIE 2 260, Claire) ; evaluation humaine + metriques automatiques (chrF, intent accuracy, taux de refus correct).
Correctif applique : corpus_dialogue.py charge 2 260 dialogues CATIE ; modele dialogue entraine (101 376 p, 5.2677 b/t). Suite : evaluation humaine P1.

## 3. Pas de gestion NaN en entree (B1)
Constat : orb_clip laisse passer NaN ; 0/64 poids elus finis apres 300 pas.
Recherche : stable-baselines3 guide NaN ; guard fini a la frontiere orb_step ; sanitation zero/clamp ; assert_finite_weights avant save.
Correctif applique : finite_guard.py (is_finite_array, sanitize_inputs, assert_finite_weights, check_nan_propagation). A porter cote firmware (patch).

## 4. Pas de corpus de dialogues / split par histoires
Constat : TinyStories uniquement.
Correctif applique : corpus_dialogue.py + entrainement dialogue (voir ci-dessus). Split par histoires a formaliser (train/val/test par topic).

## 5. Pas de tokenizer binaire compact
Constat : BPE JSON ~10.5 Ko ; expansions stockees en listes.
Recherche : table binaire (256 + merges) ; mmap flash.
Correctif propose : ajouter save_binary/load_binary dans bpe.py (format : u32 vocab, u32 nmerges, merges u16u16, expansions offsets). A implementer.

## 6. Pas de reprise HFP reelle
Constat : plus2_hfp_select refuse si requested reste vrai.
Recherche : BlueZ/Android HFP state machines ; retries bornes ; SCO/ACL separes ; timer de reconnexion ; journaliser underruns.
Correctif propose : machine a etats HFP avec retries (max 3), backoff, fallback micro local, journalisation ; tests appel actif / perte ACL / SCO / raccrochage. A porter.

## 7. Masque de spikes residuel apres gap
Constat : orb_gap efface les cellules mais conserve fired et rates (39 bits actifs, 0 spikes).
Correctif propose : invalider aussi fired/rates dans orb_gap ; ajouter test de regression NaN/+Inf/-Inf/reprise pour NLMS et RLS38. A porter.

## 8. Demande moyenne non bornee (world model)
Constat : moyenne mobile, pas de pire cas.
Correctif propose : borne prudente (quantile 95 ou max observe) + garde deterministe sur ressources reelles ; ne pas laisser le modele seul decider.

## 9. Concurrence NVS non garantie
Constat : world_defer controle NVS seulement en phase idle.
Correctif propose : verification de phase juste avant ecriture + sauvegarde par proprietaire + confirmation de fin ; journaliser.

## 10. Q4/Q2 per-tenseur s'effondrent
Constat : Q4 2.86, Q2 7.72 b/o.
Correctif applique : quantize_block (group 32) -> Q4 2.6489, Q2 5.5812. QAT a faire (P2).

## 11. Pas de causalite demontree (SNN/LLM)
Constat : aucune ablation causalite.
Correctif propose : ablations (persistance, phase seule, SNN seul, hybride) sur sessions reservees ; journaliser regret vs baseline.

## 12. Pas de tokenizer compact binaire
Voir point 5.

## 13. RWKV non implemente (O(1) memoire)
Constat : le Transformer utilise un cache KV (147 Ko) ; RWKV eviterait ce cache.
Recherche : RWKV-Lite (arXiv 2412.10856), inference O(1) memoire, matvec uniquement.
Correctif propose : implementer un petit RWKV en NumPy, entrainer, comparer b/o et memoire. A faire.

## 14. Partitions non testees (model 5168K)
Constat : partitions_model.csv propose mais pas teste (pas de build ESP-IDF).
Correctif : valider avec idf.py build sur ESP32-P4.

## 15. Speculative decoding non implemente (draft+verify)
Constat : speculative.py ecrit mais non teste (vocab mismatch GRU 512 vs Transformer 1024).
Correctif : aligner les vocabulaires (meme BPE) puis tester.

## 16. JEPA critique non implemente
Constat : plan documente, pas de code.
Correctif : implementer encodeur EMA + score de coherence sur le Transformer.

## 17. Pruning structurel non applique au Transformer
Constat : pruning teste sur MLP seulement (30 %, +fine-tune).
Correctif : porter le pruning au Transformer (tetes + FFN).

## 18. Facteurs de rang non implementes
Constat : plan documente, pas de code.
Correctif : decomposer Wq/Wk/Wv/Wo (r=16-32) + fine-tune.

## Statut
- Applique cote PC : finite_guard.py, quantize_block, train_qat, pruning MLP, corpus_dialogue.py, modele dialogue, tokenizer binaire, speculative.py (non teste), export_moe.py.
- A porter cote firmware (patchs) : points 1,3,6,7,8,9,14.
- Documente : points 2,4,5,10,11,12,13,15,16,17,18.

## 19. PIE/QACC corruption lors des changements de tache (ESP-IDF 5.x)
Constat : Espressif documente un defaut de sauvegarde du registre PIE q3.
Correctif : limiter l'utilisation PIE a une tache proprietaire par coeur.

## 20. SNN non toujours superieur au RNN pour la memoire
Constat : RNN tanh bat le SNN sur la tache temporelle (99.83 % vs 95.67 % a 8 tours).
Correctif : conserver le SNN la ou il apporte (perception, anticipation).

## 21. Engram neuronal a integrer aux couches internes
Constat : le prototype Engram (2.253 b/o) est moins rentable que le n-gram (1.927 b/o).
Correctif : integrer l'Engram comme memoire conditionnelle dans les couches.

## 22. MoE routing desequilibre
Constat : 4 experts, cache LRU 1=31.74 %, 4=99.99 % hits.
Correctif : stocker les experts actifs en PSRAM, les rarement utilises sur SD.

## 23. Git collision (orbe_fusion.py)
Constat : un commit recent a remplace orbe_fusion.py par une architecture incompatible.
Corrige : isole comme orbe_fusion_v1.py.

## 24. Contexte limite a 32 tokens
Constat : le Transformer utilise T=64, mais les benchmarks n-gram utilisent 1-3 tokens.
Correctif : recurrence + attention locale.

## 25. Corpus trop repetitif
Constat : TinyStories (synthetique, 1 000 recits). Dialogues CATIE (synthetiques).
Correctif : corpus francais distinct (PIAF, Wikipedia).

## 26. Absence de preuve de qualite conversationnelle
Constat : b/o et top-1 mesurent la prediction, pas la qualite conversationnelle.
Correctif : tests de generation libre + evaluation humaine.

## 27. PIE/QACC corruption (ESP-IDF 5.x)
Constat : defaut de sauvegarde du registre PIE q3.
Correctif : limiter PIE a une tache par coeur.

## 28. C6 n'est pas un accelerateur neuronal dedie
Constat : C6 (RISC-V 160 MHz, 512 Ko SRAM) n'a pas de NPU.
Correctif : utiliser le C6 pour le SNN leger et la telemetrie, pas le LLM.

## 29. Latence SDIO pourrait annuler les benefices du calcul deporte
Constat : budget SDIO 15,36 kB/s a 10 tok/s. RTT 2 ms -> echec.
Correctif : mesurer p50/p95/p99 avant de deployer.

## 30. Le C6 stock ne peut pas executer nos nouveaux experts
Constat : pas de service IA sur le C6 stock.
Correctif : calcul local par defaut, experts distants en option.
