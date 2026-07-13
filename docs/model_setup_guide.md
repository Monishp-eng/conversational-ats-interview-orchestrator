# 🧠 Remote Linux Model & DB Server Setup Guide

This guide outlines **how Akshya (Technical Evaluation Agent & DevOps)** can download and configure all model and database services on the remote Linux GPU server in one go, providing a single consolidated model endpoint for the entire development team.

---

## 📋 Centralized Model Service Ports

By centralizing the setup, you avoid resource conflicts. All services run on the Linux host and bind to these external ports:

* **Ollama (LLM)**: Port `11434`
* **Whisper (STT)**: Port `9000`
* **Milvus (Vector DB)**: Port `19530`

---

## 🐳 1-Command Setup (Recommended for Akshya)

Akshya can spin up all the services (Ollama, Whisper, and Milvus Standalone) using a single command:

1. **SSH into the Linux Server**:
   ```bash
   ssh akshya@linux-gpu-server-ip
   ```
2. **Navigate to the Repository Folder**:
   ```bash
   cd conversational-ats-interview-orchestrator/
   ```
3. **Launch the Container Stack**:
   ```bash
   docker compose -f docker/docker-compose-models.yml up -d
   ```

This command automatically:
- Starts **Ollama** with GPU-acceleration enabled.
- Starts **Faster-Whisper** with CUDA GPU acceleration.
- Starts **Milvus Vector DB** along with its Etcd metadata store and MinIO object storage.

---

## 📥 Downloading LLM & Embedding Models (Akshya)

Once the container stack is running:

### 1. Download the LLM (Gemma 3 4B)
Akshya must log into the running Ollama container and download the target LLM:
```bash
docker exec -it remote-ollama ollama pull gemma3:4b
```
*(This downloads the lightweight, high-performance Gemma 3 4B model to the server's persisted container storage).*

### 2. Verify Models are Running
Akshya can verify all services are active by curling the endpoints from the Linux terminal:
- **Test Ollama**: `curl http://localhost:11434`
- **Test Whisper**: `curl http://localhost:9000/docs` (shows API documentation)
- **Test Milvus**: Check if docker containers are up (`docker ps`) and verify port `19530` is open.

