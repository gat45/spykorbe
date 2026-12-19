# Audit Bluetooth Plus2 — version Claude, 16 décembre 2026

Copie de travail de `H:\memllm\muse-spyke-orbe` (sans `.git`), état local du 16/12 incluant les fichiers M4.5 non commités.
**Le dépôt d'origine n'a pas été modifié.** Aucun flash, aucun essai sur carte : tout ce qui suit est vérifié sur l'hôte seulement.

## Fichiers modifiés dans cette copie

| Fichier | Nature |
|---|---|
| `firmware/m5stick-plus2/bluetooth/plus2_hfp.c` | 3 corrections HFP (voir B1–B3) |
| `firmware/m5stick-plus2/bluetooth/headset.c` | 3 corrections A2DP/GAP (voir B4–B6) |
| `firmware/m5stick-plus2/bluetooth/test_hfp_state.c` | nouveau : rejoue la machine d'état HFP |
| `firmware/m5stick-plus2/bluetooth/host_stubs/` | nouveau : stubs ESP-IDF pour compiler sur PC |
| `firmware/m5stick-plus2/bluetooth/check_patch_chain.py` | nouveau : rejoue la chaîne M3-BT → M4.5 sans SDK |
| `firmware/m5stick-plus2/bluetooth/generated-M4.5-*` | sources M4.5 générées (original et corrigé) pour comparaison |

Toutes les chaînes d'ancrage des scripts `plus2_*.py` sont conservées : la chaîne complète s'applique toujours.

## Bugs trouvés et corrigés

### B1 — Reprise HFP impossible pendant un appel (issue #2, P0) — corrigé
`plus2_hfp_select()` refusait tout si `requested` était vrai. Après une perte ACL/SLC en plein appel, `plus2_route.py` rappelle `plus2_hfp_select(target)` à la reconnexion A2DP : l'appel était ignoré et le reste de l'appel restait muet.
Correctif : la sélection n'est refusée que si un lien est encore actif (`enabled || slc`). L'appel garde le silence tant que le casque n'est pas revenu (jamais le micro local), puis le SCO est redemandé automatiquement.

### B2 — Une coupure SCO brève tue tout le lien HFP — corrigé
Le délai de 8 s se mesurait depuis la **première** demande SCO. Une coupure audio à 10 s d'appel (SLC toujours connecté) déclenchait donc `plus2_hfp_cancel()` au tick suivant : fermeture du SLC et casque perdu pour le reste de l'appel.
Correctif : l'événement de perte SCO (`sco_lost`) déclenche une nouvelle demande SCO, au plus 3 fois par appel, avec remise à zéro du délai. Au-delà, la garde de 8 s s'applique comme avant.

### B3 — `capture` reste vrai après perte du SLC — corrigé
Sur `ESP_HF_CONNECTION_STATE_DISCONNECTED`, `capture` et la demande de reprise SCO n'étaient pas remis à zéro. Ils le sont maintenant.

### B4 — Un échec d'authentification d'un autre appareil annulait la session — corrigé
`AUTH` ne portait pas l'adresse. N'importe quel appareil échouant au SSP appelait `cancel()` sur le casque sélectionné. Le filtre est désormais : `selected` et adresse = `target`.

### B5 — Déconnexion ou suspension A2DP d'un autre pair coupait le flux — corrigé
Dans le callback A2DP, `headset_stop()` partait sans vérifier l'adresse. `AUDIO` n'avait pas d'adresse non plus dans `handle()`. Les deux sont maintenant filtrés sur `target`.

### B6 — Échec d'initialisation radio silencieux et définitif — corrigé
Si un `TRY()` échouait, la tâche se supprimait mais `starting` restait vrai. Chaque commande répondait ensuite « not ready », sans fin. Un drapeau `radio_failed` affiche maintenant clairement « Bluetooth start failed, restart the device ».

## Problèmes trouvés, non corrigés dans le code (décision à prendre)

### P1 — Issue #3 iPhone/GATT : ce n'est pas une régression du code HFP
- `plus2_headset.py` (M3-BT, donc aussi M4-HFP à M4.5) force `CONFIG_BT_BLE_ENABLED=n` et `BTDM_CTRL_MODE_BR_EDR_ONLY`. Il remplace aussi toutes les fonctions `muse_ble_*` / `ble_server_*` par des stubs qui renvoient « off ». **Avec un firmware HFP, l'iPhone ne peut ni voir ni connecter Muse en BLE. C'est voulu par ce profil.**
- L'image réellement installée (`M5-Muse-Plus2-test-20261215/muse-gadget.bin`) contient NimBLE (`ble_gap`, `connect failed status`). Elle ne contient pas `orbe_hfp`, `headset`, ni `orb_ble retry after release`. C'est donc un profil BLE **sans** le correctif EAGAIN du commit 25c0f45.
- Dans `prepare.sh`, `plus2_adv.py` n'est appliqué que pour `M2.1`. M2 et toute la chaîne M3+ ne l'ont pas (M3+ n'a de toute façon plus de BLE).
- Recommandation : pour tester l'issue #3, flasher **M2.1**, qui est le seul profil BLE avec le correctif. Il faut aussi documenter que HFP et l'appairage iPhone s'excluent dans l'architecture actuelle.
- Les coupures à environ 300 ms `reason=531` (HCI 0x13, fermeture par l'iPhone) relevées dans `DIAGNOSTIC-IOS.md` restent inexpliquées. Une hypothèse est à vérifier sur carte : un cache GATT iOS périmé après un changement de profil à la même adresse. Tester après « Oublier cet appareil » sur l'iPhone.

### P2 — Autres points relevés
- Un SLC initié par le casque lui-même est rejeté tant que Muse n'a pas fait la sélection (`!enabled`). C'est sûr, mais le casque ne peut pas se reconnecter seul au HFP. La reprise passe uniquement par A2DP (`restore_route`).
- Le délai de 20 s d'un `connect` A2DP appelle `cancel()`, ce qui efface aussi les essais de reconnexion restants.
- `plus2_hfp_read()` attend par boucles de `vTaskDelay(1)` (jusqu'à 25 ms) : c'est acceptable, mais la latence est à mesurer sur carte.

## Tests exécutés (hôte Windows, clang 23 / llvm-mingw, Python 3.14)

| Test | Original | Version Claude |
|---|---|---|
| `test_hfp_state.c` sur `plus2_hfp.c` de base | 5 échecs (B1, B2) | 0 échec, UBSan trap inclus |
| `test_hfp_state.c` sur `plus2_hfp.c` **généré M4.5** | 5 échecs | 0 échec |
| `check_patch_chain.py` (7 scripts M3-BT → M4.5) | OK | OK |
| `test_recovery.py` sur `headset.c` généré M4.5 | OK | OK |

Commandes, depuis `firmware/m5stick-plus2/bluetooth` :

```powershell
python check_patch_chain.py ..
```
```powershell
cc -std=c11 -Wall -Wextra -Werror -Ihost_stubs -I. test_hfp_state.c -o test_hfp_state.exe; ./test_hfp_state.exe
```

## Limites
- Pas de build ESP-IDF : le SDK Muse épinglé n'est pas présent localement. Les fichiers du SDK sont simulés par `check_patch_chain.py`.
- `test_exclusive.py` n'a pas été rejoué : il a besoin du vrai fichier carte du SDK.
- Les correctifs B4–B6 ne sont couverts que par `test_recovery.py` et par relecture, pas par un test dédié.
- Rien n'est validé sur la carte : SCO réel, reprise radio, son Shokz et iPhone restent à tester avec ton accord et un plan de retour (sauvegarde `before.bin` disponible).
