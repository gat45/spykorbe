# P7.2 - World Model corporel en mode observation

Base SPYKORBE: ae850f427df88a47f9f3bdaedb333d3948e01e78. Sources publiques: Hexora e1341992f001712ed9f1cb934aadf047904e6dc5 et Nexus 88518e89536132e28bd30ae7ea6bf766560dfb60. Aucun fichier existant ne doit changer. Aucun appel ADB reel, aucune commande active sur appareil.

## Contrat

Quatre mesures issues de P7.1: temperatures CPU/NPU/GPU (degC), MemAvailable (MiB). Pas d'action, pas de modele contrefactuel. Les horizons sont 1, 5 et 15 pas, donc 10, 50, 150 s a une cadence de 10 s. Les temperatures sont divisees par 100; la RAM utilise une echelle fixe explicite. Une mesure manquante ou un trou de cadence coupe le segment. Les horizons doivent respecter la tolerance temporelle, sans interpolation. L'historique contient 8 observations. Les poids ridge sont ajustes sur train, regularisation et choix du modele sur validation uniquement; le test n'intervient pas dans ce choix. Pas de division par un ecart type quasi nul. Les sessions doivent etre ordonnees, disjointes, de meme appareil. Le manifeste rejette les fichiers dupliques par SHA256. Un alias identique ne garantit pas a lui seul l'identite physique.

## Collecte passive (non validee sur appareil)

Le collecteur hote reutilise le script Hexora thermal_gate.sh v3 exact, avec controle du blob Git. Il n'exige pas root, n'active pas tracing, ne modifie aucun plafond ni n'exerce de charge artificielle. Il impose un appareil ADB explicite et un nombre borne de captures. Le script effectue plusieurs lectures sequentielles, donc un echantillon n'est pas atomique; conserver debut, fin et duree. Un refus de la porte reste une observation, jamais une autorisation. Les erreurs sont inscrites dans un fichier events.jsonl distinct; aucun remplacement par zero. Si le script local differe (y compris CRLF Windows), le collecteur refuse. Une nouvelle version exige relecture et test, pas un contournement du hash.

Depuis la racine SPYKORBE, avec NumPy et ADB disponibles. Exemple de pilote, a executer uniquement sur son appareil autorise:

```powershell
python -m spykorbe.body.capture_gate --gate 'E:\hexora\tools\thermal_gate.sh' --serial 'SERIAL_ADB' --device op15 --count 30 --interval-ms 10000 --timeout-ms 8000 --output pilot.jsonl
```

Choisir ensuite une cadence et une tolerance a partir du pilote avant de collecter les sessions finales. Ne pas utiliser le pilote pour le test final. Enregistrer plusieurs sessions distinctes pour train, validation et test; conserver les horodatages originaux et la meme echelle RAM. Ne pas inventer les timestamps des archives. Le fichier manifest.example.json illustre le format, a adapter aux captures. Le type observed_unverified signifie que la provenance physique est declaree et non certifiee par ce logiciel. Nexus devra exporter le meme contrat; aucun branchement Kotlin n'a encore ete realise.

```powershell
python -m spykorbe.cognition.body_world --manifest manifest.json --output body-model.json
$now = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
python -m spykorbe.cognition.body_world --forecast-model body-model.json --session recent.jsonl --as-of-ms $now --ttl-ms 15000 --output forecast.json
```

La prevision refuse une observation trop ancienne, future, incomplete ou d'un autre alias. Les valeurs hors contrat sont signalees, pas forcees dans les bornes. Aucun seuil de securite ni action ne depend de ces previsions. Le modele synthetique ne doit pas servir au telephone.

## Resultats reproductibles

```sh
OPENBLAS_NUM_THREADS=1 python -m unittest spykorbe.tests.test_capture_gate spykorbe.tests.test_body_world spykorbe.tests.test_body spykorbe.tests.test_v04 -v
OPENBLAS_NUM_THREADS=1 python -m spykorbe.cognition.body_world --demo --output results.json
```

Python 3.13.5, NumPy 2.3.5, x86_64 Linux. 25 groupes de tests locaux (10 nouveaux, 15 precedents). CLI manifeste + prevision testee sur fichiers synthetiques. Le core, telemetry et topology correspondent aux blobs distants; prototype historique local reste une transcription, donc la suite v0.4 n'est pas une validation sur clone complet. Le resultat demo a ete reproduit octet pour octet. SHA256 du JSON complet avec poids: 0ec06c8377933de4242da3f7be3b76903d09346a323d33b6fb2224f1fb8b1c9d. Les poids synthetiques ne sont pas publies; regenerables. summary.json conserve les erreurs par graine et horizon. Le corpus comprend six episodes synthetiques de 240 mesures (2 par split), avec 436 fenetres par split et par variante. Episodes de meme processus sinusoidal, pas des mesures appareil ni des jeux de donnees independants au sens statistique.

| Variante | MAE normalisee test | MAE CPU a 15 pas (degC simules) | MAE RAM a 15 pas (MiB simules) |
|---|---:|---:|---:|
| Persistance | 0.011191 | 2.449 | 478.544 |
| Historique lineaire | 0.003444 | 0.619 | 95.551 |
| SNN mixte | 0.008471 | 1.770 | 341.942 |
| Historique + SNN | 0.003599 | 0.626 | 99.490 |

SNN: moyenne de trois graines. Ajout SNN: MAE +4.475% par rapport a l'historique. Selection validation: historique. Le readout SNN seul recoit aussi les observations courantes; les budgets de parametres ne sont pas egalises. Les fenetres se recouvrent, les erreurs ne sont donc pas des repetitions independantes. Pas de preuve de superiorite SNN, ni d'anticipation d'incident physique. Pas de confiance probabiliste calibree.

## Sources reelles et suite

Deux sorties gate A2/A3 ont ete relues et leur conversion testee avec des timestamps de fixture, jamais comme observations datees d'apprentissage. La campagne ABBA est invalide pour comparer les gains; les frequences brutes par bras n'ont pas l'ensemble des canaux et timestamps requis. Aucun jeu de donnees complet de quatre canaux a cadence reguliere n'a ete identifie dans cet inventaire cible. Le depot Nexus ne contient pas de module de telemetrie explicite dans l'arbre observe; cela ne prouve pas l'absence de toute capacite de lecture ailleurs. P7.2: prototype logiciel et banc synthetique; collecte physique, export Nexus, prediction reelle et validation prospective restent ouverts. Le World Model ne controle pas les garde-fous.
