# SPYKORBE v0.4 — reprise expérimentale, 14 décembre 2026

Base 5188161cd218a565b4aabfc11972ad2577164145. Ajouts isolés : core, benchmarks, tests, rapports. Les fichiers existants, dont topology.py et Orbe, ne doivent pas changer.

## Reproduction
Depuis la racine :
```sh
python -m pip install -r spykorbe/requirements.txt
OPENBLAS_NUM_THREADS=1 python -m unittest spykorbe.tests.test_v04 -v
OPENBLAS_NUM_THREADS=1 python -m spykorbe.benchmarks.v04 --output v04-results.json
```
Le premier essai local du banc complet a expiré. Les quatre tâches ont ensuite été exécutées séparément via TASKS, puis agrégées. 196 évaluations, 55,9369 s cumulées ; Python 3.13.5, NumPy 2.3.5, Linux x86_64. Le JSON brut comprend les erreurs par épisode et horizon, les graines, le temps et les taux de spikes. SHA256 du JSON agrégé local : 0206ad59b651e60fd780bb70e6ebb52c48487c76ba6b1e58c0e8657128aefb65. Les durées varient à chaque reproduction. Le JSON brut n'est pas incorporé à ce commit ; les moyennes sont dans v04-summary.csv.

## Contrôles
5 groupes unittest réussis localement en 4,697 s. Parité sur 75 combinaisons (15 variantes, 5 graines), 160 pas chacune, sept états et spikes comparés exactement. Limite : la référence locale était une transcription du prototype et des fonctions de topologie lus sur GitHub, non un clone vérifié. Le test publié importe le prototype original présent dans le dépôt ; son exécution sur un clone reste à confirmer. Test Q10 contre oracle scalaire Python, pas contre Safari ou GPU. Restauration JSON, cas invalides, budgets 100/200/300, causalité des caractéristiques contrôlés. Aucun port ARM64 physique testé.

## Banc
4 tâches, 19 variantes, 3 graines SNN et 1 essai par référence classique. Épisodes disjoints par split, normalisation et ridge appris sur train, choix ridge sur validation. Moyennes ID/OOD (plus faible = mieux).
- retard : mixte 0.992604 / 0.586384 ; historique 0.000201 / 0.000117.
- rythme : mixte 0.242836 / 0.712869 ; meilleure référence ID historique 0.075208, OOD persistance 0.581043.
- rupture : mixte 0.324500 / 0.476282 ; référence zéro 0.143750 / 0.250000.
- thermique : mixte 0.002155 / 0.035405 ; historique 0.000844 / 0.009813.

Aucun gain du mélange sur les meilleures références. La référence zéro de rupture exploite le déséquilibre de classes ; ajouter précision, rappel et PR-AUC avant interprétation. SSM thermique OOD diverge (MAE 6307.55) ; hypothèse à contrôler : normalisation de caractéristiques quasi constantes sur train. Ne pas choisir une correction sur les épisodes de test observés. Les budgets de lecture et les latences ne sont pas strictement égalisés ; le p95 archivé porte sur six moyennes par épisode de calcul des caractéristiques, pas sur les pas individuels ni sur l'inférence complète. Aucun résultat de criticité, d'énergie, d'apprentissage synaptique ou de cognition réelle.

## Portes
P0 préservation : vérifier le diff distant. P1 moteur et restauration : localement démontrés sous les limites ci-dessus ; parité exacte du dépôt et ARM64/Q10 navigateur ouverts. P2 : banc exploratoire exécuté ; validation finale réservée, métriques de rupture et SSM corrigé ouverts. P3 à P10 restent ouverts. Priorité suivante : valider référence classique stable et tests réservés, puis readout adaptatif, délais et encodage temporel. Ne pas substituer cette expérience au plan directeur.
