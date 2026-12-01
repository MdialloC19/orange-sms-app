# Interface Orange SMS Pro

Interface React 18 et TypeScript pour l’inscription, la connexion, les contacts et l’historique des SMS. Les appels passent par l’API FastAPI du dépôt.

## Démarrage

Prérequis : Node.js 22.12+ (branches 22 et 24 testées).

```bash
cp .env.example .env
npm ci --ignore-scripts
npm run dev
```

`VITE_API_URL` désigne la base de l’API, par défaut `http://localhost:8000/api/v1`. Les variables `VITE_*` sont accessibles au navigateur ; les secrets Orange et JWT se configurent dans le backend.

## Contrôles

```bash
npm run build
npm run lint
npm test
npm audit
```

Les tests Vitest simulent les réponses HTTP pour vérifier les sessions et les erreurs d’authentification sans appeler l’API Orange. La compilation lance TypeScript en mode projet avant Vite.

Voir le [guide du dépôt](../README.md) pour MongoDB, le backend, la configuration Orange et les limites de fonctionnement.
