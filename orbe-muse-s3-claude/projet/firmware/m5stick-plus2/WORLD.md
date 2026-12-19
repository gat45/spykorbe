# L · Prévoir les besoins du Plus2 pendant l’utilisation de Muse

Le modèle suit la **phase observée** de Muse. Il apprend des transitions d’activité, sans interpréter les mots échangés. Le SNN et le prédicteur au pas suivant restent séparés de cette prévision à une seconde. L’étude [Multi-timescale nexting in a reinforcement learning robot](https://journals.sagepub.com/doi/10.1177/1059712313511648) motive le choix de plusieurs horizons. Le firmware utilise ici des fréquences de transition et des moyennes mobiles en ligne.

## Mesures

À chaque pose traitée par la tâche Orbe, la carte relève le mode de Muse, l’état de l’appel et du scan, la RAM interne libre, le plus grand bloc DMA interne, la PSRAM libre et son plus grand bloc. La durée porte sur le pas de l’Orbe et la préparation de son image neuronale. Elle inclut les interruptions et ne mesure pas la charge CPU de tout le M5.

La carte retient la prévision émise et mesure ensuite, jusqu’au premier échantillon à au moins une seconde, la plus forte baisse de chaque mémoire et la plus forte hausse du coût du calcul. Les cibles sont bornées par la fréquence d’échantillonnage. Les fenêtres se chevauchent. Un intervalle supérieur à 500 ms invalide toutes les prévisions en attente. Quand l’interface dort, l’apprentissage est suspendu.

Les 13 contextes sont démarrage, repos, écoute, réflexion, parole, erreur, arrêt, scan, transfert hors phase vocale, puis écoute, réflexion, parole et autre activité pendant un appel. Les numéros commencent à zéro. Le contexte à l’échéance alimente une matrice de transitions. Les moyennes de demande et le gain face à la référence sont mis à jour **après** évaluation. La référence conserve la mesure courante. À partir de huit observations, chaque indicateur peut utiliser la moyenne si elle réduit son erreur absolue passée. Les poids de mise à jour diminuent jusqu’à 1/32. Le masque `used` indique les indicateurs sélectionnés, bits 0 à 4 dans l’ordre RAM, bloc DMA, PSRAM, bloc PSRAM et durée.

## Effet sur le matériel

L’Orbe attend avant d’écrire ses paramètres en flash si Muse est occupé, si la prochaine phase la plus probable quitte le repos avec une majorité de votes ou si les blocs anticipés sont trop petits pour le checkpoint. Elle réessaie une seconde plus tard. Elle ne modifie ni le réseau ni le volume, ne démarre pas d’appel et ne provoque aucune croissance artificielle. Le passage 100 → 200 reste déterminé par la comparaison des pertes du cortex.

Le modèle occupe 2 176 octets de PSRAM. Seuls les 892 octets des statistiques agrégées et de leur contrôle d’intégrité vont dans la clé NVS `spykorbe/world1`, à côté de `brain1`. Une lecture invalide interdit les écritures dans cette clé. Le calendrier du cortex limite les écritures, au plus une fois toutes les quinze minutes après la première sauvegarde de la session.

## Vérification

`bash tests/host.sh` vérifie les empreintes des images et le modèle sur un scénario synthétique répétitif. Les 74 prévisions de phase exactes sur 81 contre 1 pour la référence vérifient le comportement sur ce scénario construit. Ces chiffres ne prédisent pas la précision en utilisation courante.

Sur le M5, au démarrage de L, les premières 128 prévisions ont produit une erreur absolue moyenne de 13 570 µs sur le temps de calcul contre 13 256 µs pour la référence. Ensuite sur trois fenêtres stables de 128 prévisions au repos, les erreurs étaient de 2 190, 1 973 et 2 044 µs contre 3 172, 2 267 et 2 592 µs. Les mesures de mémoire étaient quasi constantes au repos. Il faudra davantage de cycles de conversation pour conclure sur l’anticipation de la mémoire.

## Mesures de L

Le firmware a été relu après écriture, table de partitions identique. Démarrage avec Wi-Fi et appairage conservés, 100 cellules restaurées et premier enregistrement world1 réussi. Appel initialisé, DSP actif. Au repos après connexion, 56 707 octets de RAM interne, minimum 45 660, plus grand bloc 47 104, PSRAM 192 948. Le MP3 local a produit 58 752 échantillons à 16 kHz, décodés en 795 ms, avec des crêtes non nulles sur le chemin du buzzer. Ce contrôle ne teste pas le serveur vocal.

Les tonalités du test de I révèlent une réponse très irrégulière selon la fréquence. Le [schéma du Plus2](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/512/Sch_M5StickC_Plus2_v0.5.pdf) indique un transistor SS8050 pour le buzzer. Ce montage ne constitue pas une sortie casque. Le [montage ESPHome](https://community.home-assistant.io/t/m5stickc-plus-2-voice-assistant-micro-and-speaker-configuration-help/724796/2) déclare un DAC externe sur GPIO25. Éviter de brancher une oreillette directement sur GPIO2 ou à la place du buzzer.
