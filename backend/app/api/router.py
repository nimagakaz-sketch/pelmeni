from fastapi import APIRouter

from app.api.routes import admin, favorites, menu, recipes, shopping, users

api_router = APIRouter()


@api_router.get("/health", tags=["system"])
async def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


api_router.include_router(menu.router)
api_router.include_router(recipes.router)
api_router.include_router(favorites.router)
api_router.include_router(shopping.router)
api_router.include_router(users.router)
api_router.include_router(admin.router)
