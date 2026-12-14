# SPYKORBE : contrat d’assemblage hors ligne

Ce banc autonome utilise des événements entièrement inventés. Aucun format de montre, octet de firmware, secret ni capture réelle n’est utilisé. Il ne teste ni chiffrement, ni authentification, ni un moteur installé.

## Résultat

- 12 cas déterministes : concaténation naïve 2/12, assemblage contrôlé 12/12.
- L’assemblage isolé par session réordonne les fragments par indice. Un doublon identique ne change pas le résultat, un doublon divergent bloque la validation.
- Sans début, ne pas inventer le contexte. Un trou ou l’absence de fin donne une capture partielle, pas une preuve d’échec du firmware.

## Rejouer

`node spykorbe/capture-qc/test-fixtures.cjs` imprime les observations. Le résultat archivé a été produit en exécutant le même JavaScript dans V8.

## Limites

Les sessions, les indices et la longueur attendue sont fournis par la fixture, pas estimés à partir d’octets. La suite est construite pour vérifier ces règles. Le 12/12 n’est ni une précision statistique, ni un gain sur la DW-H5600. Le contrôle naïf est une référence jouet, pas le code d’un émulateur existant. L’intégration réelle et la conservation des traces restent à vérifier séparément. Un SNN n’est pas nécessaire pour décider si ces métadonnées sont cohérentes.
