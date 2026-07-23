# System & Workflow Architecture: Enterprise AI ATS Orchestrator

This document contains the authoritative **System Architecture** and **Workflow Architecture** for the Enterprise Conversational AI ATS & Technical Interview Orchestrator.

---

## 🏛️ 1. SYSTEM ARCHITECTURE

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

## 🔄 2. WORKFLOW ARCHITECTURE

### **2.1 High-Level Phase Workflow Diagram**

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

### **2.2 Sequential Candidate Journey Sequence Diagram**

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

## 🛠️ 3. TECHNOLOGY STACK & COMPONENT MAPPING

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

## 💡 4. CORE BUSINESS USE CASES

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
