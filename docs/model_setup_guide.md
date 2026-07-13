# 🧠 Remote Linux Model & DB Server Setup Guide

This guide outlines **who** is responsible for setting up each model/database service on the remote Linux GPU server, and **how** to download/install them.

---

## 📋 Responsibilities & Setup Matrix

| Service | Host Port | Lead Responsible | Setup Tool | Models to Download |
| :--- | :--- | :--- | :--- | :--- |
| **LLM Server** | `11434` | **Santhosh** | Ollama / Docker | `llama3` (or `mistral`) |
| **Whisper STT** | `9000` | **Sanjai** | Faster-Whisper Docker | `whisper-large-v3` (or `medium`) |
| **OCR / Docling** | `9001` | **Sabarish** | FastAPI wrapper / Docker | Layout & OCR models (auto-download) |
| **Vector Store** | `19530` | **Kiruthiga** | Milvus Standalone Docker | N/A (database engine) |

---

## 🛠️ Step-by-Step Installation Guides (On the Linux Server)

### 1. LLM Server Setup (Santhosh)
Santhosh should install and run **Ollama** on the Linux GPU server. This provides a central OpenAI-compatible endpoint that Akshya, Shailaja, Monish P, Sabarish, and Sanjai will query.

* **Install Ollama on Linux:**
  ```bash
  curl -fsSL https://ollama.com/install.sh | sh
  ```
* **Download the Model (Run in background):**
  ```bash
  ollama run llama3
  ```
  *(This downloads the 8-billion parameter Llama 3 model which takes about 4.7 GB of disk space).*
* **Enable Remote Network Access:**
  Ensure Ollama binds to `0.0.0.0` (all network interfaces) so developers can query it from their local Windows machines.
  - Edit the systemd service config: `sudo systemctl edit ollama.service`
  - Add the environment variable:
    ```ini
    [Service]
    Environment="OLLAMA_HOST=0.0.0.0"
    ```
  - Restart the service:
    ```bash
    sudo systemctl daemon-reload
    sudo systemctl restart ollama
    ```

---

### 2. Whisper Speech-to-Text Setup (Sanjai)
Sanjai should spin up **Faster-Whisper** as a local HTTP service on the Linux GPU server.

* **Run via Docker (with GPU support):**
  ```bash
  docker run -d --gpus all -p 9000:9000 \
    -e ASR_MODEL=base \
    -e ASR_ENGINE=faster-whisper \
    fedirz/faster-whisper-server:latest
  ```
  *(You can change `ASR_MODEL` to `medium` or `large-v3` for higher accuracy if the server GPU has more than 8GB VRAM).*

---

### 3. OCR / Docling Parser API (Sabarish)
If running PDF parser extraction on the server:
* Sabarish can write a small FastAPI wrapper around `docling` and run it on port `9001` on the Linux server.
* The first time `docling` runs, it will automatically download its layout and OCR models to the Linux server's cache directory (`~/.cache/huggingface/`).

---

### 4. Milvus Vector DB Setup (Kiruthiga)
Kiruthiga should run Milvus on the Linux server.

* **Install Milvus Standalone:**
  ```bash
  milvus_version="v2.4.0"
  wget https://github.com/milvus-io/milvus/releases/download/${milvus_version}/milvus-standalone-docker-compose.yml -O docker-compose.yml
  docker compose up -d
  ```
  This spins up Milvus (port `19530`), Etcd, and MinIO storage on the Linux server.
