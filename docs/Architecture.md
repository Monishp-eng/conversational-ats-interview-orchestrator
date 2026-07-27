# System & Workflow Architecture: Enterprise AI ATS Orchestrator

This document contains the authoritative **System Architecture** and **Workflow Architecture** for the Enterprise Conversational AI ATS & Technical Interview Orchestrator, combining visual flowcharts, block diagrams, sequence diagrams, and detailed technical word documentation.

---

## 🎨 1. VISUAL ARCHITECTURE DIAGRAMS

### **1.1 High-Level System Architecture Diagram**

![System Architecture Diagram](file:///C:/Users/Monish%20P/.gemini/antigravity/brain/34e864bd-47f3-4d59-a44f-af3405bb6a9c/system_architecture_diagram_1784795376332.png)

---

### **1.2 5-Phase Workflow Architecture Diagram**

![5-Phase Workflow Architecture Diagram](file:///C:/Users/Monish%20P/.gemini/antigravity/brain/34e864bd-47f3-4d59-a44f-af3405bb6a9c/workflow_architecture_diagram_1784795885072.png)

---

## 🏛️ 2. SYSTEM ARCHITECTURE

### **2.1 Microservice Flowchart (Mermaid)**

```mermaid
flowchart TB
    subgraph ClientLayer ["Client Layer (Frontend)"]
        UI["React + Vite Recruiter Portal"]
        Room["Candidate Virtual Room (index.html)"]
        WebSpeech["WebSpeech API (STT & TTS)"]
        MediaRec["MediaRecorder (Video/Audio)"]
    end

    subgraph GatewayLayer ["API Gateway & Core Router"]
        GW["FastAPI Gateway (Port 8000)"]
        CORS["CORS Middleware"]
        AuthMiddleware["JWT Auth Middleware"]
    end

    subgraph AgentPipeline ["Microservice Agent Cluster"]
        AuthAgent["Auth Agent<br/>(JWT Tokens & Access)"]
        ScreeningAgent["Resume Screening Agent<br/>(Regex + LLM Parsing & ATS Matching)"]
        PlannerAgent["Planner Agent<br/>(Grounded Stage Generator)"]
        ConductorAgent["Conversational AI Conductor<br/>(5-Turn Adaptive Interview)"]
        RAGAgent["RAG Knowledge Agent<br/>(SentenceTransformers + Hybrid Search)"]
        TechEvalAgent["Technical Evaluation Agent<br/>(Code & Knowledge Scoring)"]
        IntegrityAgent["Communication & Integrity Agent<br/>(Proctoring & Fluency Monitor)"]
        DecisionAgent["Decision & Reporting Agent<br/>(Score Aggregation & LLM Rationale)"]
        NotificationAgent["Notification Agent<br/>(Gmail SMTP & Jinja2 Templates)"]
    end

    subgraph Orchestrator ["Pipeline Orchestrator"]
        LangGraph["LangGraph State Machine<br/>(Post-Interview Graph Execution)"]
    end

    subgraph DataLayer ["Persistence & Storage"]
        DB[(SQLAlchemy ORM<br/>SQLite / PostgreSQL)]
        Milvus[(Milvus Vector DB / RAG Store)]
        VideoStore[(Video Recording Storage)]
    end

    UI --> GW
    Room --> GW
    Room --> WebSpeech
    Room --> MediaRec

    GW --> CORS --> AuthMiddleware
    AuthMiddleware --> AuthAgent
    AuthMiddleware --> ScreeningAgent
    AuthMiddleware --> PlannerAgent
    AuthMiddleware --> ConductorAgent
    AuthMiddleware --> DecisionAgent

    ScreeningAgent --> RAGAgent
    ConductorAgent --> RAGAgent
    ConductorAgent --> LangGraph
    
    LangGraph --> TechEvalAgent
    LangGraph --> IntegrityAgent
    LangGraph --> DecisionAgent
    LangGraph --> NotificationAgent

    ScreeningAgent --> DB
    PlannerAgent --> DB
    ConductorAgent --> DB
    DecisionAgent --> DB
    NotificationAgent --> DB
    RAGAgent --> Milvus
    MediaRec --> VideoStore
```

---

### **2.2 Structural System Block Diagram**

```
+---------------------------------------------------------------------------------------------------+
|                                      CLIENT LAYER (FRONTEND)                                      |
|  +-----------------------------------+     +---------------------------------------------------+  |
|  |     React 18 + Vite Dashboard     |     |       Candidate Virtual Room (index.html)         |  |
|  | (Recruiter Ingestion & Analytics) |     |  - WebSpeech STT/TTS (10s Pause Protection Buffer)|  |
|  +-----------------------------------+     |  - HTML5 MediaRecorder (Continuous WebM Recording)|  |
|                                            +---------------------------------------------------+  |
+--------------------------------------------------|------------------------------------------------+
                                                   | HTTP / REST Calls
                                                   v
+---------------------------------------------------------------------------------------------------+
|                                     API GATEWAY & ROUTER LAYER                                    |
|                              FastAPI Gateway (Port 8000) + CORS + JWT                             |
+--------------------------------------------------|------------------------------------------------+
                                                   | Microservice Routing
                                                   v
+---------------------------------------------------------------------------------------------------+
|                                  MICROSERVICE AGENT PIPELINE CLUSTER                              |
|  [Auth Agent] --------> [Resume Screening Agent] -------> [Planner Agent]                         |
|                                |                                 |                                |
|                                v                                 v                                |
|  [RAG Agent] <---------> [Conversational AI Conductor] ----> [LangGraph Orchestrator]             |
|                                                                  |                                |
|                                                                  +---> [Technical Eval Agent]     |
|                                                                  +---> [Integrity Agent]          |
|                                                                  +---> [Decision Reporting Agent] |
|                                                                  +---> [Notification SMTP Agent]  |
+--------------------------------------------------|------------------------------------------------+
                                                   | Database & Vector Storage
                                                   v
+---------------------------------------------------------------------------------------------------+
|                                     PERSISTENCE & STORAGE LAYER                                   |
|  SQLAlchemy ORM (SQLite / PostgreSQL)   |   Milvus Vector DB (RAG)   |   Local Video File Storage   |
+---------------------------------------------------------------------------------------------------+
```

---

## 🔄 3. WORKFLOW ARCHITECTURE

### **3.1 End-to-End Phase Flowchart Diagram (Mermaid)**

```mermaid
flowchart TD
    subgraph Phase1 ["Phase 1: Resume Ingestion & ATS Match"]
        A[Recruiter Uploads PDF Resume] --> B[FastAPI Resume Screening Agent]
        B --> C[Regex Extraction: Email, Phone & Name]
        B --> D[LLM Resume Parser & Structured Profiling]
        B --> E[Deterministic Keyword + Semantic ATS Matcher]
        E --> F[Store Candidate & Resume in Database]
    end

    subgraph Phase2 ["Phase 2: Grounded Planning & Email Dispatch"]
        F --> G{Recruiter Action: Accept?}
        G -- Yes --> H[Planner Agent: Generate 5-Stage Grounded Plan]
        G -- Yes --> I[RAG Agent: Chunk & Vectorize Resume into Milvus]
        G -- Yes --> J[Notification Agent: Render Jinja2 Invitation HTML]
        J --> K[Gmail SMTP: Send Email with Candidate Magic Link]
    end

    subgraph Phase3 ["Phase 3: Real-Time Proctored AI Virtual Assessment"]
        K --> L[Candidate Clicks Magic Link -> Enters Assessment Room]
        L --> M[Camera & Mic Hardware Permission Check]
        M --> N[MediaRecorder Starts Continuous Video/Audio Capture]
        N --> O[Turn 0: AI Interviewer Opening Greeting (TTS)]
        
        subgraph TurnLoop ["5-Turn Adaptive Interview Loop"]
            O --> P[Candidate Speaks Response (WebSpeech STT)]
            P --> Q[Check Pause Buffer: 10s Timeout / Pause & Think Mode]
            Q --> R[Conductor Agent Query RAG Context]
            R --> S[Evaluate Technical Depth & Adaptive Difficulty]
            S --> T[Generate Next Question + Browser TTS Audio Output]
        end
    end

    subgraph Phase4 ["Phase 4: Post-Interview LangGraph Execution"]
        T --> U[Interview Complete: Save Full Transcript Messages]
        U --> V[LangGraph State Machine Pipeline Triggered]
        V --> W[Technical Evaluation Agent: Code & Knowledge Score]
        V --> X[Communication & Integrity Agent: Fluency & Proctoring]
        V --> Y[Decision & Reporting Agent: Aggregate Weighted Scorecard]
        Y --> Z[LLM Synthesis: Generate Selection/Rejection Rationale]
    end

    subgraph Phase5 ["Phase 5: Recruiter Reporting Dashboard"]
        Z --> AA[Update EvaluationResult & Session Status in DB]
        AA --> BB[Recruiter Dashboard: View Overall Score & Metric Rings]
        AA --> CC[Recruiter Dashboard: View Selection Decision Reasoning Card]
        AA --> DD[Recruiter Dashboard: View Full Chat Transcript Stream]
    end
```

---

### **3.2 Candidate Journey Sequence Diagram (Mermaid)**

```mermaid
sequenceDiagram
    autonumber
    actor Recruiter
    actor Candidate
    participant Gateway as API Gateway
    participant Screening as Resume Screening Agent
    participant Planner as Planner Agent
    participant Conductor as Conversational AI Conductor
    participant RAG as RAG Knowledge Agent
    participant Orchestrator as LangGraph Pipeline
    participant Decision as Decision Agent
    participant Notify as Notification Agent
    participant Database as Database (SQLAlchemy)

    %% Act 1
    Recruiter->>Gateway: Upload Resume PDF + Job Description
    Gateway->>Screening: Ingest & Parse Resume
    Screening->>Screening: Regex Email/Name Extraction + Deterministic ATS Score
    Screening->>Database: Save Candidate & Resume Data
    Recruiter->>Gateway: Accept Candidate
    Gateway->>Screening: Process Decision (Accept)
    Screening->>Database: Create Active InterviewSession
    Screening->>Notify: Dispatch Invitation Email via SMTP
    Notify-->>Candidate: Email with Candidate Magic Link
    Screening->>RAG: Index Resume Chunks in Vector Store
    Screening->>Planner: Generate 5-Stage Grounded Interview Plan

    %% Act 2
    Candidate->>Gateway: Enter Virtual Interview Room (session_id)
    Gateway->>Conductor: Start Interview Session
    Conductor-->>Candidate: Turn 0 (AI Interviewer Greeting)
    
    loop 5 Technical Question Turns
        Candidate->>Conductor: Voice Answer (WebSpeech STT / Transcript)
        Conductor->>RAG: Retrieve Relevant Context (Resume + JD)
        RAG-->>Conductor: Context Chunks
        Conductor->>Conductor: Adaptive Difficulty Evaluation (Normal / Increased / Decreased)
        Conductor-->>Candidate: Next Tailored Technical Question (TTS Audio)
    end

    Conductor->>Database: Save Full Chat Transcript Messages
    Conductor->>Orchestrator: Trigger Post-Interview Execution Graph

    %% Act 3
    Orchestrator->>Decision: Aggregate Component Scores & LLM Decision Synthesis
    Decision->>Database: Save EvaluationResult Row
    Orchestrator->>Notify: Send Recruiter Scorecard Notification
    Recruiter->>Gateway: View Scorecard, Decision Reasoning & Transcript in Dashboard
```

---

## 📝 4. COMPREHENSIVE WORD DOCUMENTATION & STAGE BREAKDOWN

---

### **PHASE 1: CANDIDATE RESUME INGESTION & ATS SCREENING**
* **1. Upload**: Recruiter uploads candidate PDF resume and enters a target Job Description.
* **2. Extraction**: System executes **PyMuPDF (`fitz`)** text parsing and **Regex pattern matching** to extract:
  - Candidate Full Name
  - Primary Email Address
  - Phone Number
* **3. ATS Scoring**: Computes a **deterministic ATS Match Score** evaluating:
  - Required Skill Coverage
  - Hard / Soft Keyword Matches
  - Experience & Project Relevance
* **4. Persistence**: Saves candidate state to the relational database via **SQLAlchemy ORM**.

---

### **PHASE 2: GROUNDED PLANNING & LIVE EMAIL DISPATCH**
* **1. Planner Agent**: Generates a **5-stage grounded interview plan** tailored specifically to the candidate's verified projects (e.g. AskVerse RAG, Qiskit Quantum Engine).
* **2. RAG Indexer**: Chunks resume text into 384-dimensional dense vectors using **SentenceTransformers (`all-MiniLM-L6-v2`)** and stores them in **Milvus Vector DB**.
* **3. Notification Agent**: Renders Jinja2 HTML email templates.
* **4. Live SMTP Dispatch**: Sends candidate invitation email directly to the candidate's inbox via **Gmail SMTP (`smtp.gmail.com:587`)** containing a unique candidate magic link.

---

### **PHASE 3: REAL-TIME PROCTORED VIRTUAL ASSESSMENT**
* **1. Hardware Check**: Verifies camera, microphone, and browser permissions.
* **2. Video/Audio Capture**: Starts continuous proctored recording via **HTML5 MediaRecorder API**.
* **3. Turn 0 (AI Greeting)**: AI Interviewer speaks opening greeting using **Browser WebSpeech TTS**.
* **4. 5-Turn Adaptive Interview Loop**:
  - **Speech-to-Text**: Captures candidate voice with continuous `isFinal` sentence accumulation.
  - **Pause Protection**: **10-second silence buffer** and **`🧠 Pause & Think`** mode prevent premature question skipping.
  - **RAG Grounding**: Conductor Agent queries RAG for project context.
  - **Adaptive Difficulty**: Dynamically adjusts question difficulty (`Normal` $\rightarrow$ `Increased` / `Decreased`).

---

### **PHASE 4: POST-INTERVIEW LANGGRAPH ORCHESTRATION**
* **1. State Machine Trigger**: Upon 5th turn completion, saves full transcript messages and triggers **LangGraph Orchestrator**.
* **2. Technical Evaluation Agent**: Computes code correctness & technical accuracy scores.
* **3. Communication & Integrity Agent**: Monitors speech fluency and proctoring integrity index.
* **4. Decision & Reporting Agent**: Aggregates weighted scorecard:
  - **Resume ATS Score**: `15%`
  - **Technical Evaluation**: `35%`
  - **Communication Fluency**: `25%`
  - **Proctoring Integrity**: `25%`
* **5. LLM Synthesis**: Generates hiring recommendation (`Strong Hire`, `Hire`, `Hold`, `Reject`) with structured rationale.

---

### **PHASE 5: RECRUITER REPORTING DASHBOARD**
* **1. Metric Rings**: Renders visual score breakdown rings and metric progress bars.
* **2. Selection Decision Reasoning Card**: Highlights the AI Hiring Committee's structured rationale.
* **3. Full Interview Chat Transcript**: Displays complete turn-by-turn dialogue stream between AI Interviewer and Candidate with timestamps and role badges.

---

## 🛠️ 5. TECHNOLOGY STACK & COMPONENT MAPPING

| Architectural Layer | Technology Selected | Technical Rationale & Use Case |
| :--- | :--- | :--- |
| **Frontend UI** | **React 18 + Vite + Tailwind CSS** | Provides a modern, ultra-responsive dashboard for recruiters and a clean glassmorphism interface for candidate interview sessions. |
| **Icons & Design** | **Lucide React** | Delivers accessible, clean visual indicators across score breakdown bars, candidate badges, and status cards. |
| **Client Speech STT/TTS** | **WebSpeech API (`SpeechRecognition` & `SpeechSynthesis`)** | Captures candidate speech in real time with continuous sentence accumulation (`isFinal`) and speaks AI questions naturally. |
| **Proctoring & Recording** | **HTML5 MediaRecorder API** | Records full candidate video/audio stream continuously and uploads the webm file to the backend upon session completion. |
| **API Gateway** | **FastAPI + CORS Middleware** | Asynchronous Python gateway handling CORS routing, JWT authentication, rate limiting, and agent endpoint proxying. |
| **Multi-Agent Engine** | **FastAPI Microservices (8 Agents)** | Decoupled microservices architecture allowing individual scaling for Auth, Screening, Planning, Conductor, RAG, Technical Eval, Decision, and Notification. |
| **NLP & LLM Engine** | **Ollama (`llama3` / `mistral`)** | Local LLM inference engine providing candidate profiling, adaptive question generation, and hiring decision synthesis. |
| **Text Embedding** | **SentenceTransformers (`all-MiniLM-L6-v2`)** | Converts resume text and job descriptions into 384-dimensional dense vectors for semantic similarity matching. |
| **Vector Knowledge Base** | **Milvus Vector Database** | High-performance vector database storing document chunks for Retrieval-Augmented Generation (RAG) during technical questioning. |
| **Document Parsing** | **PyMuPDF (`fitz`)** | Fast, reliable PDF text extraction for candidate resumes. |
| **Pipeline Orchestrator** | **LangGraph State Machine** | Graph-based state machine orchestrating post-interview evaluation nodes, score weighting, and automated notification triggers. |
| **Database & ORM** | **SQLAlchemy ORM + SQLite / PostgreSQL** | Relational persistence for Candidates, Resumes, Sessions, Plans, Transcripts, Scorecards, and Email Logs. |
| **Email Transport** | **Gmail SMTP (`smtp.gmail.com:587`) + Jinja2** | Sends styled, branded HTML candidate invitation and rejection emails with dynamic magic links. |

---

## 💡 6. CORE BUSINESS USE CASES

> [!IMPORTANT]
> **Use Case 1: Automated Resume Screening & ATS Match**
> Recruiter uploads candidate PDF $\rightarrow$ Regex extracts email & name $\rightarrow$ System computes deterministic ATS match score $\rightarrow$ Displays skill coverage breakdown.

> [!IMPORTANT]
> **Use Case 2: Proctored Candidate Virtual Assessment Room**
> Candidate clicks magic link $\rightarrow$ Hardware permission check $\rightarrow$ Continuous MediaRecorder recording $\rightarrow$ WebSpeech STT with **10-second silence buffer** and **`🧠 Pause & Think`** button prevents premature turn skipping.

> [!IMPORTANT]
> **Use Case 3: Grounded Adaptive Technical Interviewing**
> AI Conductor retrieves RAG context from resume $\rightarrow$ Asks 5 tailored technical questions $\rightarrow$ Dynamically adapts difficulty $\rightarrow$ Concludes turn loop automatically.

> [!IMPORTANT]
> **Use Case 4: Recruiter Dashboard & Chat Transcript Audit**
> Recruiter reviews post-interview report $\rightarrow$ Inspects weighted composite scorecard $\rightarrow$ Reviews **Selection Decision Rationale Card** $\rightarrow$ Audits **Full Turn-by-Turn Chat Transcript Stream**.
