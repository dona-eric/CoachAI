# CoachAI — branche `backend`

CoachAI (marque KINETIC) est une plateforme de coaching sportif. Elle est séparée en deux parties,
chacune développée sur sa propre branche :

| Partie | Dossier | Branche | Stack |
|---|---|---|---|
| API backend | `backend/` | `backend` | FastAPI, MongoDB |
| Frontend | `frontend-fitness/` | `frontend` | Next.js, NextAuth |

Le frontend ne parle qu'à l'API : toute la logique métier et l'accès à MongoDB sont dans `backend/`.
Voir [backend/README.md](backend/README.md) pour l'installation, les tests et la liste des routes.

L'ancien prototype (chatbot Streamlit + RAG Qdrant/LangChain/Groq) reste consultable sur la branche
`rag-coach`.
