# SPYKORBE — laboratoire synthétique générique, cycle 2 — 2026-12-15

Archive descriptive privée, hors rappel automatique. Aucun moteur ni dépôt de projet modifié. Uniquement des séries temporelles continues synthétiques générées localement. Aucun corpus externe ni appareil utilisé.

Cycle précédent : https://github.com/gat45/memellm/commit/22b892cda9fa707c12883d1da94b52ae14f63787 . Publication confirmée ; mesures antérieures rapportées et non rejouées.

## Protocole et résultats observés

Plan gelé avant exécution. Six tâches : oscillation, changement de régime, retards 8/24/48/96. Sessions de 512 pas, chauffe 128, horizons 1/4/12, 372 origines par session. Graines train 1110..1115, validation 1200..1202, test 1300..1304. Graines modèles 7/17/27. Standardisation train uniquement, régularisation ridge choisie sur validation. Critère : gain SSM à phases d'au moins 5% sur retards contre ESN, dégradation maximale 5% sur oscillation ou régime. Aucun choix sur test.

CPU Linux x86_64, Python 3.13.5, NumPy 2.3.5, BLAS un thread. 78 évaluations, 234/234 contrôles de causalité, reset/rejeu exact et sortie finie à 4096 pas. Sept groupes supplémentaires de vérification arithmétique et de couverture réussis. Temps cumulé trois lots 20,32 s, pic RSS processus 114692 KiB. Aucun ajustement post-test ; arrêt car critère satisfait.

| Modèle | h1 | h4 | h12 | Macro | Retards macro | µs/pas indicatifs | Octets nominaux |
|---|---:|---:|---:|---:|---:|---:|---:|
| Persistance | 1.0453 | 1.2178 | 1.4809 | 1.2480 | 1.4682 | n.c. | 32 |
| Ridge32 | 0.4558 | 0.5164 | 0.7288 | 0.5670 | 0.7259 | 5.42 | 2072 |
| Ridge128 | 0.2110 | 0.2473 | 0.4622 | 0.3069 | 0.3388 | 7.11 | 8216 |
| ESN64 | 0.6886 | 0.7593 | 0.8621 | 0.7700 | 1.0021 | 8.36 | 35864 |
| LIF64 | 0.8124 | 0.8903 | 0.9515 | 0.8847 | 1.0275 | 18.61 | 36888 |
| Mixte64 | 0.7863 | 0.8692 | 0.9168 | 0.8574 | 1.0173 | 41.79 | 37912 |
| SSM à phases64 | 0.5287 | 0.6510 | 0.7724 | 0.6507 | 0.8560 | 9.07 | 2456 |

NRMSE : moyenne par tâche, horizon et graine modèle, normalisation train. Gain SSM contre ESN sur retards 14,58%, oscillation 65,34%, régime 3,59%. Critère atteint. Ridge128 reste meilleur globalement. SNN mixte gain macro 3,08% contre LIF, plus lent. Activité LIF 11,76–23,33%, mixte 13,49–21,52%. Fraction maximale de neurones silencieux 4,69% et 3,13%.

Limites : le SSM à phases est classique. Pas de budgets de calcul égalisés ; le ridge128 a un historique plus large. Latences Python incluent diagnostic et sortie, persistance vectorisée non comparable. Mémoire nominale des états/poids utiles, pas RAM effective par modèle. Pas d'énergie ni calibration probabiliste : prévisions ponctuelles. Les fenêtres se recouvrent ; les cellules ne sont pas indépendantes. Les retards courts à horizon supérieur au retard comprennent des innovations futures imprévisibles. Le test fini ne démontre ni criticité ni stabilité asymptotique. Le GRU n'a pas été rejoué (cycle 1). Les deux cycles ne sont pas directement comparables.

## Preuves et suite

Empreintes SHA-256 des fichiers locaux (non transférés dans Git) :
- plan.json : 707849941d8d1ed384af404a918af8802e1b9ea532dc344f97c9dc2cf1379336
- bench.py : 8e33930d1559af4747c13a4332aeddb549c6ad51da427b427ff4882728d0f6ad
- summary.json : edee29ca92eb318d3cd760430657bb33a775df58e19e4e89c5eeffb4281f54d9
- verification.json : 8a88d487a55301dcb4d0228b9ba2dc814a63fdb9bf32f754d5428b17ec994d7a
- report.md (rapport local complet) : d1a6c4f2b75f55b4a4efc9e4c7b07450f46a2f106883ef67b7a0bbca15c30b2c

Validateur local : STRUCTURAL_CHECK_PASSED en mode archive avant publication, 8 artefacts contrôlés, archive distante et coordinateur encore ouverts à ce stade. Ne valide pas la vérité scientifique.

REPRODUCED : reset/rejeu exact et recalcul des scores dans ce banc. OPEN : coordinateur, ablations de topologie, égalisation des budgets, généralisation. Prochaine étape : comparer un coordinateur à une moyenne fixe et au meilleur expert isolé, sur nouvelles sessions synthétiques réservées. Aucun gain applicatif revendiqué ; rappel runtime non testé.
