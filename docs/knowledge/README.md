# Documentation de reprise SPYKORBE

Le corpus technique est archivé dans ce dossier pour permettre une reprise sans accès direct à MemLLM. Lire [CLAUDE.md](../../CLAUDE.md), puis [le plan](../../spykorbe/plan/PLAN_PROJET.md).

- [Études Muse et cortex](archive/reports/spykorbe/) : architecture multiréseau, rendu, SRAM, audits et trois bancs synthétiques.
- [Héritage GENESIS/JARVIX/SOSC](archive/reports/orbe/) : sources et contre-tests, portage Snapdragon, alternatives SNN, modèle du corps.
- [Inventaire](transfer-inventory.json) : provenance, empreintes et statut de chaque fichier. 148 entrées examinées, dont 32 déjà présentes par hash. 115 copies exactes, 1 copie avec une adresse personnelle masquée, aucune entrée restante. Archive du port Snapdragon vérifiée par SHA et revue statique des six membres texte, sans exécution.

Les archives ne sont pas des modules actifs. Les rapports d'origine décrivent l'état de leurs expériences, notamment les limites et résultats négatifs. Les archives dites privées ont été transférées avec l'autorisation explicite du propriétaire pour ce projet. Aucun test métier n'a été rejoué pendant cette synchronisation ; ne pas présenter une copie comme une nouvelle mesure. La mention des fichiers locaux historiques ne garantit pas leur disponibilité. Pour les preuves P7, les originaux de code et rapports principaux sont dans spykorbe/. Les manifestes de publication sont des reçus historiques.

Priorités : port Muse C natif et qualification réelle, dissociation tick/rendu, bus causal, plasticité et topologie, régulation et mémoire/sommeil, collecte physique et intégration Nexus. Conserver les références classiques, la fidélité des 11 faces/20 capacités et l'indépendance des garde-fous.
