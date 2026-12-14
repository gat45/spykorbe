# Validation de référence Orbe / SPYKORBE

Base : e9681ad009435962d0838b5ab8e772f8ef5eddbb. Les moteurs et HTML ne sont pas modifiés dans ce commit.
Ce workflow exécute les tests existants de compilation, contrats SNN, géométrie, recrutement, quantification, prédiction et interface. Chromium et WebKit sont séparés. Les tests GPU utilisent Chrome et SwiftShader selon les scripts existants. Python v8 et SPYKORBE sont distincts.

Les résultats sont nécessaires avant la fusion de cette branche. Un job en attente, ignoré ou en échec ne vaut pas validation. Aucune mesure sur téléphone, GPU physique, NPU ou Safari iOS n'est revendiquée. Un test WebKit Linux ne remplace pas Safari sur iPhone.

Commande locale sans navigateur : npm run check ; puis les scripts Node de tests. Installer les dépendances avant les tests navigateur. Les versions historiques sont conservées.

## Premier passage (run 49381714692)

https://github.com/gat45/spykorbe/actions/runs/49381714692

16 des 18 commandes Node réussies. Les deux échecs sont conservés dans le journal CI :
- `snn.test.cjs` sur la préversion : le test impose deux balises script ; la préversion possède deux scripts externes supplémentaires. Le test stable demeure inchangé.
- `orbe-ui-smoke.cjs` : le fichier déclare explicitement un contrat de rendu LEGACY. Son faux DOM ne possède pas contains() et ses assertions visent une ancienne géométrie à 44 faces triangulaires. Il reste dans le dépôt, hors porte de validation actuelle.

Les contrôles actifs de la préversion restent `orbe-eleven-faces.cjs` et le navigateur. Ajout d'une comparaison directe des deux runtimes CPU Q10 sur 20/100/300/5120 neurones, 96 pas et quatre formats ; le test échoue si les états diffèrent. Ajout d'un vrai test navigateur de la page stable en tailles ordinateur et mobile. Les tests GPU et Python du premier passage sont réussis. Aucun fichier moteur ou HTML modifié. Les nouveaux tests doivent être exécutés avant décision de fusion.
