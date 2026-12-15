# SPYKORBE — Reconstruction de mesures synthétiques manquantes — 2026-12-15

Archive privée descriptive, hors rappel automatique. Sujet : comparaison générique des modèles temporels dans SPYKORBE. Aucun dépôt projet, appareil, fichier binaire réel ou contenu protégé utilisé ou modifié. Ce rapport ne propose ni ne valide un procédé de déchiffrement.

## Expérience et provenance
- Date : 15 décembre 2026. Exécution locale dans l'environnement de calcul ChatGPT, CPU, NumPy 2.3.5.
- 12 sessions d'entraînement (882 mesures masquées), 8 sessions de test (588 mesures masquées), 400 pas/session, chauffe 32 pas.
- Températures synthétiques continues ; masquage indépendant avec probabilité 20 %, tolérance ±0,25 °C.
- Graines train 10–21, test 100–107, réservoirs 7/17/27. Références persistance et ridge à 16 pas, ESN et LIF à 32 états. Lecture linéaire régularisée, alpha 0,1. Pas de sélection sur test.
- Les résultats sont des moyennes par graine pour les réservoirs.

| Modèle | MAE (°C) | RMSE (°C) | Taux dans ±0,25 °C |
|---|---:|---:|---:|
| Ridge16 | 0,0876 | 0,1089 | 97,62 % |
| ESN32 | 0,0922 | 0,1171 | 96,20 % |
| LIF32 | 0,1034 | 0,1292 | 95,01 % |
| Persistance | 0,1164 | 0,1438 | 91,84 % |

## Tests et vérifications
REPRODUCED : rejeu indépendant le 15/12/2026 dans un répertoire temporaire, à partir des copies de plan.json et run.py, avec OPENBLAS_NUM_THREADS=1. Résultat JSON identique à l'original, écart maximum des scores 0,0 ; NumPy 2.3.5 dans les deux exécutions. 24/24 contrôles d'invariance des entrées aux valeurs masquées, partitions disjointes, rejeu interne déterministe. 882/588 mesures masquées confirmées.

OBSERVATION : ridge16 est meilleur sur ce banc ; le LIF améliore la persistance mais reste inférieur à l'ESN. Le taux de succès à une tolérance n'est pas une couverture de reconstruction exacte ni une probabilité calibrée.

## Emplacements et empreintes SHA-256 vérifiées
Les fichiers originaux sont dans le répertoire de calcul ChatGPT /mnt/data/sensor_gap_lab/ ; ce chemin ne désigne pas le PC de l'utilisateur. Empreintes relues le 15/12/2026.

| Fichier local | SHA-256 |
|---|---|
| /mnt/data/sensor_gap_lab/plan.json | 4e6d87f4843d7fbd321c429bb858180519f28ca61fa7d8df188e32980feaec71 |
| /mnt/data/sensor_gap_lab/scope.json | 4e6d50996fa947b5392f158743473be15529a7100991e975cefba6249cd2869e |
| /mnt/data/sensor_gap_lab/run.py | 90068c57a7388885c44f7bfda31904dacedb6675dde82180974fe8663c38f9dd |
| /mnt/data/sensor_gap_lab/results.json | 9d5d9b1f75e435611311b4ae8c4461b7f0790af8dc29d9c0c9745f8233af766c |
| /mnt/data/sensor_gap_lab/report.md | 858aaf3217ab3f56933e97217e86c79612b94837f42333acc69e059ef39a855a |

Seule cette synthèse est archivée ici ; la pérennité des fichiers de calcul locaux n'est pas garantie. Pas de commit source SPYKORBE pour cet essai autonome. Base MemLLM avant publication : bb3d0e21626e4a15364dc8415e33640daed19cd0 (main).

## Limites et verdict
Un seul générateur lisse ; aucune égalisation des budgets, calibration probabiliste ou mesure matérielle ESP32/Orange Pi. Pas de preuve sur les fichiers réels, les octets chiffrés, le cortex complet ni un avantage quantique. ACCEPTÉ pour la reproductibilité du banc synthétique ; À RÉVISER pour toute généralisation. Aucun rappel runtime testé. Conserver cette référence classique pour les futurs essais sur mesures non sensibles. Contrôle structurel ALS complet non exécuté pour cette synthèse.
