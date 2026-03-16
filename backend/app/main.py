"""Application entry point for Manufacturing Genealogy API."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import api
from app.config import CATEGORY_LEVELS

# initialize data loader lazily inside routers/services

app = FastAPI(
    title="Manufacturing Genealogy API",
    description="API for tracing batch genealogy in pharmaceutical manufacturing",
    version="0.3.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3001", "null"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# mount routers
app.include_router(api.router, prefix="/api")


@app.get("/")
async def root():
    return {"message": "Manufacturing Genealogy API", "version": app.version, "mode": "on-demand"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3002)
