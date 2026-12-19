# MoE (Mixture of Experts) pour ORBE embarqué

Date : 17 decembre 2026

## 1. Principe
MoE remplace le FFN dense par N experts + un routeur. Chaque token n'active
que K experts (Top-K). Gain : plus de parametres pour le meme cout compute.

## 2. Etat de l'art (recherche 2026)
- **PFor-180M** : MoE (29 experts, Top-1) + PLE, W1.58A8, 44 Mo, 9 tok/s sur P4.
- **ButterflyMoE** (arXiv 2601.13563) : experts ternaires (1.58-bit) avec
  matrices Butterfly partagees (O(d log d) params par expert). Compression
  extreme pour devices contraints.
- **MoTE** (Mixture of Ternary Experts) : gain +4.3 % accuracy vs MoE-LLaVA
  avec la meme memoire (3.4 Go). Ternaire + sparse routing.
- **BitNet 1.58-bit** : poids ternaires {-1,0,1}, 8x compression, ideal pour
  embarque.

## 2b. MoE avec poids mutualises (recherche approfondie)

### Approches cles
- **DeRS** (arXiv 2503.01359) : decompose les experts en un poids de base
  partage + des deltas specifiques (low-rank). Reduit le stockage.
- **Meta Expert** (arXiv 2610.27598) : partage inter-couches — les experts
  de couches differentes partagent des poids similaires.
- **Shared experts** (DeepSeek-V2) : 2 experts toujours actifs (patterns communs)
  + 62 experts routes. Les shared experts capturent les patterns generaux.
- **MoEWeaver** (arXiv 2612.13719) : base + deltas low-rank, optimise pour
  les devices contraints (offloading).
- **ButterflyMoE** (arXiv 2601.13563) : base ternaire partagee (1.58-bit) +
  matrices Butterfly par expert (O(d log d) params).
- **Parameter-efficient MoE** (arXiv 2203.01104) : partage d'information
  entre experts.
- **FORGE** (arXiv 2610.16890) : generation procedurale de poids — regenere
  les poids experts a la volee depuis O(log^2 d) parametres par couche.
  Gigaoctets de poids approximes par quelques parametres. Ideal pour embarque.
- **DeaMoE** (arXiv 2608.14385) : experts groupes en departements pour le
  decodage efficace (reduction de la communication).
- **HobbyLM** (arXiv 2610.34582) : petit MoE entraine from scratch avec
  quelques centaines de dollars de GPU. Reference pour notre echelle.
- **Voyage-4** : MoE + espaces d'embedding partages pour scaler intelligemment.

### Principe de mutualisation
```
Expert_i = Base (partage) + Delta_i (specifique, low-rank)
```
- Base : un seul poids (ex. 96x48) stocke une fois.
- Delta_i : petite matrice (ex. 96x8 + 8x48) par expert.
- Gain : N experts pour le cout de 1 + N * (r*(in+out)) au lieu de N * (in*out).

### Pour notre Transformer (96->192 FFN)
- Dense : 96*192 = 18 432 params.
- MoE 4 experts (sans partage) : 4 * 96*48 = 18 432 params (meme taille).
- MoE avec base partagee (r=8) : 96*48 (base) + 4*(96*8 + 8*48) = 4 608 + 4*1 152 = 9 216 params (-50 %).
- MoE ternaire base (1.58-bit) : 9 216 * 1.58/8 = 1,8 Ko (vs 18,4 Ko FP32).

## 3. Application a ORBE

### 3.1 Option A : utiliser PFor-180M (deja disponible)
- 181 M params, 44 Mo sur SD card, 9 tok/s sur P4.
- Chat + agent (tool use), contexte 1024.
- Instable (12B tokens), anglais uniquement.
- **Rôle** : modèle principal si les ressources le permettent.

### 3.2 Option B : MoE ternaire sur notre Transformer
- Transformer 328 k p -> remplacer le FFN (96->192) par 4 experts (chacun 96->48)
  + routeur (96->4). Top-1 routing.
- Poids ternaires 1.58-bit (ButterflyMoE) : compression 8x.
- Taille : 328 k * 1.58/8 = ~65 Ko (vs 340 Ko Q8).
- **Gain** : 5x plus petit, meme architecture.
- **Risque** : qualité à valider, entraînement from scratch.

### 3.3 Option C : MoE pour le SNN (routage de contexte)
- Le SNN (200 cellules) route vers différents experts selon la phase Muse
  (repos, ecoute, parole, erreur).
- Chaque expert = sous-réseau spécialisé (LIF/ALIF/MN/RF).
- Gain : meilleure adaptation au contexte sans augmenter la taille.

## 4. Plan d'execution

1. **PC** : implémenter MoE ternaire sur le Transformer (4 experts, Top-1).
   Entraîner sur TinyStories 900, mesurer b/o et top-1.
2. **PC** : implémenter ButterflyMoE (matrices Butterfly partagées) + QAT.
3. **PC** : comparer avec le Transformer dense (1,74 b/o).
4. **Firmware** : porter le meilleur (MoE ternaire ou PFor) sur ESP32-P4.
5. **Firmware** : intégrer avec SNN + world model (lazy loading + prefetch).

## 5. Metriques de succes

- b/o <= 1,5 (actuel 1,74) avec MoE ternaire.
- Top-1 >= 35 %.
- Taille <= 100 Ko (vs 340 Ko).
- Latence decode < 200 ms/token.
- Gain cognitif prouve sur 3 sessions reservees.

## 6. Risques

- MoE ternaire from scratch : qualité inconnue, entraînement long.
- ButterflyMoE : architecture complexe, pas de code de référence simple.
- PFor : instable, anglais uniquement, 44 Mo SD card.
- Coexistence SNN + MoE + écran : à valider sur hardware.

## Sources
- PFor : https://github.com/cyfrit/p-for-llm
- ButterflyMoE : https://arxiv.org/html/2601.13563v2
- MoTE : https://arxiv.org/html/2506.14435v1
- BitNet 1.58-bit : https://www.emergentmind.com/topics/1-58-bit-bitnet
- HuggingFace MoE : https://huggingface.co/blog/moe