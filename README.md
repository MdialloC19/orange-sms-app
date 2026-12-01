# Orange SMS Pro Sénégal

Application de gestion de contacts et d’envoi de SMS : React/TypeScript pour l’interface, FastAPI pour l’API, MongoDB pour les données et API Orange pour l’envoi.

## Fonctionnalités

- Inscription, connexion et profil utilisateur avec JWT expirant.
- Contacts et historique privés à chaque utilisateur.
- Normalisation des numéros pris en charge par ce prototype : préfixes 70, 75, 76, 77 et 78, avec ou sans indicatif `+221`/`221`.
- Envoi via Orange avec délai maximal, erreurs publiques sans identifiants et conservation de l’historique.

Le suivi de livraison opérateur reste à implémenter. Un statut `sent` signifie que la requête a été acceptée par Orange, sans confirmer la réception sur le téléphone. Voir les [notifications de livraison documentées par Orange](https://developer.orange.com/apis/sms-sn/api-reference).

## Installation locale

Prérequis testés : Python 3.13, Node.js 22.12+ (branches 22 et 24), npm et MongoDB 8. Python 3.14+ n’est pas pris en charge par la version de Beanie verrouillée.

```bash
git clone https://github.com/MdialloC19/orange-sms-app.git
cd orange-sms-app
python3.13 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r backend/requirements.txt
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Dans `backend/.env`, renseigner `SECRET_KEY` avec une valeur aléatoire d’au moins 32 caractères, générée par exemple avec `openssl rand -hex 32`. Garder cette clé stable entre les redémarrages ; son remplacement invalide les sessions existantes. La variable MongoDB s’appelle exactement `MONGODB_URL`.

Une base locale peut être lancée avec Docker :

```bash
docker run --detach --name orange-sms-dev --publish 127.0.0.1:27017:27017 mongo:8.0
```

La configuration d’exemple utilise `mongodb://127.0.0.1:27017` et la base `sms_orange`. Pour Atlas, fournir sa propre URI et autoriser l’adresse IP du serveur. L’application ouvre un pool par processus au démarrage et ferme ce pool à l’arrêt. Si MongoDB est indisponible, le démarrage échoue ; aucune base de secours n’est créée.

Lancer le backend :

```bash
cd backend
../.venv/bin/uvicorn app.main:app --reload --port 8000
```

Dans un second terminal, depuis la racine du dépôt :

```bash
cd frontend
npm ci --ignore-scripts
npm run dev
```

Ouvrir <http://localhost:5173>, créer un compte puis se connecter. L’API interactive est disponible sur <http://localhost:8000/docs>. Les JWT expirent après 60 minutes par défaut ; les nouveaux mots de passe utilisent Argon2 et les anciens hachages bcrypt restent vérifiables.

## Configuration

| Variable backend | Usage |
| --- | --- |
| `SECRET_KEY` | Signature HS256 des JWT, obligatoire, au moins 32 caractères |
| `MONGODB_URL` | URI MongoDB obligatoire |
| `MONGODB_DB_NAME` | Base utilisée, `sms_orange` par défaut |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Durée positive d’une session, 60 par défaut |
| `BACKEND_CORS_ORIGINS` | Tableau JSON des origines autorisées, par défaut `["http://localhost:5173"]` |
| `ORANGE_CLIENT_ID`, `ORANGE_CLIENT_SECRET` | Identifiants de l’application Orange |
| `ORANGE_SENDER_ADDRESS` | Adresse expéditeur attribuée par Orange, au format international |
| `ORANGE_SENDER_NAME` | Nom expéditeur optionnel, selon l’autorisation Orange |

Les identifiants Orange sont nécessaires uniquement pour envoyer de vrais SMS. Les comptes et contacts fonctionnent sans eux ; un envoi non configuré renvoie `503`. Un envoi réel consomme le forfait associé au compte Orange.

Le frontend utilise uniquement `VITE_API_URL` (par défaut `http://localhost:8000/api/v1`). Les variables `VITE_*` sont publiques dans le navigateur : tous les secrets restent côté backend. Les fichiers `.env` sont exclus de Git.

## API principale

Toutes les routes de contacts et de SMS exigent `Authorization: Bearer <token>`.

| Méthode et route | Usage |
| --- | --- |
| `POST /api/v1/auth/signup` | JSON : email, password, full_name optionnel |
| `POST /api/v1/auth/login/access-token` | Formulaire OAuth2 : username=email, password |
| `GET /api/v1/auth/me` | Profil du compte connecté |
| `GET, POST /api/v1/contacts/` | Lister/créer ses contacts |
| `GET, PUT, DELETE /api/v1/contacts/{id}` | Lire/modifier/supprimer son contact |
| `POST /api/v1/sms/send` | JSON : recipient_number, message (1 à 160 caractères), recipient_id optionnel |
| `GET /api/v1/sms/history` | Historique du compte connecté |
| `GET /api/v1/sms/{id}` | Détails de son message |
| `GET /api/v1/sms/{id}/status` | Suivi opérateur non implémenté : `501` pour un message envoyé |

Un identifiant de ressource invalide ou appartenant à un autre compte renvoie `404`. Les listes acceptent `skip >= 0` et `1 <= limit <= 100`. Les requêtes invalides renvoient `400`, les sessions invalides `401` et les comptes désactivés `403`.

Un dépassement de délai d’envoi renvoie `504` et laisse le message `pending` : Orange peut déjà avoir reçu la requête. Vérifier l’historique et le compte Orange avant de réessayer ; aucun nouvel essai automatique n’est effectué. Les erreurs opérateur renvoient `502` sans exposer leur corps de réponse.

## Vérification

Installer les dépendances de développement verrouillées :

```bash
.venv/bin/python -m pip install --require-hashes -r backend/requirements-dev.txt
```

Les tests créent puis suppriment une base au nom aléatoire. Utiliser une instance MongoDB locale dédiée :

```bash
docker run --detach --rm --name orange-sms-test --publish 127.0.0.1:27018:27017 mongo:8.0
cd backend
TEST_MONGODB_URL=mongodb://127.0.0.1:27018 ../.venv/bin/python -m pytest -q
cd ..
docker stop orange-sms-test
```

Les appels Orange sont simulés : aucun SMS réel n’est envoyé par les tests.

```bash
cd frontend
npm ci --ignore-scripts
npm run build
npm run lint
npm test
npm audit
```

L’intégration continue exécute les tests backend avec MongoDB 8 et vérifie le frontend sous Node.js 22 et 24.

Pour auditer Python : `.venv/bin/pip-audit -r backend/requirements.txt --disable-pip --no-deps`. Pour mettre à jour les verrous, installer `pip-tools` dans l’environnement Python 3.13, puis, depuis `backend/` :

```bash
../.venv/bin/pip-compile --generate-hashes --strip-extras --output-file requirements.txt requirements.in
../.venv/bin/pip-compile --generate-hashes --strip-extras --allow-unsafe --output-file requirements-dev.txt requirements-dev.in
```

Le verrou de développement est contraint par le verrou de production. L’override npm limité à `sucrase > glob` remplace une dépendance transitive signalée par l’audit ; la compilation vérifie son utilisation par l’outillage Tailwind.

## Avant une mise en production

Configurer HTTPS, les origines CORS et les secrets du serveur, puis ajouter une limitation de débit et des quotas d’envoi par compte. L’inscription est publique : aucun mécanisme d’approbation des comptes n’est encore implémenté. Prévoir aussi l’idempotence des envois et l’intégration des notifications de livraison Orange.

Pour une base existante, effectuer une sauvegarde et vérifier les emails en doublon ou les index incompatibles avant le démarrage : l’email porte un index unique. Aucune migration destructive ni suppression de données n’est automatisée. Le flux Orange réel doit être validé avec un compte et un expéditeur autorisés ; les tests ne vérifient ni les crédits ni la livraison réelle.
