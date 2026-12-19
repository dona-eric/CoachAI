# KINETIC — coaching sportif

Application de coaching sportif : plans d'entraînement personnalisés, catalogue d'exercices (Wger), suivi des séances
et des performances, nutrition et hydratation, récupération. Le projet a démarré comme un simple chatbot de coaching
(Streamlit et LLM) ; il est désormais organisé en deux applications indépendantes.

| Branche | Contenu |
| --- | --- |
| `frontend` | Interface web Next.js, dans [frontend-fitness/](frontend-fitness/) |
| `backend` | API FastAPI et MongoDB, dans `backend/` |

Le frontend n'accède jamais directement à la base : il appelle uniquement l'API FastAPI.
Pour travailler sur les deux en même temps, ouvrez la branche `backend` dans un worktree séparé :

```bash
git worktree add ../CoachAI-backend backend
```

## Lancer le projet en local

1. **API** : suivre le README de la branche `backend` (`uv sync`, `.env`, puis `uv run uvicorn app.main:app --reload`).
2. **Frontend** : suivre [frontend-fitness/README.md](frontend-fitness/README.md) (`.env.local`, `npm install`,
   `npm run dev`).

Le coach IA n'est pas encore branché : la page Coaching affiche les données de l'utilisateur et annonce la
fonctionnalité comme « bientôt disponible ».
