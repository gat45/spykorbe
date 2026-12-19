# RLS38 expérimental sur hôte

M4.1 conserve NLMS. La macro ORB_RLS38 vaut 0 par défaut. Compiler tous les utilisateurs du cortex avec la même valeur. Les 11 taux précédents et leurs 11 moyennes mobiles complètent les 16 entrées. Le mélange utilise des rapports normalisés élevés à la puissance 8. La covariance triangulaire de 741 flottants est partagée entre les quatre sorties de chaque population. L’oubli suit l’erreur maximale des quatre sorties. Ce choix diffère du prototype à quatre matrices.

Le cerveau passe de 7 296 à 14 192 octets. La sauvegarde RLS utilise une clé séparée brain38 et contient 620 octets dont 608 de poids. La covariance repart de 10 I après une coupure. Le test sous ASan et UBSan vérifie les prédictions et les poids durant 270 000 pas, avec factorisation de Cholesky de la matrice active tous les 500 pas et au dernier pas. Pic absolu des poids observé de 6,715. La régularisation diagonale de 0,00001 corrige un échec du premier essai sous entrée constante.

## Reproduction sous Linux depuis firmware/esp32s3

```sh
python3 validate.py > mesures.csv
gcc -O1 -g -DORB_RLS38=1 -fsanitize=address,undefined -fno-omit-frame-pointer stress-rls.c -lm -o /tmp/orb-stress
/tmp/orb-stress
gcc -O2 -DORB_RLS38=1 check-memory.c -lm -o /tmp/orb-check
/tmp/orb-check
```

[Mesures synthétiques](rls38.csv). La colonne seed désigne un groupe g de 8 à 23. Chaque groupe utilise les graines 3g à 3g+2, 2 048 pas par essai dont 64 pas de démarrage. Les sorties sont évaluées avant observation. Les populations fixes exécutent un seul réseau. La valeur pop=0 désigne la sélection adaptative. La colonne trials compte les pas de comparaison. Couverture de 100 % sur les 480 lignes. Les variations sont les moyennes des variations relatives appariées par groupe en mode adaptatif.

| Scénario | MSE NLMS | MSE RLS38 | Variation | Groupes améliorés |
|---|---:|---:|---:|---:|
| muse_proxy | 0,025351 | 0,022984 | −9,33 % | 16/16 |
| switch | 0,058422 | 0,056196 | −3,81 % | 16/16 |
| smooth | 0,0005984 | 0,0005511 | −7,89 % | 16/16 |
| noise | 0,086197 | 0,087735 | +1,78 % | 0/16 |
| repeat | 0,000001288 | 0,000001531 | +20,51 % | 2/16 |

Avec RLS38 sur muse_proxy, 100 cellules fixes réduisent la MSE de 0,30 % face à la sélection adaptative. Ces essais ne justifient pas une hausse permanente de population. Les scénarios delay7 et cycle du rapport externe ne sont pas inclus. Il reste à mesurer les traces réelles de Muse, le temps maximal par pas, la pile et la mémoire sous charge radio avant toute activation sur Plus2.
