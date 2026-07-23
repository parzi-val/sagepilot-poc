from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import supervisors_router, runs_router
from app.database import engine, Base


def create_app() -> FastAPI:
    app = FastAPI(
        title="Order Supervisor",
        description="Long-running AI supervisor for order lifecycle management",
        version="0.1.0",
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routers
    app.include_router(supervisors_router)
    app.include_router(runs_router)

    @app.get("/health")
    async def health():
        return {"status": "healthy"}

    return app


app = create_app()
