# Validation de référence Orbe / SPYKORBE

Base : e9681ad009435962d0838b5ab8e772f8ef5eddbb. Les moteurs et HTML ne sont pas modifiés dans ce commit.
Ce workflow exécute les tests existants de compilation, contrats SNN, géométrie, recrutement, quantification, prédiction et interface. Chromium et WebKit sont séparés. Les tests GPU utilisent Chrome et SwiftShader selon les scripts existants. Python v8 et SPYKORBE sont distincts.

Les résultats sont nécessaires avant la fusion de cette branche. Un job en attente, ignoré ou en échec ne vaut pas validation. Aucune mesure sur téléphone, GPU physique, NPU ou Safari iOS n'est revendiquée. Un test WebKit Linux ne remplace pas Safari sur iPhone.

Commande locale sans navigateur : npm run check ; puis les scripts Node de tests. Installer les dépendances avant les tests navigateur. Les versions historiques sont conservées.
