# CoachAI — API backend (FastAPI)

API métier de CoachAI (marque KINETIC). Elle gère l'authentification, les profils, le catalogue
d'exercices Wger, les plans d'entraînement, les séances et statistiques, ainsi que la nutrition.
**Le frontend Next.js (`frontend-fitness/`, branche `frontend`) ne doit passer que par cette API** :
il n'accède plus à MongoDB et ne contient plus de logique métier.

- **Stack** : Python 3.13, FastAPI, PyMongo (async), Pydantic v2, PyJWT, bcrypt, httpx.
- **Base** : MongoDB, même base `kinetic` et mêmes collections que l'ancienne application Next.js,
  donc les comptes et données existants restent utilisables (les hachages bcryptjs sont acceptés).
- **Pas d'IA pour l'instant** : l'ancien RAG (Qdrant, LangChain, Groq) a été retiré. Le code reste
  consultable sur la branche `rag-coach`.

## Démarrage

```bash
cd backend
uv sync                      # installe les dépendances (.venv)
cp .env.example .env         # puis renseigner MONGODB_URI, JWT_SECRET, INTERNAL_API_SECRET…
uv run uvicorn app.main:app --reload --port 8000
```

- Documentation interactive : http://localhost:8000/api/v1/docs
- Schéma OpenAPI : http://localhost:8000/api/v1/openapi.json (permet de générer les types TypeScript
  du frontend, par exemple avec `openapi-typescript`).

Sans identifiants SMTP, les emails ne partent pas et le lien de vérification est écrit dans les logs.

## Tests

Les tests tournent contre un vrai MongoDB. Il doit être en **replica set**, car l'enregistrement
d'une séance utilise une transaction :

```bash
docker run -d --name coachai-mongo-test -p 127.0.0.1:27018:27017 mongo:8 --replSet rs0 --bind_ip_all
docker exec coachai-mongo-test mongosh --quiet --eval 'rs.initiate({_id:"rs0",members:[{_id:0,host:"localhost:27017"}]})'

uv run pytest                # base « coachai_test », vidée avant chaque test
uv run ruff check app tests && uv run ruff format app tests
```

Les appels à Wger sont simulés (respx). Autre MongoDB : `TEST_MONGODB_URI=... uv run pytest`.

## Synchronisation du catalogue Wger

Le catalogue (environ 1 000 exercices, ~1 requête par exercice) est mis en cache dans MongoDB.
Il se remplit tout seul au premier `GET /exercises`. Pour le rafraîchir :

```bash
uv run python -m app.cli sync-wger
# ou : POST /api/v1/exercises/sync avec l'en-tête X-Internal-Secret
```

## Architecture

```
app/
├── main.py            création de l'app (CORS, erreurs, cycle de vie MongoDB)
├── cli.py             commandes d'administration
├── core/              config (variables d'environnement), sécurité (bcrypt, JWT), erreurs
├── db/                client MongoDB, index créés au démarrage
├── api/               dépendances (utilisateur courant, secret interne) et routes /api/v1
├── schemas/           modèles Pydantic des requêtes et réponses
├── services/          logique métier : auth, mail, profils, wger, plans, séances, trophées, nutrition
└── utils/             dates (UTC), conversion des documents Mongo
```

Toutes les erreurs ont la forme `{"error": "message"}`, celle que le frontend lit déjà
(`422` ajoute `fields` avec le détail par champ).

## Authentification avec NextAuth

FastAPI émet des JWT : un jeton d'accès (60 min) et un jeton de rafraîchissement (30 jours).
NextAuth ne sert plus qu'à tenir la session côté Next.js :

1. **Email / mot de passe** : le provider Credentials appelle `POST /auth/login`, puis garde
   `access_token`, `refresh_token` et `expires_in` dans son JWT de session.
2. **Google / GitHub** : après le retour OAuth, le serveur Next.js appelle `POST /auth/oauth`
   avec l'en-tête `X-Internal-Secret`. FastAPI crée ou retrouve l'utilisateur et renvoie ses jetons.
   Un compte existant avec le même email n'est lié que si le fournisseur certifie l'email
   (`emailVerified: true`).
3. Chaque appel à l'API envoie `Authorization: Bearer <access_token>`. Quand le jeton expire, le
   callback `jwt` de NextAuth appelle `POST /auth/refresh`.
4. L'adaptateur MongoDB de NextAuth est retiré : le frontend ne touche plus à la base.

## Correspondance avec les anciennes routes Next.js

Préfixe : `/api/v1`. 🔒 = jeton requis, 🔑 = `X-Internal-Secret` requis.

| Route Next.js (`app/api/...`) | Route FastAPI |
|---|---|
| `POST /auth/register` | `POST /auth/register` |
| `POST /auth/verify` | `POST /auth/verify-email` |
| `POST /auth/resend-verification` | `POST /auth/resend-verification` |
| `POST /auth/forgot-password` | `POST /auth/forgot-password` |
| `POST /auth/reset-password` | `POST /auth/reset-password` |
| `[...nextauth]` (Credentials) | `POST /auth/login`, `POST /auth/refresh` |
| `[...nextauth]` (Google/GitHub) | 🔑 `POST /auth/oauth` |
| — | 🔒 `GET /users/me` (compte : nom, email, date d'inscription) |
| `GET / PATCH /user/profile` | 🔒 `GET / PATCH /users/me/profile` |
| lecture directe dans `profil/page.tsx` | 🔒 `GET /users/me/records`, 🔒 `GET /users/me/trophies` |
| `weightLogs` (lu, jamais écrit) | 🔒 `GET / POST /users/me/weight-logs` |
| `GET /exercises` | `GET /exercises` |
| `GET /exercises/featured` | `GET /exercises/featured` |
| `GET /exercises/metadata` | `GET /exercises/metadata` |
| `POST /exercises/sync` (non protégé) | 🔑 `POST /exercises/sync` |
| `getWgerExerciseBySlug` dans `exercices/[slug]` | `GET /exercises/{slug}` |
| `GET / POST /training-plans` | 🔒 `GET / POST /training-plans` (`?ensure=true` : crée un premier plan) |
| `GET /training-plans/[id]` | 🔒 `GET /training-plans/{id}` |
| `GET / POST /workouts` | 🔒 `GET / POST /workouts` |
| `GET /workouts/stats` | 🔒 `GET /workouts/stats` |
| `GET /workouts/progress` | 🔒 `GET /workouts/progress` |
| calculs de `performance/page.tsx` | 🔒 `GET /workouts/performance` |
| `GET /nutrition` | 🔒 `GET /nutrition` |
| `POST /nutrition` | 🔒 `POST /nutrition/meals` |
| `DELETE /nutrition?id=` | 🔒 `DELETE /nutrition/meals/{id}` |
| `POST /nutrition/water` | 🔒 `PUT /nutrition/water` |
| `GET /nutrition/foods` (public) | 🔒 `GET /nutrition/foods` |
| `GET /health` | `GET /health` |

## Différences de comportement avec la version Next.js

Comportements corrigés pendant le portage :

- **Connexion** : le mot de passe est vérifié avant le statut « email vérifié ». Un compte non
  vérifié ne se révèle plus sans le bon mot de passe.
- **Inscription** : si l'email de vérification ne part pas, le compte est créé et la réponse est
  `201`, au lieu d'une erreur 500 alors que le compte existait déjà.
- **Séances** : `setsCompleted` est recalculé à partir des séries, et les séries « sautées » sont
  acceptées (avant, elles faisaient refuser la séance).
- **Statistiques** :
  - « cette semaine » part du lundi en UTC (avant, la semaine était vide le dimanche) ;
  - `latestSets` et `deltaSets` utilisent bien la séance la plus récente.
- **Plan d'entraînement** : un nouveau plan archive l'ancien partout. La page « Entraînement »
  passe par `?ensure=true`.
- **Poids** :
  - modifier le poids du profil l'ajoute à l'historique (`weightLogs`) ;
  - un endpoint permet d'enregistrer une pesée.
- **Recherche d'aliments** :
  - réservée aux utilisateurs connectés ;
  - délai de 20 s, car Wger répond en 7-8 s ;
  - la saisie est échappée dans la recherche de repli sur le cache.
- **Suppression d'un repas** : renvoie `404` si le repas n'existe pas ou appartient à un autre
  utilisateur.
