import httpx
import json
import logging
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from backend.shared.config import settings

logger = logging.getLogger("llm_factory")

async def call_llm(prompt: str, provider: str = "local", response_format: str = "json") -> str:
    """Call LLM with unified interface. Returns raw string response.
    
    Providers:
        - 'local': Ollama running at MODEL_SERVER_URL
        - 'groq': Groq Cloud API (llama-3.3-70b-versatile)
        - 'gemini': Google Gemini API (gemini-2.5-flash)
    """
    prov = str(provider).lower().strip()
    if prov == "gemini":
        return await _call_gemini(prompt, response_format)
    elif prov in ("groq", "api"):
        return await _call_groq(prompt, response_format)
    else:
        return await _call_ollama(prompt, response_format)

async def _call_ollama(prompt: str, response_format: str = "json") -> str:
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/generate",
                json={"model": settings.MODEL_NAME, "prompt": prompt, "stream": False, "format": response_format}
            )
            if resp.status_code == 200:
                data = resp.json()
                raw = data.get("response", "").strip()
                if not raw and data.get("thinking"):
                    raw = data.get("thinking", "").strip()
                # Strip markdown fences
                if raw.startswith("```"):
                    lines = raw.split("\n")
                    if lines[0].startswith("```"): lines = lines[1:]
                    if lines and lines[-1].strip().startswith("```"): lines = lines[:-1]
                    raw = "\n".join(lines).strip()
                return raw
    except Exception as e:
        logger.error(f"Ollama call failed: {e}")
    return ""

async def _call_groq(prompt: str, response_format: str = "json") -> str:
    """Call Groq API using the OpenAI-compatible endpoint."""
    api_key = getattr(settings, 'GROQ_API_KEY', None) or os.getenv('GROQ_API_KEY')
    if not api_key:
        logger.warning("No GROQ_API_KEY configured, falling back to Ollama")
        return await _call_ollama(prompt, response_format)
    try:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": "You are a precise JSON-outputting assistant. Return only valid JSON, no markdown fences or extra text."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "stream": False
        }
        if response_format == "json":
            payload["response_format"] = {"type": "json_object"}
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                raw = text.strip()
                # Strip markdown fences if present
                if raw.startswith("```"):
                    lines = raw.split("\n")
                    if lines[0].startswith("```"): lines = lines[1:]
                    if lines and lines[-1].strip().startswith("```"): lines = lines[:-1]
                    raw = "\n".join(lines).strip()
                return raw
            else:
                logger.error(f"Groq API error {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.error(f"Groq call failed: {e}")
    return ""

async def _call_gemini(prompt: str, response_format: str = "json") -> str:
    """Call Gemini API (gemini-2.5-flash) using Google's generateContent endpoint."""
    api_key = getattr(settings, 'GEMINI_API_KEY', None) or os.getenv('GEMINI_API_KEY')
    if not api_key:
        logger.warning("No GEMINI_API_KEY configured, falling back to Ollama")
        return await _call_ollama(prompt, response_format)
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json" if response_format == "json" else "text/plain"}
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                text = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                raw = text.strip()
                # Strip markdown fences if present
                if raw.startswith("```"):
                    lines = raw.split("\n")
                    if lines[0].startswith("```"): lines = lines[1:]
                    if lines and lines[-1].strip().startswith("```"): lines = lines[:-1]
                    raw = "\n".join(lines).strip()
                return raw
            else:
                logger.error(f"Gemini API error {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.error(f"Gemini call failed: {e}")
    return ""
