# SPYKORBE — laboratoire synthétique générique, cycle 1 — 2026-12-14

Archive descriptive privée, hors rappel automatique. Aucun dépôt projet modifié. Aucun corpus externe ou fichier d'appareil utilisé. Expériences isolées, CPU x86_64. REPRODUCED pour cinq replays du retard, mesures observées pour le banc complet. OPEN pour le coordinateur et le SSM. Aucun gain applicatif revendiqué.

## Défaut, périmètre et plan

Absence d'une comparaison générique multi-horizon à séparation stricte des sessions. Le bilan P7.2 donnait déjà l'avantage à l'historique linéaire sur un protocole différent : https://github.com/gat45/memellm/blob/bb904fb72b945be78091e5a499b65c6b817375d8/reports/spykorbe/2026-12-14-body-p72/spykorbe/reports/body-p72/README.md. Pas de comparaison numérique directe avec P7.2.

Trois tâches synthétiques, sessions de 384 pas. Générateur NumPy default_rng(seed), u normal standard, bruit normal sigma 0.045, phase uniforme [0,2pi]. Oscillation : sin(0.12t+phase)+0.35sin(0.29t+0.6phase)+bruit. Retard : tanh(u[t-24])+0.25u[t-27]+bruit, entrée nulle avant disponibilité. Régime : fréquences tirées parmi 0.08/0.18/0.32 rad/pas, blocs de 48; sin(cumsum(freq)+phase)+0.25sin(0.07t)+bruit.
8 sessions train (graines 10..17), 3 validation (100..102), 5 test (300..304) par tâche. Graines réutilisées entre tâches, jamais entre partitions. Moyenne et sigma calculés sur train uniquement. Entrée [u,y], horizons 1/4/12, 48 pas de chauffe, 324 origines par session. Persistance et historique ridge 32 pas x 2. Réservoirs 64 neurones, trois graines (7,17,27); références déterministes une fois par tâche. Ridge alpha 0.01/0.1/1/10 choisi sur validation; GRU 30 époques Adam lr=0.01, gradient clip 1, meilleur epoch validation. Aucune sélection sur test. Seuil exploratoire de gain relatif 5% fixé avant exécution.

### Détails pour reprise expérimentale
Réservoir: entrée W_in ~ Normal(0,0.65), matrice 64x64 ~ Normal(0,1/sqrt(64)), rayon spectral normalisé à 0.9. Mêmes matrices à graine égale pour ESN, LIF, mixte. ESN v=0.65v+0.35tanh(xW_in+vW_rec). SNN : I=xW_in+sW_rec; v*=0.8 puis ajout I, seuil 1, reset par soustraction du seuil, clip v [-6,6], trace=0.8trace+0.2s. Mixte : 16 LIF, 16 seuil adaptatif a=0.96a+0.15s_precedent, 16 fuite lente 0.96, 16 résonateurs (v'=0.88v-0.32q+I, q'=0.32v+0.88q), répartis modulo 4. Les états sont remis à zéro entre sessions. Readout ridge à trois sorties sur trace ou état ESN; biais non régularisé. Ce sont des modèles discrets simplifiés, non des reproductions biologiques canoniques. Pas de STDP. Budget largeur égal mais FLOP et paramètres GRU non égalisés.

NRMSE : RMSE dans les unités normalisées par sigma de train, calcul groupé sur les 5 sessions, macro moyenne des horizons, tâches et graines de modèle. Prédiction ponctuelle, calibration probabiliste non applicable.

## Correction et preuves

Premier run interrompu par timeout. Relecture : np.roll pouvait injecter les trois derniers échantillons aux instants 24..26 dans le générateur du retard. Correction par décalage à remplissage nul. Dénominateur de latence ridge corrigé (N-K+1 sorties, pas N). Nouveau test 300..304; ancien test 200..204 exclu. Aucun hyperparamètre changé. Exécution par tâche avec checkpoints.

42 évaluations finalisées (36 ajustements stochastiques, 3 ridge, 3 persistances). 15 tests de causalité par perturbation du futur : ridge, ESN, deux SNN, GRU x 3 tâches. Partitions disjointes, indices cibles exacts, générateur déterministe. Replay retard, graine modèle 7, des cinq modèles appris : delta maximal NRMSE = 0 pour chacun. Le validateur ALS en mode archive a retourné STRUCTURAL_CHECK_PASSED, code 0, aucune erreur; archive distante encore OPEN avant publication et cortex OPEN. Le contrôle structurel ne prouve ni vérité scientifique ni indépendance des sources.

## Mesures

| Modèle | h1 | h4 | h12 | Macro | Oscillation | Retard | Régime | us/pas médian | Octets poids+état | Paramètres entraînés |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Persistance | 0.6186 | 0.9528 | 1.4872 | 1.0195 | 0.7110 | 1.4577 | 0.8899 | 1.65 | 24 | 0 |
| Ridge | 0.1452 | 0.2184 | 0.3983 | 0.2540 | 0.0631 | 0.2608 | 0.4380 | 2.53 | 2072 | 195 |
| GRU | 0.4052 | 0.5529 | 0.7934 | 0.5838 | 0.2875 | 0.9681 | 0.4959 | 78.21 | 53260 | 13251 |
| ESN | 0.4090 | 0.5203 | 0.6760 | 0.5351 | 0.1739 | 0.9858 | 0.4456 | 9.45 | 38424 | 195 |
| SNN-LIF | 0.6037 | 0.7634 | 0.8470 | 0.7380 | 0.4902 | 1.0182 | 0.7056 | 19.23 | 38424 | 195 |
| SNN-mix | 0.5662 | 0.7142 | 0.7778 | 0.6861 | 0.4161 | 0.9939 | 0.6482 | 63.86 | 38424 | 195 |

SNN-mix : réduction de NRMSE de 7.04% face à LIF, 27/27 cellules appariées meilleures (tâche x graine x horizon). Oscillation 15.13%, retard 2.38%, régime 8.14%. Retard sous le seuil de 5%. Les 27 cellules ne sont pas indépendantes. Ridge meilleur en macro sur chaque tâche; ESN meilleur que ridge à h12 pour le régime en moyenne. Mixte environ 3.32 fois plus lent que LIF dans l'implémentation Python/NumPy. Activité spike LIF 10.37..22.83%, mixte 12.42..21.45%; pas de silence global, aucune preuve de criticité ni stabilité longue.

Stockage nominal des tableaux inclut des états réservés inutilisés; ce n'est pas la RAM process. Peak RSS process max 336.5 MiB, inclut torch et modèles précédents; non attribuable individuellement. Latence médiane de 3 passes streaming mono-session, includes readout et boucle Python; aucune mesure sur appareil. Temps fit/eval cumulé 30.735 s, hors démarrage et replays. Python 3.13.5, NumPy 2.3.5, Torch 2.10.0+cpu. Pas de mesure énergie.

## Suite

Conserver ridge comme référence obligatoire. HYPOTHESIS : le retard 24..27 excède la mémoire utile des réservoirs et du GRU sous ce budget. Test discriminant : varier les retards, introduire une mémoire explicite ou un réservoir à phases/SSM, puis un coordinateur avec validation séparée et nouvelles sessions de test. Comparer à ridge et au meilleur expert isolé. Ne pas sélectionner sur les tests actuels. Mesurer stabilité par neurone et en séquence longue. Isoler l'effet des types et du couplage par ablation. Verdict global À RÉVISER : coordinateur et SSM non exécutés; résultat descriptif du banc disponible.

## Empreintes des preuves locales (SHA-256)

- scope.json: 306c06944334a3ea8b5ddcdabd0f5db661f3828a9fbcd5d7aa3b7bd462f62a52
- plan_initial.json: d26c1a2630ce04e222c28a011d7db6809460c4c090775dc5d986275d8a3494c4
- plan.json: 48d7854a2a151600a456e95b6bd99ab0e83925798d2d2bd8f93d6e77e69d8a33
- bench_initial.py: 3475fee426d7ab7e219ec02855b17f6d6c393d829759a141f812fe0fbdce6884
- bench.py: b086d8b29d73a81fc638f1bb2eae80f27c53cf234f4b34ae74a6e6c316815102
- run_task.py: 67dcc7cc8f961fb4d66e9d8a2a9d8d9ab708229d87c694d9697cbc72090b6a2f
- interrupted.log: 52ccaee27bf3c015a70231ee52d3665f7a235522ed1861133a50b90f94d84e65
- results.json: 19d29561b6e845b64ecdedf76c71ab18f16154edcd4e40f8536607349d1b06c7
- replay.json: 599cf629ba6becd9e08e52f8010aa7560873b86a62c1b71849fb94668924fc14

Les fichiers de preuve complets et le script sont dans l'archive locale de cette expérience; ce rapport privé est une synthèse, pas une copie de ces fichiers. Aucun rappel runtime testé.
