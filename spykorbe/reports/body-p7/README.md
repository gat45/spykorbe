# P7.1 - adaptateur sensoriel Hexora, lecture seule

Date : 2026-12-14. Base SPYKORBE : 50c01956ad2aa2e297e9a3b3b8d31c8b49a31a2c.
Source publique Hexora : https://github.com/gat45/hexora/tree/e1341992f001712ed9f1cb934aadf047904e6dc5 .

## Contrat et limites

Le module importe des fichiers deja captures. Aucun ADB, root, subprocess, changement de frequence, activation de tracepoint ou banc de charge. La porte Hexora reste externe. Son verdict est une observation, jamais une autorisation. La sortie v3 utilise le suffixe C pour des millidegres ; les zeros des temperatures sont traites comme manquants. Le minimum des plafonds CPU en MHz n'est ni la frequence reelle ni le plafond de chaque coeur. Le statut inconnu reste nul. La presence des tracepoints ne signifie pas une mesure de debit ou d'occupation HTP. `freq_probe.sh` modifie des plafonds, `load_probe.sh` genere de la charge : exclus de la collecte passive. `thermal_probe.sh` et `probe_ram_facts.sh` donnent des observations auxiliaires ; leurs sorties ne sont pas fusionnees automatiquement.

## Utilisation

Depuis la racine du depot, Python avec NumPy installe. Utiliser des fichiers UTF-8. Les temps doivent etre ceux des captures en millisecondes, dans une meme horloge ; ne pas substituer la date d'import. L'identite appareil doit etre stable et non secrete.

```powershell
python -m spykorbe.body.telemetry gate gate.txt --observed-ms 1000 --device demo
python -m spykorbe.body.telemetry aux ram ram.txt --observed-ms 1000 --device demo
python -m spykorbe.body.telemetry aux thermal thermal.txt --observed-ms 1000 --device demo
python -m spykorbe.body.telemetry report tracepoints tracepoints_probe_20261214.json
python -m spykorbe.body.telemetry replay samples.jsonl --cadence-ms 1000 --tolerance-ms 100 --memory-scale-mib 16384
```

Les valeurs temporelles et la cadence ci-dessus sont des exemples, pas des captures reelles. `samples.jsonl` doit contenir une sortie `gate` JSON par ligne, dans l'ordre des captures. Les quatre nouveaux canaux sont CPU, NPU, GPU (temperature / 100) et MemAvailable / echelle explicite. L'echelle memoire est un parametre, pas une mesure de RAM totale. Aucun readout synthetique de v0.4 n'est reemploye. Un nouvel etat de cortex est cree ; les trous temporels et les canaux manquants provoquent une reinitialisation. La sortie fournit le nombre reel de spikes simules et la trace moyenne, sans prediction ni action. Le refus de la porte peut etre observe en lecture seule. La collecte physique, le raccordement Nexus/Orbe et l'apprentissage prospectif restent ouverts.

## Rapports reconnus

Les six signatures de donnees ont ete relues sur GitHub au commit source ci-dessus. Ce controle porte sur leur structure, pas sur la reproductibilite physique des rapports.

| Entree CLI | Fichier Hexora | Categorie |
|---|---|---|
| tracepoints | evidence/perf/tracepoints_probe_20261214.json | capacites, pas un echantillon |
| ufs_capacity | evidence/perf/ufs_capacity_20261213.json | banc historique |
| storage_oracle | evidence/perf/storage_oracle_20261213.json | analyse hors ligne |
| storage_oracle_audit | evidence/perf/storage_oracle_audit_20261213.json | audit hors ligne |
| extended_map | evidence/perf/extended_map_v81_20261213.json | analyse de code |
| cache_replay | evidence/perf/cache_replay_24_48_20261214.json | rejeu hors ligne |

Belady et statique choisi sur la trace entiere ne sont pas des politiques causales deployables. Les mesures UFS ne constituent pas une observation actuelle. Les rapports sans date explicite gardent une date inconnue.

## Validation

`OPENBLAS_NUM_THREADS=1 python -m unittest spykorbe.tests.test_body spykorbe.tests.test_v04 -v` : 15 groupes reussis, dont 10 nouveaux. Python 3.13.5, NumPy 2.3.5, CPU x86_64. Le code core et les tests v0.4 correspondent aux blobs distants ; prototype et topology locaux sont des transcriptions historiques, pas des clones exacts. Le journal de test est joint. Les fixtures sensoriels sont synthetiques ; aucune nouvelle mesure Android. Les signatures des six rapports ont ete verifiees separement dans leur JSON distant.

Prochaine porte : collecter une sequence autorisee, mesurer la cadence et la fraicheur, comparer les predictions a persistance et a un historique classique. Ne pas lancer les harnais UFS/ABBA ou les sondes actives automatiquement.
