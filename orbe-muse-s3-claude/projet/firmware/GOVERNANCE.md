# Gouvernance — Projets indépendants

Date : 17 décembre 2026

## A. Séparation définitive des projets

| Projet | Domaine |
|---|---|
| P4 Recovery | Bootloader, partitions, restauration |
| ORBE LLM | Architecture neuronale, MoE, JEPA, SNN, quantification |
| Spyke-Orbe TFT | Interface, audio, Bluetooth, Muse |
| Parallel Tool Calling | Exécution parallèle et orchestration des outils |
| Soup | Architecture, auto-amélioration et mécanismes propres à Soup |
| Memellm | Archivage et copies des rapports |

## B. Parallel Tool Calling — Axes de surveillance

- Exécution simultanée des outils indépendants.
- Graphe de dépendances DAG.
- Ordonnancement dynamique.
- Appels asynchrones.
- Gestion des erreurs, délais et annulations.
- Protection contre les accès concurrents.
- Réutilisation des résultats et cache.
- Réduction de la latence globale.
- Validation et agrégation des résultats.

Dépôts de référence à étudier :

| Dépôt | Intérêt |
|---|---|
| https://github.com/openai/openai-agents-python | Orchestration des agents |
| https://github.com/langchain-ai/langgraph | Graphes d'exécution |
| https://github.com/microsoft/autogen | Coordination multi-agents |
| https://github.com/stanfordnlp/dspy | Optimisation des pipelines |
| https://github.com/567-labs/instructor | Sorties structurées |
| https://github.com/ggml-org/llama.cpp | Tool calling local |
| https://github.com/vllm-project/vllm | Parsing des appels d'outils |
| https://github.com/sgl-project/sglang | Exécution parallèle et structurée |
| https://github.com/modelcontextprotocol/python-sdk | Protocole MCP |

La liste des dépôts reste à vérifier en profondeur et la configuration de la veille automatique reste à actualiser.

## C. Consignes de surveillance pour Soup

- Examiner ses commits, Pull Requests et Issues.
- Vérifier ses mécanismes d'auto-amélioration.
- Rechercher les bugs et régressions.
- Comparer les solutions avec la littérature et les dépôts existants.
- Mesurer les gains réels.
- Publier des consignes avec preuves, SHA, fichiers, lignes et URL complètes.
- Vérifier les corrections lors des commits suivants.

Dépôt officiel de Soup : https://github.com/MakazhanAlpamys/Soup
- Commits : https://github.com/MakazhanAlpamys/Soup/commits/
- Issues : https://github.com/MakazhanAlpamys/Soup/issues
- Pull Requests : https://github.com/MakazhanAlpamys/Soup/pulls
- Releases : https://github.com/MakazhanAlpamys/Soup/releases
- Version 0.78.0 précédemment étudiée : https://github.com/MakazhanAlpamys/Soup/commit/2705fe9fe936f18e70c959cd613a2a86da012556
- Issue de référence : https://github.com/MakazhanAlpamys/Soup/issues/580

Archivage de l'audit Soup : https://github.com/gat45/memellm/commit/71fb530f16ba01937fbd9844daa317611fde3e24
Archivage de la PR Soup vérifiée : https://github.com/gat45/memellm/commit/7429c401533fd941d49ed202748c08896e8bfae4

Limite : l'URL du dépôt amont spécifique à Soup reste à identifier. Ne pas confondre avec celle de Spyke-Orbe (https://github.com/gat45/muse-spyke-orbe).

## D. Cloisonnement des Issues

Chaque issue doit porter un préfixe distinct :
- `[RECOVERY][P0]`
- `[ORBE-LLM][P0]`
- `[SPYKE-ORBE][P0]`
- `[PARALLEL-TOOL-CALLING][P0]`
- `[SOUP][P0]`

## E. Gouvernance

- PROJECT ISOLATION : REQUIRED
- CROSS-PROJECT MIXING : FORBIDDEN
- INDEPENDENT AUDITS : REQUIRED
- EVIDENCE AND URLS : REQUIRED
- CONTINUOUS REVIEW : REQUIRED

ACCEPT.

## F. Limites

- Le périmètre exact de Soup devra être confirmé par l'audit de son code source.
- La veille automatique n'a pas encore été actualisée avec cette séparation des cinq projets techniques.
- Parallel Tool Calling aura ses propres audits, benchmarks, preuves et Issues. Il ne sera pas confondu avec le parallélisme neuronal MoE.
