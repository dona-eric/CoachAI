# KINETIC — frontend (Next.js)

Interface web de KINETIC. Ce frontend ne contient **aucune logique métier ni accès à la base** :
toutes les données passent par l'API FastAPI, développée sur la branche `backend`.

- Next.js 16 (App Router, Turbopack) et React 19
- NextAuth v5 : session uniquement (cookie chiffré). Les comptes, mots de passe et jetons relèvent de l'API.

## Démarrage

1. Lancer l'API (voir le README de la branche `backend`), par défaut sur `http://localhost:8000`.
2. Configurer le frontend :

   ```bash
   cp .env.example .env.local   # puis remplir AUTH_SECRET et INTERNAL_API_SECRET
   npm install
   npm run dev                  # http://localhost:3000
   ```

| Variable | Rôle |
| --- | --- |
| `API_URL` | URL de l'API, préfixe compris (`http://localhost:8000/api/v1`) |
| `INTERNAL_API_SECRET` | Même valeur que côté API ; sert à la connexion Google/GitHub, côté serveur uniquement |
| `AUTH_SECRET` | Chiffrement du cookie de session NextAuth |
| `GOOGLE_ID` / `GOOGLE_SECRET`, `GITHUB_ID` / `GITHUB_SECRET` | Connexion OAuth (facultatif) |

Vérifications : `npm run lint`, `npx tsc --noEmit` et `npm run build`.

## Comment le frontend parle à l'API

```text
Navigateur ──► /api/v1/... (relais Next.js) ──► FastAPI   (Bearer ajouté depuis la session)
Server Component ──► serverApi() ──────────────► FastAPI   (même jeton, côté serveur)
```

- **Composants client** : `api()` dans [lib/client-api.ts](lib/client-api.ts) appelle le relais
  [app/api/v1/[...path]/route.ts](app/api/v1/[...path]/route.ts), qui transmet la requête à FastAPI avec le jeton
  de l'utilisateur. Le relais refuse les routes réservées au serveur (`/auth/login`, `/auth/refresh`,
  `/auth/oauth`, `/exercises/sync`).
- **Server Components** : `serverApi()` et `getOnboardedProfile()` dans [lib/server-api.ts](lib/server-api.ts).
  Sans session valide, ils redirigent vers `/auth/login` ; si l'onboarding n'est pas terminé, vers `/onboarding`.
- **Authentification** ([auth.ts](auth.ts)) : la connexion par email appelle `POST /auth/login` ; Google et GitHub
  passent par `POST /auth/oauth`. Le jeton d'accès est rafraîchi automatiquement (`POST /auth/refresh`).
  [proxy.ts](proxy.ts) protège les pages ; seules `/`, `/auth/*`, `/conditions` et `/confidentialite` sont publiques.
- **Types** : les réponses de l'API sont décrites dans [lib/types.ts](lib/types.ts). La documentation interactive de
  l'API est servie sur `/api/v1/docs`.

## Données Wger

Le catalogue d'exercices, les aliments et les trophées proviennent de l'API publique [Wger](https://wger.de/api/v2/),
via le backend. Les images sont optimisées par `next/image` ; seul le domaine `wger.de` est autorisé
([next.config.ts](next.config.ts)). Les données Wger sont publiées sous leurs licences respectives, principalement
CC-BY-SA 4.0 : l'attribution doit être conservée dans toute redistribution.
