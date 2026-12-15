# Nexus-Hexora — raccord Orbe Body (contre-lecture du 14 décembre 2026)

Statut : ASSISTANT_SUMMARY et CODE_CONFIRMED pour les éléments cités. Lecture seule des dépôts projet.
Base Nexus main : https://github.com/gat45/nexus-hexora/commit/88518e89536132e28bd30ae7ea6bf766560dfb60
Base Orbe Body : https://github.com/Tagman45/Orbe/commit/7ce961cf24bc588d22b61f98f5bea8dab123f3fd

- CapabilityRegistry.kt (blob 9d58ecabdda2eadb18decbeb58ad2f0e1250ac40) expose 19 outils et distingue diagnostic, ouverture UI et action métier. Mais aiCoreAvailability assimile tout statut hors UNAVAILABLE à Yes, et la branche else du registre est permissive.
- ToolRegistry.kt (blob 4ccbdc2aa4f970595e0bee39c61def28d379c0cb) expose les résultats structurés et les appels ML Kit existants. Certains diagnostics retournent Success pour une réponse textuelle qui peut décrire un refus. Le staging d'une action ne prouve pas sa réalisation. Distinguer proposition, exécution et résultat vérifié.
- EngineConfig.kt (blob 9cf020a074db99d4eb27be6cfae2a16fc2be1fb3) déclare NONE, OPENAI_COMPATIBLE et LOCAL_MEDIAPIPE. Pas de moteur Hexora HTP natif intégré dans ce registre.
- GenesisOrb.kt (blob 9c24d8ccd1742dee869e994a311e4b09186a6874) anime 420 points et 20 régions à partir de modes et de potentiels visuels. Aucun de ces points ne constitue une preuve de neurone SNN sur HTP.
- CI du commit : https://github.com/gat45/nexus-hexora/actions/runs/49367654788 ; job build 151931630576, échec setup-gradle, /usr/bin/gradle exit 1. Les étapes sdkmanager, assembleDebug, testDebugUnitTest et lintDebug sont ignorées. Aucune conclusion de compilation pour ce commit.

Architecture proposée : Nexus hôte Android et unique fournisseur des outils autorisés ; Orbe cortex SNN et politique de ressources ; Hexora runtime natif et preuves HTP ; interface Compose alimentée par télémétrie réelle. Conserver les protections et confirmations de l'hôte. Ne pas introduire de commande shell arbitraire ni de contournement des permissions OEM.
Prochaines portes : compiler Nexus, unifier les statuts de capacités, raccorder les résultats natifs sans dupliquer les clients, qualifier ALIF-Q10 sur HTP et injecter les états neuronaux mesurés dans le rendu. AIUnit fonctionnel reste OPEN.

Le rapport Body précédent est archivé dans ce dossier. Son SHA-256 local vérifié est fb6f9c1f5a112bcf6cbfe5b528fd7e4054158e5cf94d9e26b4128d39afbe4810. Le validateur local a été rejoué en mode archive : STRUCTURAL_CHECK_PASSED, exigences ouvertes R4, R5, R6. Il ne valide pas l'exécution physique.
Cette contre-lecture n'a modifié aucun dépôt projet ni exécuté de nouveau test Android. Aucun rappel runtime MemLLM testé.
