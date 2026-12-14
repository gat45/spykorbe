# SPYKORBE v0.3 — cortex neuronal hybride, predictif et adaptatif

**Nom de travail : SPYKORBE.** Sous-titre fonctionnel : cortex a spikes hybride, predictif et adaptatif, oriente corps. L'adaptation autonome est un objectif, non une fonction entierement realisee. Date : 2026-12-14. Statut : prototype de recherche executable sur CPU ; HTP, GPU et WebGPU facultatifs. Pas de dependance CUDA, PyTorch, Android ou NPU. Aucun appel OEM ni action materielle dans cette version.

## A. Decision, provenance et preuves

**REPRODUCED** : les quatre dynamiques sont couplees par un graphe recurrent commun, avec les spikes du pas precedent. Le readout ridge apprend a predire l'evolution d'un systeme thermique synthetique. Le melange n'est pas superieur aux references sur le banc choisi. Aucun gain energetique, intelligence generale ou criticite demontre.

Bases a conserver (aucune modification de ces versions) :
- Orbe : https://github.com/Tagman45/Orbe/tree/7ce961cf24bc588d22b61f98f5bea8dab123f3fd
- Contrat des 20 capacites, 49 liens de base, Q10, 24 pas/s : https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/config/network.json
- Vote et formats : https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/docs/AGENT_SNN.md
- World model : https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/docs/WORLD_MODEL_ORBE.md
- JARVIX v15 : https://github.com/Tagman45/Orbe/tree/main/archive/heritage-genesis-jarvix-sosc-20261214/sources/02-jarvix/v15
- Topologie JARVIX : https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/archive/heritage-genesis-jarvix-sosc-20261214/sources/02-jarvix/v15/sparse_topology_engine.py
- Generateur historique : https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/archive/heritage-genesis-jarvix-sosc-20261214/sources/03-adaptatif/topology_generator.py
- Contre-audit SOSC : https://github.com/Tagman45/Orbe/blob/main/archive/heritage-genesis-jarvix-sosc-20261214/audits/03-sosc/report.md
- Nexus (hote Android) : https://github.com/gat45/nexus-hexora/commit/88518e89536132e28bd30ae7ea6bf766560dfb60 ; https://github.com/gat45/nexus-hexora/issues/2
- Port optionnel HTP : https://github.com/Tagman45/Orbe/tree/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/ports/snapdragon-gen5/npu
- Orbe Body : https://github.com/Tagman45/Orbe/tree/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/ports/snapdragon-gen5/body

### Sources scientifiques et limites (DOC_CONFIRMED)

| Source et URL complete | Apport | Limite |
|---|---|---|
| Perez-Nieves et al. 2021 https://www.nature.com/articles/s41467-021-26022-3 | Heterogeneite des constantes temporelles : gains sur certaines taches temporelles | Pas universel ; heterogeneite parametrique, pas equivalence avec notre cortex |
| Liu et al. 2026 https://doi.org/10.1007/s11571-026-10578-1 ; https://pubmed.ncbi.nlm.nih.gov/42964533/ | NHSNN : LIF, Pinsky-Rinzel et leaky resonate-and-fire, ablations sur EEG, musique et texte | Ni nos equations ni notre probleme thermique ; resultats propres aux bancs publies |
| Advancing spatio-temporal processing through adaptation 2025 https://www.nature.com/articles/s41467-025-60878-z | Interet de l'adaptation et des dynamiques temporelles | Pas de preuve sur OP15 |
| Mihalas et Niebur 2009 https://pmc.ncbi.nlm.nih.gov/articles/PMC2954058/ | Modele lineaire generalise, regimes de decharge divers | Notre MN est inspire, pas le modele canonique ni un test de bursts |
| Izhikevich 2001 https://pubmed.ncbi.nlm.nih.gov/11665779/ | Resonance et sensibilite a la phase | Notre oscillateur a seuil est simplifie |
| Watts-Strogatz 1998 https://doi.org/10.1038/30918 | Compromis clustering / longueur de chemin | Notre anneau recable est dirige, pas la reproduction exacte du graphe non dirige |
| Community-aware sparse topology 2026 https://www.nature.com/articles/s41598-026-61058-9 | Effets des topologies modulaires dependants des jeux de donnees | Taches de classification, pas preuve de gain thermique ni energetique OP15 |
| Heterogeneite des seuils et calcul https://pubmed.ncbi.nlm.nih.gov/38198531/ | Effets distincts des populations excitatrices/inhibitrices | Modele theorique ; ne valide pas nos 80/20 |
| SpikingSSMs 2024 https://arxiv.org/abs/2408.14909 | Longues sequences et sparsity | Pas implemente dans v0.3 ; pas de gain HTP etabli |
| Bellec et al. 2020 https://doi.org/10.1038/s41467-020-17236-y | e-prop et traces d'eligibilite | Apprentissage local des poids a ajouter et comparer |
| Golden et al. 2022 https://doi.org/10.1371/journal.pcbi.1010628 | Rejeu hors ligne limitant l'oubli dans leurs taches | Ne prouve pas une consolidation Orbe |

Pistes a verifier lors des phases suivantes, pas des resultats de v0.3 : PLIF https://arxiv.org/abs/2007.05785 ; Pred-Control https://doi.org/10.1088/2634-4386/ae5554 ; plasticite a trois facteurs https://doi.org/10.3389/fncir.2015.00085 ; Flagser https://github.com/luetge/flagser ; NEST https://nest-simulator.readthedocs.io/en/v3.9/neurons/neuron_types.html . Les articles de notre revue precedente sont archives dans MemLLM : https://github.com/gat45/memellm/tree/7f14ccffbaf99008469cab5e6a16d1d46584224d/reports/orbe/2026-12-14-snn-alternatives . La revue reste ciblee, non exhaustive. Les sources sont distinctes de nos propres mesures.

## B. Prototype et contrat numerique

100 neurones, 25 de chaque famille dans le melange initial. Les fractions, constantes de temps et seuils sont des choix experimentaux, pas des constantes biologiques. 20 sources inhibitrices et 80 excitatrices. Graphe de base : 500 arcs diriges, 5 arcs sortants par neurone. Convention W[cible,source]. Projection des quatre observations analogiques B identique entre variantes pour une meme graine. Les entrees sont analogiques ; les communications recurrentes sont binaires. Calcul dense NumPy f64, poids geles : la sparsity du graphe ne prouve pas une execution sparse.

I(t) = W s(t-1) + B u(t). LIF : v <- decay*v + I. ALIF : seuil 1 + a, a <- .95*a puis ajout .2 au spike. MN simplifie : deux courants lineaires x <- .72*x + .24*s_precedent, y <- .96*y - .07*s_precedent ; ajouter x+y au potentiel. RF simplifie : rotation amortie de (v,x), facteur .91, angle .42 rad/pas, entree sur v. Les valeurs sont discretes sans calibration biologique. Le reset agit sur v, les etats internes continuent leur dynamique. Refractaire : deux pas complets apres le spike. Le signal de lecture est une trace causale .9*trace + spike. Aucun couplage instantane ni lecture d'etats futurs. Readout ridge sur les observations presentes et les traces. Seul le readout apprend ; ALIF a un seuil adaptatif, mais aucun apprentissage autonome de la topologie ni auto-calibration des hyperparametres.

### topology.py (module separe, original conserve)

- Random fixed outdegree (pas Erdos-Renyi), ring dirige, small_world dirige (p=.2), modular (1 arc inter-type par source), within (0 arc inter-type).
- Reconfiguration initiale seulement. Chaque variante de topologie conserve 500 arcs, le degre sortant et le multiensemble exact des poids signes de chaque source. Elle ne conserve pas le degre entrant : c'est une limite du controle. Aucune auto-connexion ni doublon. Le masque et les signes sont preserves. p=0 reproduit l'anneau.
- Les types sont alternes par identifiant, pas des regions spatiales biologiques. Les graphes 'within' sont bloques par type, les autres peuvent coupler des types. La suppression pure des arcs (mixed_no_cross) reduit le budget ; mixed_within est le controle a budget egal. mixed_no_recurrence est l'ablation de toute recurrence.
- Densite = E/[N(N-1)] ; K = (E/N)/sqrt(N). K=.5 n'est pas un indice de criticite. Mesurer la fraction de paires atteignables avec le chemin moyen des seules paires atteignables. Clustering sur projection non dirigee, defini explicitement ; pas une mesure de simplices, d'homologie, de conscience ni de small-worldness normalisee.
- Prochaines experiences : delais (anneau d'evenements), CSR sortant et index entrant, permutation des identites, nulls preserves en degres entrants/sortants et types E/I, recablage transactionnel sous budget. Separateur topologie structurelle / graphe fonctionnel. Pas de cible 11D imposee et pas de confusion avec les 11 faces 3D.

## C. Banc de mesure et resultats

Reproduire : Python 3.13.5, NumPy 2.3.5, x86_64 Linux. `python -m pip install -r requirements.txt` puis `python prototype.py --test` et `python prototype.py --output results_replay.json`. Le prototype n'a besoin que de NumPy. Le temps global hote est indicatif, non comparable a un temps par pas embarque.

Prevision de delta de temperature normalise, a 12 pas, sous hypothese d'action et d'ambiance constantes. Le systeme simule contient une chaleur latente et une temperature. Entrees : temperature, charge demandee, pression memoire simulee, ambiance. Aucun etat latent accessible au readout. 6 episodes d'apprentissage (100..105), 2 de validation (200..201), 3 test ID (300..302), 3 test OOD (400..402), chacun 320 pas avec 32 pas de washout. OOD : ambiance, refroidissement et cadence de charge modifies. Cinq graines reseau fixes 11,23,37,51,79 ; memes episodes dans tous les bras. Les graines ne sont pas cinq jeux de donnees independants. Regularisation ridge choisie seulement sur validation (.1, 1, 10). Baseline classique avec 6 retards (1,2,4,8,16,32). Les etats et poids caches du reservoir ne sont pas ajustes sur le test. Le banc a deja ete consulte avant l'extension des variantes : les resultats sont exploratoires, pas une evaluation finale pre-enregistree. Nouveaux episodes reserves obligatoires avant optimisation du melange.

REPRODUCED : 2062 assertions, 18 variantes, 90 evaluations. v0.1 : 1036 assertions ; v0.2 : 1556 ; v0.3 : 2062. Les 15 variantes v0.2 ont exactement les memes moyennes et ecarts-types en v0.3. Les sources, journaux et donnees v1/v2 sont conserves.

| Variante | MAE ID | MAE OOD | SD OOD (graines reseau) |
|---|---:|---:|---:|
| persistence | 0.032061 | 0.045374 | 0.000000 |
| linear | 0.011322 | 0.048444 | 0.000000 |
| lagged_linear | 0.002485 | 0.031153 | 0.000000 |
| lif_fast | 0.004857 | 0.076775 | 0.004027 |
| lif_mid | 0.003281 | 0.079079 | 0.002928 |
| lif_slow | 0.004576 | 0.077983 | 0.003848 |
| lif_multi_tau | 0.003199 | 0.081651 | 0.003218 |
| alif | 0.004640 | 0.069125 | 0.002890 |
| mixed | 0.004278 | 0.069653 | 0.004304 |
| mixed_no_cross | 0.004300 | 0.069565 | 0.003864 |
| mixed_no_recurrence | 0.004306 | 0.069089 | 0.003737 |
| mn | 0.005166 | 0.060416 | 0.002677 |
| rf | 0.010035 | 0.058370 | 0.006807 |
| lif_matched_tau | 0.003374 | 0.078958 | 0.001854 |
| mixed_within | 0.004354 | 0.069144 | 0.002813 |
| mixed_ring | 0.004367 | 0.072825 | 0.005730 |
| mixed_small_world | 0.004253 | 0.072519 | 0.004537 |
| mixed_modular | 0.004258 | 0.069296 | 0.003595 |

Toutes les erreurs sont sans unite physique : pas des degres Celsius. Plus bas = meilleur.

| Topologie mixte (graine 11) | Arcs inter-types | Atteignabilite | Chemin moyen conditionnel | Clustering projection |
|---|---:|---:|---:|---:|
| mixed | 386 | 1.0000 | 2.9072 | 0.0858 |
| mixed_within | 0 | 0.2424 | 2.0433 | 0.3467 |
| mixed_ring | 500 | 1.0000 | 10.4040 | 0.6000 |
| mixed_small_world | 480 | 1.0000 | 3.4869 | 0.3486 |
| mixed_modular | 100 | 1.0000 | 3.1413 | 0.1837 |

Le melange a une MAE 1.72 fois plus haute ID et 2.24 fois plus haute OOD que la meilleure reference classique. Le meilleur SNN ID est LIF multi-tau ; le meilleur SNN OOD est RF seul. Le melange avec et sans interconnexions a budget egal est proche, et sans recurrence est proche aussi. Aucun avantage de couplage ne ressort de ce banc. Ne pas selectionner une topologie sur ces seuls ecarts, qui ne sont pas des tests statistiques.

## D. Plan par portes de validation (CPU d'abord, aucune dependance NPU)

| Etape | Travail | Acceptation / arret |
|---|---|---|
| P0, livre v0.3 | Moteur Python, topology.py, 4 familles, comparaisons et archives v1/v2 | Tests d'invariants ; nouveaux types de topologie a budget egal ; resultats negatifs conserves |
| P1, reference | Reproduire sur ARM64/PC ; separer classe de neurone, etat et synapses ; ALIF-Q10 actuel comme controle distinct | Trajectoires reference, seuils, refractory, Dale, quantification et pas temporel explicites ; ne pas assimiler f64 a Q10 |
| P2, cognition minimale | Taches retardees, detection de motifs et de ruptures, prediction multi-horizon ; episodes reserves nouveaux | Comparer LIF/ALIF/MN/RF, PLIF et melanges, GRU/SSM lineaire, historique classique. Meme information disponible ; budget parametres/latence explicite. Rapport de robustesse et dispersion |
| P3, apprentissage | Readout adaptatif d'abord, e-prop ou STDP a trois facteurs ensuite ; proportions et constantes ajustees sur entrainement | Comparer poids geles et appris ; limiter saturation, violation du masque et surapprentissage ; refuser candidat degradant validation |
| P4, topologie | CSR/delais, modularite et petits mondes, controles de degres entrants/sortants, recablage par epochs | Conservation budget, signe et evenements en vol ; ablations a budget egal ; statistiques de structure sans affirmation de criticite |
| P5, criticite | Mesurer bursts, branching, avalanches, ISI/Fano, PSD, spectre et amplification non normale. Precurseurs de saturation etiquetes | Prediction prospective sur graines reservees, faux positifs, delai avant evenement, ablations. Pas de seuil rho=1.04 ou beta=2 impose comme preuve |
| P6, sommeil/memoire | Memoire episodique avec provenance, replay et consolidation A-B-A ; etat sauvegarde atomiquement | Comparer sans replay, replay et entrainement conjoint ; retour a l'etat anterieur si degradation ; mesurer oubli et cout |
| P7, modele corporel | Telemetrie reelle Android/Nexus en lecture seule ; temperature globale, RAM, charge, batterie, latence, disponibilite des moteurs | Horodatage, donnees manquantes explicites, predictions d'actions contre persistance/controle classique ; phase shadow avant actions |
| P8, decision | Controleur classique de securite + propositions SPYKORBE, actions limitees aux propres ressources d'Orbe et API OEM autorisees | Pas de faux succes, verification de l'effet, pause thermique independante, respect des permissions. AICore/AIUnit facultatifs ; aucune dependance a un service non qualifie |
| P9, rendu | Flux d'etats reel (spikes, potentiels, types, topologie, temps et origine), mapping explicite des 20 capacites vers onze faces | Preserver F0-F10 et les versions de rendu ; distinguer 420 points et neurones ; ne pas faire passer des spikes simules pour une mesure physique |
| P10, acceleration facultative | CPU natif sparse, GPU/WebGPU et HTP selon mesures ; NPU non obligatoire | Comparer meme dynamique, energie et latence bout en bout ; tracer execution physique ; conserver CPU fonctionnel meme si HTP indisponible |

### Architecture cible

`Orbe Body / observations -> encodage -> cortex recurrent heterogene -> traces + prediction -> proposition bornee -> Nexus / fonctions autorisees -> observation de l'effet`. Memoire et regulateur supervisent les transitions. Les actions privilegiees, le consentement et les limites physiques restent sous controle du systeme et de l'utilisateur. Aucune API OEM ne peut etre presumee accessible. Pas de shell arbitraire. AICore : https://developers.google.com/ml-kit/genai/ ; Android ADPF : https://developer.android.com/games/optimize/adpf/thermal ; HTP facultatif : https://github.com/gat45/ggml-hexagon-op15/tree/bccb4d8cf1a45c032fe3829086c3c0a40d95fc3e . L'apprentissage, le controle physique et les services OEM ne sont pas testes dans v0.3.

## E. Verdict, limites et prochaine decision

ACCEPTE pour la livraison du prototype et du plan documente, sous reserve de la verification des artefacts. A REVISER pour sa valeur cognitive et le raccord Orbe : aucune superiorite sur la prediction simulee actuelle. Les equations MN/RF sont des variantes simplifiees ; les resultats ne valident pas leurs modeles canoniques. Le readout classique est une partie du systeme, pas une decision purement neuronale. La topologie est dense en representation, la comparaison compute/energie/latence appareil manque. Les 18 bras sont des variantes, pas 18 familles neuronales. Ne pas annoncer 2062 tests independants. Aucun nouveau test Android, GPU, NPU, cognition generaliste, sommeil, STDP, recablage en ligne ou criticite. Les choix 100 neurones, 25/type et 5 arcs/sorties restent experimentaux. Conserver les versions precedentes ; ne pas optimiser sur les episodes de test deja vus. Les prochains tests doivent porter sur une nouvelle tache et de nouveaux episodes caches.
