from fastapi import APIRouter

from app.api.routes import auth, exercises, health, nutrition, training_plans, users, workouts

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(exercises.router)
api_router.include_router(training_plans.router)
api_router.include_router(workouts.router)
api_router.include_router(nutrition.router)
