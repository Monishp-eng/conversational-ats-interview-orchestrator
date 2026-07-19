import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch

from resume_ingestion.config.settings import ModelServerSettings
from resume_ingestion.services.model_client import ModelClient, ModelServerError, ModelServerTimeoutError


@pytest.fixture
def model_settings():
    return ModelServerSettings(
        enabled=True,
        url="http://localhost:8000",
        api_key="test-key",
        model_name="test-model",
        timeout_seconds=2,
        max_retries=2,
        retry_backoff_seconds=0.01,
    )


@pytest.mark.asyncio
class TestModelClient:
    async def test_successful_completion(self, model_settings):
        client = ModelClient(model_settings)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": '{"ats_score": 85.0}'}}],
            "usage": {"total_tokens": 100}
        }
        
        mock_http_client = AsyncMock(spec=httpx.AsyncClient)
        mock_http_client.post.return_value = mock_response

        with patch.object(client, "_get_client", return_value=mock_http_client):
            res = await client.chat_completion("System Prompt", "User Prompt")
            assert res == '{"ats_score": 85.0}'
            mock_http_client.post.assert_called_once()

    async def test_retries_on_timeout(self, model_settings):
        client = ModelClient(model_settings)
        mock_http_client = AsyncMock(spec=httpx.AsyncClient)
        mock_http_client.post.side_effect = httpx.TimeoutException("Connection timed out")

        with patch.object(client, "_get_client", return_value=mock_http_client):
            with pytest.raises(ModelServerTimeoutError) as exc_info:
                await client.chat_completion("System", "User")
            
            assert "timed out" in str(exc_info.value)
            assert mock_http_client.post.call_count == model_settings.max_retries

    async def test_http_error_raises_model_server_error(self, model_settings):
        client = ModelClient(model_settings)
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        
        mock_http_client = AsyncMock(spec=httpx.AsyncClient)
        mock_http_client.post.return_value = mock_response

        with patch.object(client, "_get_client", return_value=mock_http_client):
            with pytest.raises(ModelServerError) as exc_info:
                await client.chat_completion("System", "User")
            
            assert exc_info.value.status_code == 500

    async def test_request_id_header_sent(self, model_settings):
        client = ModelClient(model_settings)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "OK"}}],
        }
        
        mock_http_client = AsyncMock(spec=httpx.AsyncClient)
        mock_http_client.post.return_value = mock_response

        with patch.object(client, "_get_client", return_value=mock_http_client):
            await client.chat_completion("System", "User", request_id="REQ-12345")
            
            _, kwargs = mock_http_client.post.call_args
            assert kwargs.get("headers") == {"X-Request-ID": "REQ-12345"}
