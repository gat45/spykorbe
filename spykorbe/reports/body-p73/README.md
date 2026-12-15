# P7.3 — qualification des captures corporelles

Date : 2026-12-15. Base : 23e666559818feb4203132fc3bc9a73838b9c37d. Le banc capture-qc ajouté depuis P7.2 est distinct et reste intact.

## Contrat et critères

`qualify.py` lit les deux exports de `capture_gate.py` : mesures JSONL et journal `.events.jsonl`. Aucun appel ADB ni action matérielle. Un événement réussi doit correspondre exactement à une mesure. Une panne ne devient jamais une mesure. Les refus thermiques sont conservés comme observations. Les mesures incomplètes et trous temporels coupent les fenêtres. Le module refuse les échecs masqués par la tolérance, les doublons, les sessions qui se chevauchent, les unités et métadonnées incompatibles.

Paramètres exploratoires, non calibrés sur le téléphone : 30 tentatives de pilote, 120 par session finale dans l'exemple, deux sessions chronologiques par partition, au moins 90 % de canaux complets et 90 % de départs à la cadence prévue. Le p95 de la durée des captures doit être au plus la moitié de la cadence. Au moins une fenêtre admissible pour le pilote, 60 par session finale. Ces seuils sont des critères de qualité expérimentaux, pas des limites de sécurité. Ils ne garantissent pas la suffisance statistique ni l'identité physique.

Les fenêtres utilisent les 8 observations historiques et les horizons 1, 5, 15 pas de P7.2. À 10 s de cadence, cela donne 10, 50, 150 s. Le calcul du nombre de fenêtres a été comparé au contrat du code source, pas à l'exécution de l'intégralité du moteur. Le pilote reste exclu des données d'apprentissage.

## Utilisation sur le PC autorisé

Placer `config.example.json` dans un dossier de données privé, le renommer `config.json`. Adapter l'échelle mémoire et la cadence d'après un pilote, avant les sessions finales. Ne pas publier les captures réelles. Utiliser uniquement le script Hexora v3 vérifié et un appareil ADB explicite. Les fichiers de destination doivent être nouveaux. Depuis la racine SPYKORBE :

```powershell
python -m spykorbe.body.capture_gate --gate 'E:\hexora\tools\thermal_gate.sh' --serial 'SERIAL_ADB' --device op15 --count 30 --interval-ms 10000 --timeout-ms 8000 --output E:\spykorbe-data\pilot.jsonl
python -m spykorbe.body.qualify E:\spykorbe-data\config.json --pilot-only --report E:\spykorbe-data\pilot-report.json
```

Si le pilote échoue, modifier le protocole et créer un nouveau pilote indépendant. Ne pas corriger les mesures. Si le pilote passe, figer le protocole, puis capturer successivement les six sessions avec `--count 120`, en utilisant les noms du fichier de configuration. Observer des charges ordinaires déjà autorisées; ne pas lancer de stress test automatique. Maintenir le même appareil et la même horloge hôte. Les mesures se font en lecture seule et ne sont pas atomiques.

```powershell
python -m spykorbe.body.qualify E:\spykorbe-data\config.json --report E:\spykorbe-data\quality.json --manifest E:\spykorbe-data\manifest.json
python -m spykorbe.cognition.body_world --manifest E:\spykorbe-data\manifest.json --output E:\spykorbe-data\body-model.json
```

Le deuxième appel ne doit être lancé qu'après qualification réussie. Comparer les `input_digests` du modèle aux `sample_sha256` du rapport, par partition et ordre. P7.2 ne verrouille pas les fichiers entre qualification et entraînement. Le rapport enregistre les hashes des deux exports et de la configuration. Les aliases ne prouvent pas l'identité physique. Une capture conforme n'est pas une prédiction validée.

## Preuves et limites

Python 3.13.5. `python -m unittest spykorbe.tests.test_qualify -v` : 12 tests locaux réussis. Le fichier `demo-summary.json` provient de fixtures synthétiques. Le cas négatif comporte un échec et un canal manquant; aucune donnée réelle. Le clone distant est inaccessible depuis le conteneur (DNS); les 25 tests historiques n'ont pas été rejoués. ADB absent. Aucun résultat de collecte physique, aucune exportation Nexus, aucune nouvelle mesure de performance du modèle. La porte P7.3 réelle et P7.4 restent ouvertes.
