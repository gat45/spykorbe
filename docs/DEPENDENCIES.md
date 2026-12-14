# Dependances de test

Installer Node.js 22, puis `npm install`. Installer les navigateurs de test avec `npx playwright install chromium webkit`. Les tests GPU qui demandent `channel: chrome` necessitent Google Chrome installe. Le moteur Python conserve ses propres dependances dans `spykorbe/requirements.txt`.

La compilation HTML reste sans dependance npm. Ne jamais copier node_modules a la racine du depot. Les fichiers de Playwright importes accidentellement sont conserves dans la branche backup/playwright-import-20261214. La version npm est epinglee a celle de l'import ; installation et tests navigateur restent a verifier.

## Suite du projet

Preserver le prototype v0.3. Reprendre la modularisation v0.4 et comparer precision, population, plasticite et topologie sous budget memoire total identique. Voir PLAN_GENESIS.md, ../research/WEBGPU.md et ../spykorbe/plan/PLAN_PROJET.md. Le NPU reste facultatif.
