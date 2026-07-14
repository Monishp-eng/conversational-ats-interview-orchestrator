# 🧠 Remote Linux Model & DB Server Setup Guide

This guide outlines **how Akshya (Technical Evaluation Agent & DevOps)** can install and configure all model and database services on the remote Linux GPU server. 

Because we do not have access to the Nvidia Docker GPU toolkit, **Ollama and Faster-Whisper must be installed natively on the Linux host** to access the GPU drivers, while **Milvus (which runs on CPU) will run in Docker**.

---

## 📋 Centralized Model Service Ports
All services run on the Linux host and bind to these external ports:
* **Ollama (LLM)**: Port `11434` (Native host service)
* **Whisper (STT)**: Port `9000` (Native Python service)
* **Milvus (Vector DB)**: Port `19530` (Docker container service)

---

## 🛠️ Installation Guide (On the Linux Server)

### 1. Install & Run Ollama Natively
Running Ollama natively on the host automatically detects your NVIDIA GPU and CUDA drivers.

1. **Install Ollama**:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ```
2. **Configure Ollama to allow Remote access (listening on all ports)**:
   - Edit the systemd service config: `sudo systemctl edit ollama.service`
   - Paste the following lines in the editor:
     ```ini
     [Service]
     Environment="OLLAMA_HOST=0.0.0.0"
     ```
   - Reload systemd and restart Ollama:
     ```bash
     sudo systemctl daemon-reload
     sudo systemctl restart ollama
     ```
3. **Download Gemma 3 4B**:
   ```bash
   ollama pull gemma3:4b
   ```

---

### 2. Install & Run Whisper Natively
To bypass GPU-docker access issues, run a lightweight FastAPI server for Faster-Whisper natively in Python.

1. **Install system dependencies**:
   ```bash
   sudo apt-get update
   sudo apt-get install -y ffmpeg python3-pip python3-venv
   ```
2. **Set up a Python Virtual Environment**:
   ```bash
   cd ~/
   python3 -m venv whisper-env
   source whisper-env/bin/activate
   pip install faster-whisper fastapi uvicorn python-multipart httpx
   ```
3. **Create the native server script (`whisper_server.py`)**:
   Create a file named `whisper_server.py` with the following content:
   ```python
   from fastapi import FastAPI, UploadFile, File
   from faster_whisper import WhisperModel
   import shutil
   import os

   app = FastAPI(title="Native GPU Whisper Server")
   
   # Load model natively onto the GPU using CUDA (float16 for fast inference)
   model = WhisperModel("large-v3", device="cuda", compute_type="float16")

   @app.post("/transcribe")
   async def transcribe_audio(file: UploadFile = File(...)):
       temp_file = f"temp_{file.filename}"
       with open(temp_file, "wb") as buffer:
           shutil.copyfileobj(file.file, buffer)
       
       segments, info = model.transcribe(temp_file, beam_size=5)
       text = " ".join([segment.text for segment in segments]).strip()
       
       os.remove(temp_file)
       return {"text": text}

   if __name__ == "__main__":
       import uvicorn
       uvicorn.run(app, host="0.0.0.0", port=9000)
   ```
4. **Run the Whisper Server in the background**:
   ```bash
   nohup python3 whisper_server.py > whisper.log 2>&1 &
   ```

---

### 3. Run Milvus Standalone (Via CPU Docker Compose)
MilvusStandalone (which runs Etcd, MinIO, and Milvus CPU) does not require GPU access and can be run safely inside Docker.

1. **Navigate to the Repository Folder**:
   ```bash
   cd conversational-ats-interview-orchestrator/
   ```
2. **Verify docker-compose.yml**:
   Make sure the standard `docker/docker-compose.yml` (containing PostgreSQL and Redis) or a Milvus standalone docker compose is loaded.
3. **Launch Milvus CPU Stack**:
   ```bash
   # Download standard CPU Milvus compose
   wget https://github.com/milvus-io/milvus/releases/download/v2.4.0/milvus-standalone-docker-compose.yml -O docker-compose-milvus.yml
   docker compose -f docker-compose-milvus.yml up -d
   ```


