# Plus2 · RAM, Orbe et réseau

## G, observation sans redémarrage

Quatre fenêtres de 128 prédictions sur une minute, carte en ligne. RAM interne libre 45 547 octets, minimum 34 788, bloc maximal 34 816. PSRAM libre 340 340 octets. Population sélectionnée 100, sans passage observé à 200. Le compteur ne mesure pas combien de neurones émettent une impulsion. Le modèle compare les populations sur les 32 derniers pas du cycle et grandit si la perte baisse de plus de 2 %.

Pour la durée de calcul, les erreurs quadratiques moyennes multipliées par 10¹² étaient 288862752, 285923680, 199039280 et 286880320. La référence qui répète la dernière valeur donnait 342201792, 341092448, 279619808 et 390667200. Pour les deux mémoires, la référence fait mieux sur ces quatre fenêtres. L’Orbe prédit les ressources, sans commander la connexion. Le modèle de prévision actualise ses poids en ligne. Ce test ne démontre ni une amélioration durable ni une compréhension des conversations.

## I, comparaison des cartes mémoire de l’éditeur de liens

Depuis H, déplacement de 2 880 octets de signal sonore et 2 560 octets d’historique des scans vers la PSRAM. La section .dram0.bss passe de 0x91c0 à 0x7c80, .ext_ram.bss de 0x1c5bc à 0x1dafc. Les tampons DMA restent inchangés. Cette répartition libère 5 440 octets internes au prix du même volume de PSRAM. Elle ne résout pas la réservation facultative des 480 000 octets de renvoi vocal. Vérifier scan, lecture audio et minimum de mémoire à l’exécution avant promotion.

## Partage de connexion

Le [SDK](https://github.com/facebookincubator/muse-gadget-sdk/blob/5e011153dca517d7f75ac530ab868f083f38880d/esp32/main/wifi_known.h) accepte huit réseaux connus. Activer le point d’accès du téléphone en 2,4 GHz. Sur iPhone, activer Autoriser d’autres utilisateurs et, si disponible, Maximiser la compatibilité. Garder l’écran du partage ouvert pendant la découverte. Ajouter ce réseau via la configuration Wi-Fi de Muse seulement quand une transition est acceptable. Ne pas utiliser la suppression des réseaux ou la remise à zéro. Un réseau choisi passe en tête de liste. Aucun identifiant ne doit être ajouté au dépôt.
