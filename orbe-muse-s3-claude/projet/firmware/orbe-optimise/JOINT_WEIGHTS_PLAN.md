# Optimisation conjointe et reutilisation predictive des poids

Objectif : reduire la RAM et les echanges (flash/PSRAM) en optimisant les
poids de tous les modeles ensemble et en les reutilisant de maniere
predictive selon la phase Muse.

## 1. Optimisation conjointe (tous les modeles)

### 1.1 Partage de poids (weight tying / sharing)
- **Embedding partage** : MLP (256x12), GRU (Vx16), Transformer (Vxd) partagent
  une projection commune (facteur 128 ou 64) via une matrice d'embedding unique
  projettee vers chaque modele. Gain : -30 a -50 % de parametres d'embedding.
- **Tete de sortie liee** : deja fait dans le Transformer (wte = lm_head).
  Etendre au GRU (Wo = E^T) et au MLP (V = E^T).
- **Couches partagees** : le Transformer reutilise la meme couche FFN pour
  plusieurs positions (weight sharing across layers) a la Albert.
- **Facteurs de rang** : decomposer W (d x d) en U (d x r) V (r x d), r=16-32.

### 1.2 Multi-tache (joint training)
- Un encodeur commun (Transformer leger) alimente : (a) prediction de token
  (LM), (b) prediction de ressource (world model), (c) classification
  d'intention (routeur). Trois tete, un encodeur.
- Perte combinee : L = L_lm + lambda1 L_world + lambda2 L_intent.
- Gain : un seul encodeur en RAM au lieu de trois modeles.

### 1.3 Quantification conjointe
- Calibrer les echelles sur l'ensemble des modeles (pas par modele) pour
  maximiser la reutilisation des noyaux INT4/INT8.
- QAT commun : simuler la quantification pour tous les modeles dans le
  forward, straight-through estimator partage.

## 2. Reutilisation predictive (economie RAM / echanges)

### 2.1 Cache predictif base sur le world model
- Le world model predit la phase Muse a horizon 1 s. Selon la phase :
  - repos : charger le Transformer (prefill possible) ;
  - ecoute/parole : garder seulement le GRU leger (decodage court) ;
  - transfert/scan : aucun modele de langage actif.
- Prefetch predictif : charger les poids depuis la flash (mmap) avant la
  demande, selon la phase predite. Evite les latences de chargement.

### 2.2 Chargement paresseux (lazy loading)
- Un seul modele en RAM a la fois (Transformer OR GRU OR MLP), swappes
  selon le besoin. Les autres restent en flash (mmap, non charges).
- Buffer unique de taille max (Transformer 340 Ko) reutilise pour tous.

### 2.3 Cache de poids (weight cache)
- Les poids les plus utilises (embedding, premiere couche) restent en
  PSRAM ; le reste en flash avec cache LRU de 64 Ko.
- Predictif : le world model indique quel modele sera utilise -> prefetch
  des poids correspondants.

### 2.4 Partage de buffers
- Un seul buffer d'activation de taille max (T x d) reutilise pour tous
  les modeles (pas d'allocation par modele).
- Pas d'allocation dans les callbacks audio.

## 3. Gains attendus

| Technique | Gain RAM | Gain echanges | Effort |
|---|---:|---:|---|
| Weight tying (emb = sortie) | -48 % (39 056 vs 75 920 p) | - | faible, mais b/t 6.22 vs 5.11 (a ameliorer) |
| Encodeur partage multi-tache | -40 a -60 % | - | moyen |
| Chargement paresseux (1 modele) | -60 a -70 % | +prefetch | moyen |
| Cache predictif (world model) | latence - | bande passante - | moyen |
| Facteurs de rang (r=16) | -50 % (matrices) | - | moyen |
| Pruning 30-50 % | -30 a -50 % | - | moyen |
| Quantification INT4 bloc | -50 % (vs INT8) | - | deja fait |
| **Total vise** | **< 200 Ko** (vs 410 Ko) | **latence < 200 ms/token** | - |

## 4. Plan d'execution

1. **Weight tying** : GRU (Wo = E^T), MLP (V = E^T) — PC, 1 jour.
2. **Encodeur partage multi-tache** : Transformer leger + 3 tetes — PC, 2 jours.
3. **Facteurs de rang** : decomposer Wq/Wk/Wv/Wo — PC, 1 jour.
4. **Chargement paresseux + cache predictif** : firmware, 1 semaine.
5. **Pruning structurel** : masques + fine-tune — PC, 2 jours.
6. **QAT commun** : simuler INT4 pour tous — PC, 1 jour.

## 5. Metriques de succes

- Taille totale < 200 Ko (actuel ~410 Ko).
- Latence decode < 200 ms/token sur S3.
- b/o <= 1.5 (actuel 1.74).
- Top-1 >= 35 % (actuel 27.7 %).
- RAM PSRAM utilisee < 100 Ko en inference (actuel ~410 Ko charges).

## 6. Risques

- Weight tying degrade si les vocabulaires different (MLP 256 vs GRU 1024).
- Encodeur partage multi-tache peut sous-performer sur une tache.
- Chargement paresseux ajoute de la latence de swap (mitige par prefetch).
- Facteurs de rang necessitent fine-tune pour recuperer.