import os
import time
import json
import httpx
import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field

from backend.shared.config import settings

logger = logging.getLogger("models_router")

router = APIRouter(prefix="/api/v1/models", tags=["models"])

class ModelSelectRequest(BaseModel):
    provider: Optional[str] = "local"  # "local", "groq", "gemini"
    model_name: str
    groq_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    model_server_url: Optional[str] = None
    whisper_server_url: Optional[str] = None

class ModelTestRequest(BaseModel):
    provider: Optional[str] = "local"  # "local", "groq", "gemini"
    model_name: Optional[str] = None
    groq_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    model_server_url: Optional[str] = None
    prompt: str = Field(default="Ask one concise technical question about building distributed systems.")
    system_prompt: Optional[str] = "You are a senior technical interviewer. Keep responses under 2 sentences."
    temperature: Optional[float] = 0.2
    max_tokens: Optional[int] = 40

class PingRequest(BaseModel):
    provider: Optional[str] = "local"
    model_server_url: Optional[str] = None
    groq_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None

def _persist_env_setting(key: str, value: str):
    """Updates or appends a key-value setting in the .env file."""
    env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        found = False
        new_lines = []
        for line in lines:
            if line.strip().startswith(f"{key}="):
                new_lines.append(f"{key}={value}\n")
                found = True
            else:
                new_lines.append(line)
        if not found:
            new_lines.append(f"{key}={value}\n")
            
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
    except Exception as e:
        logger.warning(f"Failed to persist {key} to .env: {e}")

GROQ_MODELS = [
    {"name": "llama-3.3-70b-versatile", "provider": "groq", "badge": "⚡ Ultra Fast (70B)", "desc": "Meta LLaMA 3.3 70B on Groq LPUs", "size": "70B Cloud"},
    {"name": "llama-3.1-8b-instant", "provider": "groq", "badge": "🚀 Sub-Second (8B)", "desc": "Lightning fast ~800 tokens/sec", "size": "8B Cloud"},
    {"name": "mixtral-8x7b-32768", "provider": "groq", "badge": "🧠 MoE (32k Context)", "desc": "Mistral Mixtral 8x7B MoE", "size": "8x7B Cloud"},
    {"name": "gemma2-9b-it", "provider": "groq", "badge": "🌟 Gemma 2 9B", "desc": "Google Gemma 2 on Groq", "size": "9B Cloud"},
    {"name": "deepseek-r1-distill-llama-70b", "provider": "groq", "badge": "🔍 DeepSeek R1 70B", "desc": "Reasoning & Chain-of-Thought", "size": "70B Cloud"}
]

GEMINI_MODELS = [
    {"name": "gemini-2.5-flash", "provider": "gemini", "badge": "✨ Gemini 2.5 Flash", "desc": "Next-gen multimodal ultra-fast model", "size": "Cloud"},
    {"name": "gemini-1.5-flash", "provider": "gemini", "badge": "⚡ Gemini 1.5 Flash", "desc": "High speed lightweight reasoning", "size": "Cloud"},
    {"name": "gemini-1.5-pro", "provider": "gemini", "badge": "🧠 Gemini 1.5 Pro", "desc": "Deep complex system reasoning", "size": "Cloud"},
    {"name": "gemini-2.0-flash-exp", "provider": "gemini", "badge": "🔬 Gemini 2.0 Flash Exp", "desc": "Latest experimental multimodal speed", "size": "Cloud"}
]

@router.get("/list")
async def list_models():
    """
    Queries local Ollama server and lists available models for Local, Groq, and Gemini providers.
    """
    server_url = settings.MODEL_SERVER_URL.rstrip("/")
    local_installed = []
    is_local_online = False
    server_version = ""

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{server_url}/api/tags")
            if resp.status_code == 200:
                is_local_online = True
                data = resp.json()
                for m in data.get("models", []):
                    size_gb = round(m.get("size", 0) / (1024 ** 3), 2)
                    local_installed.append({
                        "name": m.get("name"),
                        "provider": "local",
                        "size_gb": size_gb,
                        "modified_at": m.get("modified_at"),
                        "details": m.get("details", {})
                    })
    except Exception as e:
        logger.warning(f"Failed to query Ollama at {server_url}: {e}")

    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            v_resp = await client.get(f"{server_url}/api/version")
            if v_resp.status_code == 200:
                server_version = v_resp.json().get("version", "")
    except Exception:
        pass

    return {
        "status": "success",
        "active_provider": getattr(settings, "DEFAULT_LLM_PROVIDER", "local") or "local",
        "active_model": settings.MODEL_NAME,
        "model_server_url": settings.MODEL_SERVER_URL,
        "whisper_server_url": settings.WHISPER_SERVER_URL,
        "groq_api_key_configured": bool(settings.GROQ_API_KEY and len(settings.GROQ_API_KEY) > 10),
        "gemini_api_key_configured": bool(settings.GEMINI_API_KEY and len(settings.GEMINI_API_KEY) > 10),
        "groq_models": GROQ_MODELS,
        "gemini_models": GEMINI_MODELS,
        "installed_models": local_installed,
        "is_server_online": is_local_online,
        "server_version": server_version
    }

@router.post("/ping")
async def ping_model_server(payload: PingRequest):
    """
    Pings the selected provider (Ollama server, Groq API, or Gemini API) and returns ping latency.
    """
    provider = (payload.provider or getattr(settings, "DEFAULT_LLM_PROVIDER", "local")).lower()
    start = time.time()

    if provider == "groq":
        api_key = payload.groq_api_key or settings.GROQ_API_KEY
        if not api_key:
            return {"status": "error", "provider": "groq", "message": "Groq API key is missing."}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"}
                )
                elapsed_ms = round((time.time() - start) * 1000, 1)
                if resp.status_code == 200:
                    return {"status": "online", "provider": "groq", "ping_ms": elapsed_ms, "message": "Groq Cloud API reachable"}
                return {"status": "error", "provider": "groq", "ping_ms": elapsed_ms, "message": f"Groq HTTP {resp.status_code}"}
        except Exception as e:
            return {"status": "error", "provider": "groq", "message": str(e)}

    elif provider == "gemini":
        api_key = payload.gemini_api_key or settings.GEMINI_API_KEY
        if not api_key:
            return {"status": "error", "provider": "gemini", "message": "Gemini API key is missing."}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}")
                elapsed_ms = round((time.time() - start) * 1000, 1)
                if resp.status_code == 200:
                    return {"status": "online", "provider": "gemini", "ping_ms": elapsed_ms, "message": "Google Gemini API reachable"}
                return {"status": "error", "provider": "gemini", "ping_ms": elapsed_ms, "message": f"Gemini HTTP {resp.status_code}"}
        except Exception as e:
            return {"status": "error", "provider": "gemini", "message": str(e)}

    else:
        # Local Ollama
        server_url = (payload.model_server_url or settings.MODEL_SERVER_URL).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(f"{server_url}/api/version")
                elapsed_ms = round((time.time() - start) * 1000, 1)
                if resp.status_code == 200:
                    ver = resp.json().get("version", "unknown")
                    return {"status": "online", "provider": "local", "ping_ms": elapsed_ms, "version": ver, "message": f"Ollama v{ver} online"}
                return {"status": "offline", "provider": "local", "ping_ms": elapsed_ms, "message": f"Ollama HTTP {resp.status_code}"}
        except Exception as e:
            return {"status": "offline", "provider": "local", "message": f"Ollama unreachable: {str(e)}"}

@router.post("/select")
async def select_model(payload: ModelSelectRequest):
    """
    Switches active LLM provider and model across the platform and persists changes into .env.
    """
    provider = (payload.provider or "local").lower()
    settings.DEFAULT_LLM_PROVIDER = provider
    _persist_env_setting("DEFAULT_LLM_PROVIDER", provider)

    if payload.model_name:
        settings.MODEL_NAME = payload.model_name
        _persist_env_setting("MODEL_NAME", payload.model_name)

    if payload.groq_api_key:
        settings.GROQ_API_KEY = payload.groq_api_key
        _persist_env_setting("GROQ_API_KEY", payload.groq_api_key)

    if payload.gemini_api_key:
        settings.GEMINI_API_KEY = payload.gemini_api_key
        _persist_env_setting("GEMINI_API_KEY", payload.gemini_api_key)

    if payload.model_server_url:
        settings.MODEL_SERVER_URL = payload.model_server_url
        _persist_env_setting("MODEL_SERVER_URL", payload.model_server_url)

    if payload.whisper_server_url:
        settings.WHISPER_SERVER_URL = payload.whisper_server_url
        _persist_env_setting("WHISPER_SERVER_URL", payload.whisper_server_url)

    logger.info(f"Active provider switched to '{provider}' with model '{settings.MODEL_NAME}'.")
    return {
        "status": "success",
        "message": f"Active AI model set to {provider.upper()} ({settings.MODEL_NAME}).",
        "active_provider": settings.DEFAULT_LLM_PROVIDER,
        "active_model": settings.MODEL_NAME,
        "model_server_url": settings.MODEL_SERVER_URL,
        "whisper_server_url": settings.WHISPER_SERVER_URL
    }

@router.post("/test")
async def test_model(payload: ModelTestRequest):
    """
    Performs a live test generation on the chosen provider (Groq, Gemini, or Local Ollama),
    benchmarking real-time latency (ms), token generation rate, and output content.
    """
    provider = (payload.provider or getattr(settings, "DEFAULT_LLM_PROVIDER", "local")).lower()
    model = payload.model_name or settings.MODEL_NAME
    max_tokens = payload.max_tokens or 45
    temp = payload.temperature or 0.2
    start_time = time.time()

    # 1. GROQ INFERENCE
    if provider == "groq":
        api_key = payload.groq_api_key or settings.GROQ_API_KEY
        if not api_key:
            raise HTTPException(status_code=400, detail="Groq API key is missing. Please configure it in settings.")
        messages = []
        if payload.system_prompt:
            messages.append({"role": "system", "content": payload.system_prompt})
        messages.append({"role": "user", "content": payload.prompt})

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": model if ("llama" in model or "mixtral" in model or "gemma" in model or "deepseek" in model) else "llama-3.3-70b-versatile",
                        "messages": messages,
                        "temperature": temp,
                        "max_tokens": max_tokens
                    }
                )
                elapsed = time.time() - start_time
                latency_ms = round(elapsed * 1000, 1)

                if resp.status_code == 200:
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"].strip()
                    usage = data.get("usage", {})
                    completion_tokens = usage.get("completion_tokens", len(content.split()) * 1.3)
                    tps = round(completion_tokens / elapsed, 1) if elapsed > 0 else 0

                    return {
                        "status": "success",
                        "provider": "groq",
                        "model": model,
                        "latency_ms": latency_ms,
                        "latency_seconds": round(elapsed, 2),
                        "generated_text": content,
                        "tokens_count": int(completion_tokens),
                        "tokens_per_sec": tps,
                        "speed_rating": "Ultra Fast (<500ms)" if latency_ms < 500 else "Fast (<1.5s)"
                    }
                else:
                    return {
                        "status": "error",
                        "provider": "groq",
                        "model": model,
                        "latency_ms": latency_ms,
                        "error_detail": f"Groq HTTP {resp.status_code}: {resp.text}"
                    }
        except Exception as e:
            return {"status": "error", "provider": "groq", "model": model, "error_detail": str(e)}

    # 2. GOOGLE GEMINI INFERENCE
    elif provider == "gemini":
        api_key = payload.gemini_api_key or settings.GEMINI_API_KEY
        if not api_key:
            raise HTTPException(status_code=400, detail="Gemini API key is missing. Please configure it in settings.")
        
        gemini_model = model if "gemini" in model else "gemini-2.5-flash"
        system_instruction = f"{payload.system_prompt}\n\n" if payload.system_prompt else ""
        full_user_prompt = f"{system_instruction}{payload.prompt}"

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={api_key}"
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": full_user_prompt}]}],
                        "generationConfig": {
                            "temperature": temp,
                            "maxOutputTokens": max_tokens
                        }
                    }
                )
                elapsed = time.time() - start_time
                latency_ms = round(elapsed * 1000, 1)

                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    content = ""
                    if candidates and "content" in candidates[0]:
                        parts = candidates[0]["content"].get("parts", [])
                        if parts:
                            content = parts[0].get("text", "").strip()
                    
                    token_count = len(content.split()) * 1.3
                    tps = round(token_count / elapsed, 1) if elapsed > 0 else 0

                    return {
                        "status": "success",
                        "provider": "gemini",
                        "model": gemini_model,
                        "latency_ms": latency_ms,
                        "latency_seconds": round(elapsed, 2),
                        "generated_text": content,
                        "tokens_count": int(token_count),
                        "tokens_per_sec": tps,
                        "speed_rating": "Ultra Fast (<1s)" if latency_ms < 1000 else "Balanced (1s-2s)"
                    }
                else:
                    return {
                        "status": "error",
                        "provider": "gemini",
                        "model": gemini_model,
                        "latency_ms": latency_ms,
                        "error_detail": f"Gemini HTTP {resp.status_code}: {resp.text}"
                    }
        except Exception as e:
            return {"status": "error", "provider": "gemini", "model": gemini_model, "error_detail": str(e)}

    # 3. LOCAL OLLAMA INFERENCE
    else:
        server_url = (payload.model_server_url or settings.MODEL_SERVER_URL).rstrip("/")
        messages = []
        if payload.system_prompt:
            messages.append({"role": "system", "content": payload.system_prompt})
        messages.append({"role": "user", "content": payload.prompt})

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    f"{server_url}/api/chat",
                    json={
                        "model": model,
                        "messages": messages,
                        "stream": False,
                        "options": {
                            "num_predict": max_tokens,
                            "temperature": temp
                        }
                    }
                )
                elapsed = time.time() - start_time
                latency_ms = round(elapsed * 1000, 1)

                if resp.status_code == 200:
                    data = resp.json()
                    content = data.get("message", {}).get("content", "").strip()
                    eval_count = data.get("eval_count", len(content.split()) * 1.3)
                    eval_duration_ns = data.get("eval_duration", 0)
                    tokens_per_sec = 0.0
                    if eval_duration_ns > 0:
                        tokens_per_sec = round(eval_count / (eval_duration_ns / 1e9), 1)
                    elif elapsed > 0:
                        tokens_per_sec = round(eval_count / elapsed, 1)

                    return {
                        "status": "success",
                        "provider": "local",
                        "model": model,
                        "server_url": server_url,
                        "latency_ms": latency_ms,
                        "latency_seconds": round(elapsed, 2),
                        "generated_text": content,
                        "tokens_count": int(eval_count),
                        "tokens_per_sec": tokens_per_sec,
                        "speed_rating": "Ultra Fast (<1.5s)" if latency_ms < 1500 else "Balanced (1.5s - 4s)" if latency_ms < 4000 else "Standard / Heavy (>4s)"
                    }
                else:
                    return {
                        "status": "error",
                        "provider": "local",
                        "model": model,
                        "server_url": server_url,
                        "latency_ms": latency_ms,
                        "error_detail": f"Ollama HTTP {resp.status_code}: {resp.text}"
                    }
        except Exception as e:
            return {"status": "error", "provider": "local", "model": model, "error_detail": str(e)}
