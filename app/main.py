from fastapi import FastAPI

from app.config import settings
from app.routes import router

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=settings.description,
    debug=settings.debug,
)

app.include_router(router)


@app.get("/")
def root():
    return {"message": settings.app_name, "version": settings.version, "status": "running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
