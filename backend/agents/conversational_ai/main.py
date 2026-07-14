import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

import logging
import uvicorn
from fastapi import FastAPI

from backend.agents.conversational_ai.config import settings
from backend.agents.conversational_ai.routes import router

app = FastAPI(
    title="Conversational Interview Agent",
    version="0.1.0",
    description="Audio-driven candidate-facing interview conversation service.",
)
app.include_router(router)

logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))


@app.get("/", tags=["health"])
async def health_check() -> dict:
    return {"status": "ok", "service": "conversational_ai"}


if __name__ == "__main__":
    uvicorn.run("backend.agents.conversational_ai.main:app", host=settings.HOST, port=settings.PORT, log_level=settings.LOG_LEVEL.lower())
