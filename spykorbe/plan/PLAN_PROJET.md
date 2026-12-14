# SPYKORBE — plan directeur v1.0

Date : 14 décembre 2026. Base : SPYKORBE v0.3. Ce plan précise les jalons du rapport existant ; il ne constitue pas une nouvelle validation du moteur.

## 1. Mission

Construire un cortex à spikes hybride, prédictif et adaptatif, capable de connaître son environnement matériel, de conserver des expériences et de proposer des décisions vérifiables. Orbe représente les états du cortex ; Nexus exécute les fonctions Android autorisées ; Hexora est un accélérateur facultatif. Le moteur fonctionne sans LLM, sans CUDA et sans NPU. Les fonctions OEM, AICore et AIUnit sont facultatives, conditionnées par leur disponibilité et leurs autorisations réelles.

## 2. État de départ et non-régression

- v0.3 : 100 neurones, quatre familles de 25 (LIF, ALIF, MN inspiré, résonateur simplifié), 500 arcs dirigés, 80 sources excitatrices et 20 inhibitrices. Poids récurrents gelés, lecture ridge entraînée. Calcul CPU NumPy float64 dense.
- `topology.py` est un module distinct : anneau dirigé, aléatoire à degré sortant fixé, small-world, modulaire et intra-type. Les topologies à budget égal conservent 500 arcs et les poids signés par source, mais pas les degrés entrants.
- Résultats historiques : 2062 assertions, 18 variantes, 90 évaluations. MAE ID/OOD du mélange : 0,004278/0,069653 ; prédicteur classique avec historique : 0,002485/0,031153. Unités normalisées, pas degrés Celsius. Aucun avantage du mélange ni du couplage n'est démontré. Les épisodes de test ont déjà été consultés : les prochains tests finaux utilisent des épisodes nouveaux et réservés.
- Les anciens moteurs, versions et journaux restent inchangés. Conserver les contrats Orbe (20 capacités, 11 faces dont F10=C20), sans assimiler les 420 points graphiques à des neurones. Ne pas importer les constantes historiques SOSC comme lois universelles.

## 3. Architecture logicielle proposée

```text
spykorbe/
  core/
    neurons.py       # LIF, ALIF, MN, RF ; interface commune
    state.py         # états, horloge, réfractaire, snapshots
    synapses.py      # propagation, signes, délais, CSR
    topology.py      # graphes, contraintes, métriques, recâblage
    engine.py        # intégration synchrone et bus causal
  learning/
    readout.py       # lecture adaptative et références
    plasticity.py    # e-prop / STDP à trois facteurs
    homeostasis.py   # régulation bornée et supervision SOSC
  cognition/
    encoding.py      # observations -> événements
    world_model.py   # prédictions action-conditionnées
    memory.py        # épisodes, provenance et états
    sleep.py         # rejeu, consolidation, retour arrière
    decision.py      # propositions, jamais autorisations
  body/
    telemetry.py     # données matérielles avec fraîcheur et origine
    capabilities.py  # fournisseurs et états réels
    policy.py        # budgets et contrôle indépendant
    nexus_bridge.py  # interface des actions autorisées
  backends/          # CPU de référence, ARM64, GPU/HTP optionnels
  telemetry/         # schéma des états réellement calculés
  tests/             # invariants, ablations, non-régression
  benchmarks/        # tâches, références, mesures, graines
  reports/           # preuves, limites, versions et décisions
```

Cette arborescence est une proposition, pas une liste de fichiers déjà créés. `topology.py` conserve son identité et ses tests. Le module de politique matérielle existant dans Orbe Body doit être réutilisé avec Nexus, pas dupliqué. Le bus consomme les spikes antérieurs ou les événements arrivés à échéance ; aucun couplage instantané. Le rendu ne modifie pas le réseau.

## 4. Feuille de route et portes de validation

| Phase | Livrable | Critère d'acceptation |
|---|---|---|
| P0 — livré | Référence v0.3 et topologies | Conserver les résultats négatifs et les versions v1/v2. |
| P1 — moteur | Séparation neurones/états/synapses, référence CPU et ARM64, adaptateur ALIF-Q10 | Rejouer les invariants et les trajectoires ; vérifier les différences f64/Q10, sauvegarde et reprise. |
| P2 — banc cognitif | Tâches de retard, rythme, rupture, mémoire, prédiction multi-horizon | Comparer les modèles à information et budgets comparables ; test final réservé ; publier erreurs, dispersion et latence. |
| P3 — apprentissage | Readout adaptatif, puis e-prop/STDP à trois facteurs, PLIF et mélanges | Comparer gelé/appris ; contraintes de masque, Dale, réfractaire, absence de fuite de données. |
| P4 — topologie | CSR et délais synaptiques, recâblage par epochs | Conservation du budget, des signes et des événements en vol ; contrôles degrés entrants/sortants, comparaison de graphes nuls. |
| P5 — régulation | Mesures de bursts, avalanches, branching, PSD, ISI/Fano et non-normalité | Prédiction prospective de saturation sur données réservées ; faux positifs, délai d'alerte, retour au régime sûr ; aucune cible critique universelle. |
| P6 — mémoire/sommeil | Mémoire épisodique atomique, replay et consolidation | Apprentissage A-B-A ; comparaison sans replay, avec replay et entraînement conjoint ; coût et oubli mesurés ; restauration si dégradation. |
| P7 — corps | Télémétrie Android/Nexus en lecture seule et prédicteur du corps réel | Horodatage, fraîcheur, données manquantes explicites ; prédictions confrontées à des observations physiques, en phase shadow. |
| P8 — décisions | Propositions du cortex et exécution autorisée via Nexus | Contrôleur déterministe indépendant, limites physiques, consentement, résultat relu ; aucune action non autorisée ; mode dégradé utilisable. |
| P9 — autoportrait | Flux des vrais états vers Orbe, cartographie des 20 capacités et des 11 faces | Versionner le contrat ; distinguer mesures, simulation et rendu ; pas d'activité inventée. |
| P10 — accélération | CPU sparse natif, GPU ou HTP facultatifs | Comparer même dynamique, latence bout en bout, mémoire et énergie ; confirmer l'exécution physique et la parité ; CPU reste disponible. |

## 5. Ordonnancement et versions proposées

- v0.4 : P1 et P2. Moteur modulaire, nouvelles tâches, tests reproductibles. Ne pas augmenter N avant la référence 100 neurones. Comparer 100/200/300 ensuite, à budget documenté.
- v0.5 : P3 et P4. Plasticité et topologie réellement adaptatives, uniquement si les invariants tiennent. Ne retenir un mélange que si les ablations justifient sa complexité.
- v0.6 : P5 et P6. Régulation, anticipation des saturations, mémoire et sommeil expérimental.
- v0.7 : P7 et P9 en lecture seule. Collecter dès v0.4 des traces Android autorisées si Nexus est compilable. Les tâches scientifiques ne dépendent pas de Nexus.
- v0.8 : P8. Contrôle borné, actions de l'application et adaptateurs IA disponibles. Une action proposée reste distincte d'une action exécutée et vérifiée.
- v1.0 : version utilisable. Cycle observation -> prédiction -> proposition -> action autorisée -> mesure -> mémoire. Le moteur doit être stable et les limites visibles. P10 ne bloque aucune version.

Versions et regroupement proposés, sans date de livraison ni promesse de gain. P7 peut commencer en parallèle de P1. P8 dépend des résultats de P7 et du contrôle indépendant ; il ne dépend pas d'une preuve de criticité ni d'AIUnit. Nexus issue #2 reste une dépendance d'intégration Android : https://github.com/gat45/nexus-hexora/issues/2 .

## 6. Protocole expérimental obligatoire

Comparer quatre catégories : références classiques (persistance, historique, GRU ou SSM), SNN homogènes, mélange à budget égal, ablations du couplage et de la plasticité. Maintenir les mêmes observations et épisodes pour chaque catégorie ; contrôler la capacité et le coût de calcul. Ajuster les paramètres uniquement sur apprentissage et validation. Réserver de nouvelles graines et scénarios pour le test final. Ne pas considérer plusieurs graines réseau comme plusieurs jeux de données indépendants.

Mesurer MAE multi-horizon, erreur hors distribution, stabilité, taux de spikes, mémoire, oubli, p95 de latence, consommation et qualité des décisions. Pour la régulation, comparer les dépassements, la récupération et les faux positifs à une politique classique. Pour les topologies, comparer aussi les degrés, les masques et les nulls structuraux. Pour le corps, comparer prédictions et mesures réelles ; la simulation ne constitue pas une mesure du téléphone.

Une variante perdante reste archivée et peut être écartée. Si une méthode classique gagne, la conserver comme contrôleur ou prédicteur de référence. Aucun gain du mélange, de STDP, de la criticité ou du NPU n'est présumé. Les seuils de décision et tolérances doivent être fixés avant les tests finaux. Les garde-fous matériels ne peuvent pas être modifiés par l'apprentissage.

## 7. Première livraison utile

SPYKORBE v0.4 : moteur modulaire exécutable sans accélérateur, `topology.py` conservé, comparaison des modèles homogènes et hybrides sur des tâches nouvelles, tests unitaires, résultats JSON, journal et rapport. Pas de contrôle du téléphone ni d'apprentissage autonome revendiqué à ce stade. En parallèle, préparer la collecte Android en lecture seule et corriger les blocages Nexus déjà signalés, sans dupliquer les outils OEM.

## 8. Références (reprises du rapport v0.3)

- Orbe : https://github.com/Tagman45/Orbe/tree/7ce961cf24bc588d22b61f98f5bea8dab123f3fd
- JARVIX v15 : https://github.com/Tagman45/Orbe/tree/main/archive/heritage-genesis-jarvix-sosc-20261214/sources/02-jarvix/v15
- Topologie historique : https://github.com/Tagman45/Orbe/blob/7ce961cf24bc588d22b61f98f5bea8dab123f3fd/archive/heritage-genesis-jarvix-sosc-20261214/sources/03-adaptatif/topology_generator.py
- SOSC audit : https://github.com/Tagman45/Orbe/blob/main/archive/heritage-genesis-jarvix-sosc-20261214/audits/03-sosc/report.md
- Hétérogénéité : https://www.nature.com/articles/s41467-021-26022-3
- SNN hétérogène : https://doi.org/10.1007/s11571-026-10578-1
- MN : https://pmc.ncbi.nlm.nih.gov/articles/PMC2954058/
- RF : https://pubmed.ncbi.nlm.nih.gov/11665779/
- PLIF : https://arxiv.org/abs/2007.05785
- Spiking SSM : https://arxiv.org/abs/2408.14909
- e-prop : https://doi.org/10.1038/s41467-020-17236-y
- Plasticité à trois facteurs : https://doi.org/10.3389/fncir.2015.00085
- Rejeu hors ligne : https://doi.org/10.1371/journal.pcbi.1010628
- Pred-Control : https://doi.org/10.1088/2634-4386/ae5554
- Small-world : https://doi.org/10.1038/30918
- Flagser : https://github.com/luetge/flagser
- Android ADPF : https://developer.android.com/games/optimize/adpf/thermal
- AICore : https://developers.google.com/ml-kit/genai/
- HTP optionnel : https://github.com/gat45/ggml-hexagon-op15/tree/bccb4d8cf1a45c032fe3829086c3c0a40d95fc3e
- Synthèse v0.3 : https://github.com/gat45/memellm/commit/74cd76f7460d7478e3f349fc74ce81ddbd526d86

Les références sont reprises du rapport source et non revérifiées dans cette tâche de planification. Aucun nouveau résultat expérimental. Plan accepté comme proposition ; développement et intégration à réviser jusqu'aux validations. Aucun moteur historique modifié.
