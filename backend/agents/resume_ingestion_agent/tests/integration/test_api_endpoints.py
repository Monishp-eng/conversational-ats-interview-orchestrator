"""Integration tests for API endpoints."""
import pytest
import pytest_asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

@pytest.mark.asyncio
async def test_health_endpoint():
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))
    
    from httpx import AsyncClient, ASGITransport
    from resume_ingestion.main import create_app
    
    app = create_app()
    
    # Mock services on app state to avoid real initialization
    app.state.ingestion_service = MagicMock()
    app.state.screening_service = MagicMock()
    app.state.screening_service.llm_client = AsyncMock()
    app.state.screening_service.llm_client.health_check = AsyncMock(return_value=False)
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

@pytest.mark.asyncio
async def test_screen_endpoint_missing_jd():
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))
    
    from httpx import AsyncClient, ASGITransport
    from resume_ingestion.main import create_app
    
    app = create_app()
    app.state.ingestion_service = MagicMock()
    app.state.screening_service = MagicMock()
    app.state.screening_service.llm_client = AsyncMock()
    app.state.screening_service.llm_client.health_check = AsyncMock(return_value=False)
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # No jd_text → should fail validation
        response = await client.post(
            "/api/v1/resume/screen",
            files={"file": ("test.txt", b"resume content", "text/plain")},
        )
        # 422 Unprocessable Entity because jd_text is required
        assert response.status_code == 422
