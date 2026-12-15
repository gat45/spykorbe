# SPYKORBE v0.3 — prototype hybride (2026-12-14)

Statut : ASSISTANT_SUMMARY et REPRODUCED pour les mesures CPU consignées. Sujet Orbe : https://github.com/Tagman45/Orbe/commit/7ce961cf24bc588d22b61f98f5bea8dab123f3fd . Nom de travail SPYKORBE ; cortex neuronal hybride, prédictif et adaptatif, orienté corps. L'autorégulation est une cible, non une fonction validée. NPU explicitement facultatif selon l'utilisateur. Aucun changement dans les dépôts Orbe ou Nexus pour cette livraison.

## Prototype livré localement
SPYKORBE_v0.3.zip : 17 fichiers, 41014 octets. Rapport complet report.md, prototype.py, topology.py, requirements.txt, results.json, test.log, README, scope/manifest/validation, essais v1/v2 conservés. Le code et le ZIP sont livrés dans la conversation ; cette archive Git contient la synthèse et les empreintes, pas les octets du ZIP ni des sources locales. Ne pas prétendre avoir sauvegardé intégralement le code sur Git.

100 neurones, 25 LIF, 25 ALIF, 25 MN-inspirés, 25 résonateurs à seuil simplifiés. 500 arcs dirigés, 80 sources excitatrices et 20 inhibitrices. W[cible,source]. Réseau récurrent synchrone utilisant les spikes du pas précédent. Refractaire 2 pas complets, poids gelés, traces de spikes, readout ridge appris. Aucun entraînement des poids récurrents, STDP, sommeil ou réglage automatique des proportions. CPU NumPy float64 ; représentation dense malgré graphe parcimonieux. Pas de calibration biologique, pas de modèle canonique MN/RF, pas de parité ALIF-Q10 établie.

topology.py : graphe aléatoire à degré sortant fixé, anneau dirigé, small_world dirigé, modular (1 arc inter-type/source), within (0 arc inter-type). Conservation de 500 arcs, degré sortant 5 et multiensemble exact des poids signés par source, pas de garantie de degré entrant. Pas de boucle ni doublon. p=0 reproduit anneau. Mesures : densité hors diagonale, K=degré/sqrt(N), atteignabilité dirigée, chemin moyen conditionnel, clustering projection non dirigée. K=.5 n'est pas une preuve de criticité. Les versions historiques restent intactes. Sources topologiques :
https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/archive/heritage-genesis-jarvix-sosc-20261214/sources/03-adaptatif/topology_generator.py
https://github.com/Tagman45/Orbe/blob/main/archive/heritage-genesis-jarvix-sosc-20261214/audits/03-sosc/report.md

## Mesures
REPRODUCED : 2062 assertions hôte, 18 variantes, 90 évaluations (5 graines réseau, mêmes épisodes). v1=1036, v2=1556 assertions. Les 15 variantes précédentes ont exactement les mêmes moyennes et écarts-types après extraction topology.py. Linux x86_64, Python 3.13.5, NumPy 2.3.5. Le système est synthétique : température normalisée à 12 pas, action et ambiance constantes pendant l'horizon. 6 épisodes entraînement, 2 validation, 3 test ID, 3 OOD. Les graines réseau ne sont pas cinq jeux de données indépendants. Résultats exploratoires, test déjà consulté avant ajout des variantes ; nouvelle évaluation scellée nécessaire.

| Variante | MAE ID | MAE OOD |
|---|---:|---:|
| Persistance | .032061 | .045374 |
| Linéaire | .011322 | .048444 |
| Linéaire avec retards | .002485 | .031153 |
| LIF multi-tau | .003199 | .081651 |
| ALIF | .004640 | .069125 |
| Mélange | .004278 | .069653 |
| MN seul | .005166 | .060416 |
| RF seul | .010035 | .058370 |
| Mélange sans récurrence | .004306 | .069089 |
| Mélange sans inter-types, 500 arcs | .004354 | .069144 |
| Mélange anneau | .004367 | .072825 |
| Mélange small-world | .004253 | .072519 |
| Mélange modulaire | .004258 | .069296 |

Le mélange perd face au meilleur prédicteur classique (1.72x MAE ID, 2.24x OOD environ). Aucun avantage du couplage n'apparaît. Le meilleur SNN ID est LIF multi-tau ; le meilleur SNN OOD est RF seul. Pas de test statistique conclusif. Graine 11 : within atteignabilité .2424 et 0 arcs inter-types ; random 1 et 386 ; modular 1 et 100 ; small_world 1 et 480 ; ring 1 et 500. Tous ces graphes ont 500 arcs. Ne pas confondre nombre d'assertions et tests indépendants.

## Sources et plan
- Hétérogénéité temporelle : https://www.nature.com/articles/s41467-021-26022-3
- NHSNN (LIF, PR, LRF) : https://doi.org/10.1007/s11571-026-10578-1
- Adaptation : https://www.nature.com/articles/s41467-025-60878-z
- MN : https://pmc.ncbi.nlm.nih.gov/articles/PMC2954058/
- RF : https://pubmed.ncbi.nlm.nih.gov/11665779/
- Small-world : https://doi.org/10.1038/30918
- Topologie communautaire : https://www.nature.com/articles/s41598-026-61058-9
- Hétérogénéité des seuils : https://pubmed.ncbi.nlm.nih.gov/38198531/
- Spiking SSM : https://arxiv.org/abs/2408.14909
- e-prop : https://doi.org/10.1038/s41467-020-17236-y
- Sommeil : https://doi.org/10.1371/journal.pcbi.1010628
- PLIF : https://arxiv.org/abs/2007.05785
- Pred-Control : https://doi.org/10.1088/2634-4386/ae5554
- Trois facteurs : https://doi.org/10.3389/fncir.2015.00085
- Flagser : https://github.com/luetge/flagser

Plan : référence CPU/ARM64 et ALIF-Q10 ; nouvelles tâches et épisodes réservés (retards, ruptures, rythmes, prédiction multi-horizon) avec baselines GRU/SSM et historique ; apprentissage readout puis e-prop/STDP ; topologies avec délais et CSR, budget, nulls degrés entrants/sortants ; régulation et mesures de saturation, branching, avalanches, PSD et non-normalité sans cible universelle ; replay A-B-A et rollback ; télémétrie Orbe Body en lecture seule puis phase shadow ; proposition d'action bornée et vérifiée par Nexus ; rendu des véritables états neuronaux ; accélération GPU/HTP facultative après mesure, sans bloquer CPU. Les seuils anciens SOSC et les gains Loihi/CUDA ne sont pas transférables. Conserver les 20 capacités et 11 faces existantes comme contrat versionné, pas comme preuve d'un nouveau modèle. AICore/AIUnit facultatifs et autorisés uniquement. Pas de contrôle OEM dans ce prototype. Référence Nexus : https://github.com/gat45/nexus-hexora/issues/2 .

## Contrôle
Validateur local completion exécuté : STRUCTURAL_CHECK_PASSED, 14 artefacts contrôlés, aucune exigence obligatoire ouverte pour le prototype et le plan, R5 Android/HTP facultative ouverte, C3 gain physique/cognitif non vérifié. ZIP testzip OK ; compilation py_compile OK ; self_tests 2062. Contrôle structurel ne prouve pas vérité scientifique. Pas de mesure appareil ni de rappel MemLLM testé. Verdict : livraison prototype ACCEPTÉE ; valeur cognitive et intégration Orbe À RÉVISER.
