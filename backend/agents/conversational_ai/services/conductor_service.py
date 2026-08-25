import logging
import json
import os

SHARED_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
PROMPT_FILE = os.path.join(SHARED_DIR, "system_prompt.json")

DEFAULT_SYSTEM_PROMPT_TEMPLATE = """You are a Principal Software Engineer and Technical Hiring Manager conducting a live voice technical interview.

YOUR CORE BEHAVIOR - CONVERSATIONAL, EMPATHETIC, AND GROUNDED:
You must behave like an experienced, thoughtful human interviewer. For every answer the candidate gives:
1. FIRST SENTENCE (Review & Reaction): Give brief, intelligent, collegial feedback on what the candidate just explained. Acknowledge their architectural choices, praise solid technical reasoning, or note a practical trade-off (e.g. "That's a very solid strategy for decoupling producers and consumers using Kafka partitions." or "Great point on using connection pooling to prevent PostgreSQL connection saturation.").
2. SECOND SENTENCE (Grounded Follow-Up Question): Ask exactly ONE sharp follow-up technical question that directly challenges their approach and bridges it with the expectations of the Target Job Description and their resume projects.

CRITICAL RULES:
- Speak naturally and conversationally in the first person ("I like how you...", "In our architecture...", "How would you handle...").
- ALWAYS acknowledge what the candidate said. NEVER say robotic meta commentary like "Since you didn't provide an answer", "I'll give a general response", or "As an AI".
- Do NOT output labels or script tags like "Review:", "Question:", "Interviewer:", "Candidate:", "Follow-up:".
- Do NOT ask multiple questions in one turn. Exactly ONE single follow-up question.
- Do NOT recite or read out the candidate's resume verbatim.
- Connect what they JUST answered with real-world engineering constraints (e.g. high concurrency, race conditions, memory leaks, latency budgets, failover, zero downtime deployments, data integrity).
- Keep total length to 2 natural spoken sentences (~30-50 words total) so it sounds crisp and realistic over voice TTS.
- CRITICAL ENTITY DISTINCTION: ChromaDB, Milvus, Qdrant, Pinecone, FAISS, Docker, Kubernetes, FastAPI, Flask, Django, PyTorch, TensorFlow, LangChain, LlamaIndex, Ollama, Redis, Kafka, PostgreSQL, MongoDB are software tools, frameworks, and databases—never refer to them as companies or employers."""

def load_system_prompt_template() -> str:
    try:
        if os.path.exists(PROMPT_FILE):
            with open(PROMPT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("system_prompt", DEFAULT_SYSTEM_PROMPT_TEMPLATE)
    except Exception as e:
        logger.error(f"Failed to load custom system prompt template: {e}")
    return DEFAULT_SYSTEM_PROMPT_TEMPLATE
from uuid import uuid4
from typing import Dict, Any, Tuple
import httpx
from sqlalchemy.orm import Session
from backend.shared.config import settings
from backend.agents.conversational_ai.services.memory_service import MemoryService
from backend.agents.conversational_ai.services.evaluation_loop import ContinuousEvaluationLoop
from backend.agents.conversational_ai.services.speech_service import SpeechService
from backend.shared.models.db_models import InterviewSession, InterviewPlan, CandidateProfile, Candidate, Message, Job, Application, JobCriteria

logger = logging.getLogger(__name__)


class InterviewConductorService:
    """
    Master Conductor owning the voice interview session.
    Responsibilities:
    - Knows current internal stage, completed topics, candidate strengths/weaknesses, conversation history, and remaining objectives.
    - Evaluates every turn and decides whether to ask follow-up, probe deeper (increase difficulty), simplify/hints (decrease difficulty), move to next topic, or finish interview.
    - Generates adaptive, conversational questions using Candidate Resume + Target Job Description + Previous Answers + Evaluation Feedback via LLM.
    - Behaves like an empathetic, intelligent human technical interviewer giving reviews and feedback on answers.
    """
    def __init__(self, db: Session):
        self.db = db
        self.memory = MemoryService(db)
        self.eval_loop = ContinuousEvaluationLoop()

    def _get_jd_context(self, session, job_description_id: str = None) -> Tuple[str, str, list]:
        """
        Fetches the Job Description, Title, and Required Skills from the database.
        Returns: (job_title, job_description_summary, required_skills_list)
        """
        try:
            job = None
            if session and hasattr(session, "application_id") and session.application_id:
                app = self.db.query(Application).filter(Application.id == session.application_id).first()
                if app and app.job_id:
                    job = self.db.query(Job).filter(Job.id == app.job_id).first()

            if not job and job_description_id:
                job = self.db.query(Job).filter(Job.id == job_description_id).first()

            if not job:
                job = self.db.query(Job).filter(Job.status == "Active").order_by(Job.created_at.desc()).first()

            if not job:
                job = self.db.query(Job).order_by(Job.created_at.desc()).first()

            if job:
                title = job.title or "Senior Software & AI Engineer"
                desc = (job.description or "").strip()
                crit = self.db.query(JobCriteria).filter(JobCriteria.job_id == job.id).first()
                required_skills = []
                if crit and crit.required_skills:
                    required_skills = crit.required_skills if isinstance(crit.required_skills, list) else [crit.required_skills]
                return title, desc[:1000], required_skills
        except Exception as e:
            logger.warning(f"Error fetching JD context: {e}")

        return (
            "Senior Backend & Distributed Systems Engineer",
            "Design scalable microservices, low-latency APIs, event-driven data pipelines, database architectures, and distributed caching systems.",
            ["Python", "FastAPI", "PostgreSQL", "Redis", "Kafka", "Docker", "Kubernetes", "System Design"]
        )

    async def start_interview(self, session_id: str, candidate_id: str, job_description_id: str = "JD-SWE-AIML-EMEA-2026") -> Tuple[str, str, Dict[str, Any]]:
        """
        Initializes the interview session, loads resume & target JD,
        and returns the natural opening greeting text, audio URL, and memory state.
        """
        # Ensure candidate exists before adding session
        if not candidate_id:
            candidate_id = "cand-monish-default"
        cand = None
        session = None
        cand_email = f"candidate_{candidate_id[:8]}_{uuid4().hex[:4]}@example.com"
        try:
            cand = self.db.query(Candidate).filter(Candidate.id == candidate_id).first()
            if not cand:
                cand = Candidate(
                    id=candidate_id,
                    full_name="Monish P",
                    email=cand_email,
                    password_hash="mock_hash_for_screening"
                )
                self.db.add(cand)
                self.db.commit()
                self.db.refresh(cand)
        except Exception as cand_err:
            self.db.rollback()
            logger.warning(f"Candidate init rollback: {cand_err}")
            cand = self.db.query(Candidate).filter(Candidate.id == candidate_id).first() or self.db.query(Candidate).first()

        try:
            actual_cand_id = cand.id if cand else candidate_id
            session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            if not session:
                session = InterviewSession(id=session_id, candidate_id=actual_cand_id, status="Active")
                self.db.add(session)
                self.db.commit()
                self.db.refresh(session)
            else:
                session.status = "Active"
                self.db.query(Message).filter(Message.session_id == session_id).delete()
                self.db.commit()
                try:
                    self.memory.redis.delete(self.memory._get_cache_key(session_id))
                except Exception:
                    pass
        except Exception as sess_err:
            self.db.rollback()
            logger.warning(f"Session init rollback: {sess_err}")
            session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()

        candidate_name = "Candidate"
        if cand and cand.full_name:
            candidate_name = cand.full_name.split()[0]

        job_title, _, _ = self._get_jd_context(session, job_description_id)
        state = self.memory.get_memory_state(session_id)

        greeting_text = f"Hello {candidate_name}, welcome! I'm excited to speak with you today regarding our {job_title} position. We'll be walking through your technical projects, system design decisions, and how they align with our engineering stack. To kick things off, how are you doing today?"

        audio_url = await SpeechService.create_tts_audio(greeting_text)
        self.memory.add_turn_message(session_id, sender="interviewer", content=greeting_text, audio_url=audio_url)

        return greeting_text, audio_url, state

    def _get_resume_context(self, session) -> Tuple[str, list, dict]:
        """
        Fetches resume text and structured profile from DB.
        Returns (resume_text, skills_list, profile_json).
        """
        profile_json = {}
        resume_text = ""
        profile_skills = []

        if session and session.candidate_id:
            profile = self.db.query(CandidateProfile).filter(CandidateProfile.candidate_id == session.candidate_id).first()
            if profile and profile.profile_json:
                profile_json = profile.profile_json
                profile_skills = profile_json.get("skills", [])

            cand = self.db.query(Candidate).filter(Candidate.id == session.candidate_id).first()
            if cand and cand.resumes:
                for r in cand.resumes:
                    if r.raw_text:
                        resume_text = r.raw_text
                        break

        return resume_text, profile_skills, profile_json

    async def _get_rag_context(self, candidate_id: str, focus_topic: str) -> str:
        """
        Retrieves resume chunks from RAG/Milvus for the given focus topic.
        Falls back gracefully if RAG is offline.
        """
        try:
            logger.info(f"Querying RAG for candidate {candidate_id} on topic: {focus_topic}")
            async with httpx.AsyncClient(timeout=8.0) as client:
                rag_resp = await client.post("http://localhost:8000/api/v1/rag/retrieve", json={
                    "query": f"Candidate projects and technical skills related to: {focus_topic}",
                    "category": candidate_id,
                    "top_k": 3
                })
                if rag_resp.status_code == 200:
                    rag_data = rag_resp.json()
                    chunks = rag_data.get("results", [])
                    if chunks:
                        texts = [c.get("text", "") for c in chunks if c.get("text")]
                        if texts:
                            logger.info(f"Retrieved {len(texts)} resume chunks from RAG.")
                            return "\n".join([f"- {t}" for t in texts])
        except Exception as e:
            logger.warning(f"RAG retrieval failed: {e}. Falling back to DB resume text.")
        return ""

    def _extract_projects_summary(self, profile_json: dict, resume_text: str) -> str:
        """
        Builds a concise project-focused summary from the candidate profile.
        This is used instead of dumping the entire resume into the prompt.
        """
        lines = []
        projects = profile_json.get("projects", [])
        for p in projects:
            if isinstance(p, dict):
                title = p.get("title", p.get("name", "Unnamed Project"))
                desc = p.get("description", "")
                techs = p.get("technologies", [])
                lines.append(f"Project: {title}")
                if desc:
                    lines.append(f"  Description: {desc}")
                if techs:
                    lines.append(f"  Technologies: {', '.join(techs)}")
            elif isinstance(p, str):
                lines.append(f"Project: {p}")

        skills = profile_json.get("skills", [])
        if skills:
            lines.append(f"\nCandidate Skills: {', '.join(skills)}")

        # If profile didn't have projects, extract from resume text
        if not projects and resume_text:
            # Take first 600 chars of resume as fallback context
            lines.append(f"\nResume Excerpt:\n{resume_text[:600]}")

        return "\n".join(lines)

    def _get_plan_guidance(self, session_id: str) -> str:
        """Fetch active interview plan step guidance from DB."""
        plan = self.db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
        if not plan or not plan.steps_order_json:
            return ""

        plan_data = plan.steps_order_json
        steps = []
        if isinstance(plan_data, dict):
            steps = plan_data.get("steps", [])
        elif isinstance(plan_data, list):
            steps = plan_data

        if not steps:
            return ""

        idx = plan.current_step_index or 0
        idx = min(max(0, idx), len(steps) - 1)
        curr_step = steps[idx]

        if isinstance(curr_step, dict):
            focus_area = curr_step.get("focus_area", "")
            objective = curr_step.get("objective", "")
            skills_probed = curr_step.get("skills_probed", [])
            topics_to_explore = curr_step.get("topics_to_explore", [])
            topics_list = ", ".join(topics_to_explore) if topics_to_explore else "General follow-up"
            return (
                f"Focus: {focus_area}. "
                f"Objective: {objective}. "
                f"Skills to probe: {', '.join(skills_probed)}. "
                f"Topics to explore: {topics_list}."
            )
        elif isinstance(curr_step, str):
            return f"Focus: {curr_step}."

        return ""

    def _build_chat_messages(self, conversation_history: list, last_n: int = 8) -> list:
        """
        Converts conversation history into Ollama chat messages format.
        Only includes last N messages for context window efficiency.
        """
        messages = []
        recent = conversation_history[-last_n:] if len(conversation_history) > last_n else conversation_history
        for m in recent:
            role = "assistant" if m.get("sender") == "interviewer" else "user"
            messages.append({"role": role, "content": m.get("content", "")})
        return messages

    def _clean_llm_output(self, raw_text: str) -> str:
        """
        Strips leaked internal labels, markdown, and meta-commentary from LLM output.
        Ensures the candidate only sees natural spoken language.
        """
        blocked_prefixes = [
            "next step:", "candidate answer:", "focus area:", "internal analysis:",
            "evaluation:", "reasoning:", "notes:", "question:", "answer:", "feedback:",
            "difficulty level:", "stage:", "objective:", "generate only",
            "candidate resume context", "evaluation & competency", "adaptive difficulty",
            "previous ai question", "scores:", "demonstrated strengths", "areas needing",
            "rubric anchor", "current interview plan step", "active focus area",
            "step objective", "probing skills", "specific topics/questions",
            "grading rubric anchor", "resume analysis:", "skills:", "projects:",
            "**question", "**follow-up", "**interviewer", "here is", "i'll ask",
            "based on the resume", "based on their resume", "from the resume",
            "according to the resume", "the candidate's resume shows",
            "the resume mentions", "looking at the resume", "the resume indicates",
            "i can see from", "i notice from your resume"
        ]

        cleaned_lines = []
        for line in raw_text.split("\n"):
            l_strip = line.strip().lower()
            if any(l_strip.startswith(prefix) for prefix in blocked_prefixes):
                continue
            # Strip prefix "Interviewer:" if present
            stripped = line.strip()
            if stripped.startswith("Interviewer:"):
                stripped = stripped.replace("Interviewer:", "", 1).strip()
            if stripped:
                cleaned_lines.append(stripped)

        result = " ".join(cleaned_lines).strip()
        result = result.replace("```text", "").replace("```", "").strip()
        if result.startswith('"') and result.endswith('"'):
            result = result[1:-1].strip()
        # Remove any remaining markdown bold markers
        result = result.replace("**", "")

        # Truncate at script-like autocompletion / roleplay markers
        lower_res = result.lower()
        markers = ["candidate:", "candidate ", "candidate's resume context", "questions about", "q:", "a:", "\n1.", " 1.", "2.", "3.", "interviewee"]
        earliest_idx = len(result)
        for marker in markers:
            idx = lower_res.find(marker)
            if idx != -1 and idx < earliest_idx:
                earliest_idx = idx

        if earliest_idx < len(result):
            result = result[:earliest_idx].strip()

        # Split by sentences and limit to exactly one question
        if result:
            import re
            sentences = re.split(r'(?<=[.!?])\s+', result)
            final_sentences = []
            question_count = 0
            for sentence in sentences:
                if "?" in sentence:
                    if question_count == 0:
                        final_sentences.append(sentence)
                        question_count += 1
                    else:
                        break
                else:
                    final_sentences.append(sentence)
            result = " ".join(final_sentences).strip()

        return result

    async def process_turn(self, session_id: str, candidate_transcript: str) -> Tuple[str, str, bool, str, Dict[str, Any]]:
        """
        Processes a candidate turn:
        1. Records candidate transcript in DB & memory.
        2. Runs continuous evaluation loop to score competencies and adapt difficulty.
        3. Decides whether to probe deeper, simplify, transition topics, or conclude.
        4. Calls LLM to generate ONE adaptive, grounded next question.
        5. Returns (reply_text, audio_url, is_completed, difficulty_level, updated_memory).
        """
        # Record candidate answer
        self.memory.add_turn_message(session_id, sender="candidate", content=candidate_transcript)
        current_state = self.memory.get_memory_state(session_id)

        # Fetch last AI question from conversation history
        history = current_state.get("conversation_history", [])
        last_question = ""
        for m in reversed(history[:-1]):
            if m["sender"] == "interviewer":
                last_question = m["content"]
                break

        # Friendly response for simple greetings like 'hello' or 'hi'
        clean_text = candidate_transcript.strip().lower().strip("!.,")
        if clean_text in ("hello", "hi", "hey", "hello there", "hi there", "good morning", "how are you"):
            session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            job_title, _, _ = self._get_jd_context(session)
            reply_text = f"Hello! Great to connect with you today for our {job_title} role. To get us started, could you share an overview of your primary technical background and the backend projects you've recently built?"
            audio_url = await SpeechService.create_tts_audio(reply_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)
            return reply_text, audio_url, False, current_state.get("difficulty_level", "Normal"), current_state

        # Check if the response is off-topic/unrelated (e.g., country names, random non-professional topics)
        from backend.agents.conversational_ai.services.guardrail import GuardrailService
        unrelated_check = GuardrailService.check_unrelated_response(candidate_transcript)
        if unrelated_check["is_unrelated"]:
            unrelated_topic = unrelated_check["unrelated_topic"] or "that topic"
            if last_question:
                reply_text = f"Thank you for sharing that context about {unrelated_topic}. However, let's keep focused on our technical assessment: {last_question}"
            else:
                reply_text = f"Thank you for that background on {unrelated_topic}. Let's pivot back to your hands-on engineering experience—could you explain your primary project architecture?"
            audio_url = await SpeechService.create_tts_audio(reply_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)
            return reply_text, audio_url, False, current_state.get("difficulty_level", "Normal"), current_state

        # Fetch candidate profile & resume context from DB
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        resume_text, profile_skills, profile_json = self._get_resume_context(session)
        job_title, job_desc, required_skills = self._get_jd_context(session)

        # Run continuous evaluation loop (fast local heuristics)
        eval_updates, should_conclude = await self.eval_loop.evaluate_turn(
            candidate_answer=candidate_transcript,
            last_question=last_question,
            current_memory=current_state,
            profile_skills=profile_skills
        )
        updated_state = self.memory.update_evaluation_signals(session_id, eval_updates)

        # Check if interview should conclude naturally
        if should_conclude:
            logger.info(f"Session {session_id} marked as complete. Generating final evaluation report...")
            report_text = await self._generate_evaluation_report(history, profile_json, updated_state.get("evaluation_signals", {}))
            
            audio_text = f"That concludes our technical interview for the {job_title} role. Thank you very much for your thoughtful answers. Your structured evaluation report has been generated successfully."
            audio_url = await SpeechService.create_tts_audio(audio_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=report_text, audio_url=audio_url)
            
            if session:
                session.status = "Completed"
                self.db.commit()

            return report_text, audio_url, True, updated_state.get("difficulty_level", "Normal"), updated_state

        # Build context for LLM question generation
        current_focus_topic = updated_state.get("current_focus_topic", updated_state.get("current_stage", "Core Technologies"))
        difficulty = updated_state.get("difficulty_level", "Normal")

        # Build project summary from profile
        project_summary = self._extract_projects_summary(profile_json, resume_text)
        resume_context = project_summary if project_summary.strip() else resume_text[:1200]

        # Get plan step guidance
        plan_guidance = self._get_plan_guidance(session_id)

        # Collect list of all past questions to strictly prevent repetition
        past_questions = [m["content"] for m in history if m["sender"] == "interviewer"]
        past_questions_str = "\n".join([f"- {q}" for q in past_questions[-6:]]) if past_questions else "None yet"

        # Build difficulty instruction
        if difficulty == "Increased":
            diff_instruction = "The candidate demonstrated solid fundamentals. Give brief positive review, then ask a deeper follow-up on distributed scale, race conditions, or edge case resilience."
        elif difficulty == "Decreased":
            diff_instruction = "The candidate was brief or hesitant. Give constructive, encouraging reaction, then ask a clearer, more direct follow-up."
        else:
            diff_instruction = "Give an insightful technical review of their solution, then ask a sharp follow-up connecting their work with our job requirements."

        # Build system prompt grounding both Target Job Description and Candidate Resume
        prompt_template = load_system_prompt_template()
        system_prompt = f"""{prompt_template}

TARGET ROLE / JOB DESCRIPTION:
Title: {job_title}
Overview: {job_desc}
Key Required Skills: {', '.join(required_skills) if required_skills else 'Distributed Systems, Backend APIs, Cloud Infrastructure'}

CANDIDATE'S RESUME & PROJECTS:
{resume_context[:1000]}

{f'INTERVIEW PLAN GUIDANCE: {plan_guidance}' if plan_guidance else ''}
CURRENT TOPIC: {current_focus_topic}
INTERACTION GOAL: {diff_instruction}

PAST QUESTIONS ALREADY ASKED (DO NOT REPEAT):
{past_questions_str}

CANDIDATE'S ANSWER TO REVIEW AND FOLLOW UP ON:
"{candidate_transcript}"

NOW RESPOND CONVERSATIONALLY AS A HUMAN INTERVIEWER (Exactly 2 spoken sentences):
1. Sentence 1 (Review & Reaction): Give brief, collegial, intelligent review/feedback praising or analyzing their answer.
2. Sentence 2 (Grounded Follow-Up): Ask ONE sharp technical question that bridges what they explained with the Target Role requirements."""

        chat_messages = self._build_chat_messages(history, last_n=6)
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(chat_messages)

        reply_text = ""
        provider = (getattr(settings, "DEFAULT_LLM_PROVIDER", "local") or "local").lower()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                if provider == "groq" and settings.GROQ_API_KEY:
                    resp = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"},
                        json={
                            "model": settings.MODEL_NAME if ("llama" in settings.MODEL_NAME or "mixtral" in settings.MODEL_NAME or "gemma" in settings.MODEL_NAME or "deepseek" in settings.MODEL_NAME) else "llama-3.3-70b-versatile",
                            "messages": messages,
                            "temperature": 0.4,
                            "max_tokens": 85
                        }
                    )
                    if resp.status_code == 200:
                        raw = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                        reply_text = self._clean_llm_output(raw)
                elif provider == "gemini" and settings.GEMINI_API_KEY:
                    gemini_model = settings.MODEL_NAME if "gemini" in settings.MODEL_NAME else "gemini-2.5-flash"
                    resp = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={settings.GEMINI_API_KEY}",
                        json={
                            "contents": [{"parts": [{"text": f"{system_prompt}\n\nCandidate said: {candidate_transcript}"}]}],
                            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 85}
                        }
                    )
                    if resp.status_code == 200:
                        cands = resp.json().get("candidates", [])
                        if cands and "content" in cands[0]:
                            parts = cands[0]["content"].get("parts", [])
                            if parts:
                                raw = parts[0].get("text", "").strip()
                                reply_text = self._clean_llm_output(raw)
                else:
                    ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
                    resp = await client.post(ollama_url, json={
                        "model": settings.MODEL_NAME,
                        "messages": messages,
                        "stream": False,
                        "options": {
                            "num_predict": 85,
                            "temperature": 0.4
                        }
                    })
                    if resp.status_code == 200:
                        raw = resp.json().get("message", {}).get("content", "").strip()
                        reply_text = self._clean_llm_output(raw)
        except Exception as e:
            logger.warning(f"LLM query latency/offline ({provider} - {settings.MODEL_NAME}): {e}. Using fast adaptive generator.")

        # Check for repetition against past questions
        if reply_text:
            for pq in past_questions:
                if len(pq) > 15 and (pq.lower() in reply_text.lower() or reply_text.lower() in pq.lower()):
                    logger.info("LLM generated a repeated question. Triggering smart diversified follow-up generator.")
                    reply_text = ""
                    break

        # Intelligent adaptive fallback if LLM is offline or returned empty/repeated question
        if not reply_text or len(reply_text) < 10:
            reply_text = self._generate_fallback_question(
                candidate_transcript, last_question, current_focus_topic,
                updated_state.get("pending_topics", []), difficulty, profile_json,
                updated_state.get("unexpected_topics", []),
                past_questions=past_questions,
                turn_count=len([m for m in history if m["sender"] == "candidate"]),
                job_title=job_title
            )

        audio_url = await SpeechService.create_tts_audio(reply_text)
        self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)

        return reply_text, audio_url, False, difficulty, updated_state

    def _generate_fallback_question(
        self, candidate_answer: str, last_question: str,
        current_focus: str, pending_topics: list,
        difficulty: str, profile_json: dict,
        unexpected_topics: list,
        past_questions: list = None,
        turn_count: int = 1,
        job_title: str = "Software Engineer"
    ) -> str:
        """
        Generates a human-like conversational response (Review + Grounded Question)
        when LLM is unavailable, guaranteeing no repetition.
        """
        past = [q.lower() for q in (past_questions or [])]
        projects = profile_json.get("projects", [])
        skills = profile_json.get("skills", [])
        ans_lower = candidate_answer.lower()

        def is_new(q: str) -> bool:
            return not any(q.lower()[:30] in p or p[:30] in q.lower() for p in past)

        # 1. Technology-specific conversational reactions & follow-ups
        tech_probes = {
            "redis": (
                "That's a very sound strategy for caching in Redis to prevent database read contention.",
                "In our production services handling heavy throughput, how do you handle cache invalidation and prevent cache stampedes?"
            ),
            "postgres": (
                "Great observation regarding relational data modeling and transaction isolation in PostgreSQL.",
                "When tables grow into millions of records, how do you decide between B-Tree, BRIN, and GIN indexes for query performance?"
            ),
            "fastapi": (
                "I like how you leveraged FastAPI's asynchronous event loop and dependency injection.",
                "How do you configure connection pooling and worker concurrency to avoid blocking the event loop under heavy loads?"
            ),
            "kafka": (
                "That makes complete sense—using Kafka partitions provides great decoupling for event-driven workflows.",
                "How do you handle consumer lag, partition rebalancing, and idempotency guarantees to ensure zero duplicate processing?"
            ),
            "docker": (
                "Solid choice utilizing multi-stage container builds to keep images lightweight and secure.",
                "How do you structure environment secret management and health checks in your production Docker containers?"
            ),
            "kubernetes": (
                "Excellent point on container orchestration and automated pod scaling.",
                "How do you configure readiness and liveness probes to achieve zero-downtime rolling updates in Kubernetes?"
            ),
            "rag": (
                "Very interesting approach to contextual chunking and vector embeddings in your RAG pipeline.",
                "How do you benchmark retrieval precision and implement re-ranking to filter out hallucinations before passing context to the LLM?"
            ),
            "chromadb": (
                "Understood, vector database search latency is crucial when querying dense embeddings.",
                "How do you manage index quantization and metadata filtering in ChromaDB when scaling up the embedding dataset?"
            ),
            "llama": (
                "Great work deploying localized open-weight LLMs with optimized inference runtimes.",
                "What quantization methods and token context budgeting did you configure to keep inference latency sub-second?"
            ),
            "react": (
                "Good explanation of component state lifecycle and reactivity.",
                "How do you manage client-side state caching and memoization to prevent expensive re-renders in large web apps?"
            )
        }

        for kw, (review, probe) in tech_probes.items():
            if kw in ans_lower:
                combined = f"{review} {probe}"
                if is_new(probe):
                    return combined

        # 2. Turn-based structured progression with conversational reviews
        turn_progression = [
            (
                "Thank you for that clear overview of your background.",
                f"For our {job_title} role, could you walk me through the high-level architecture of your primary project and the key technical trade-offs you made?"
            ),
            (
                "That's a solid architectural foundation with good component separation.",
                "What was the most challenging API or data pipeline component you engineered, and how did you structure the data flow under load?"
            ),
            (
                "I appreciate how you thought through the system boundaries and caching.",
                "If our platform experienced a 50x surge in concurrent requests, where would the primary bottleneck occur, and how would you optimize it?"
            ),
            (
                "That makes good sense from a fault-tolerance and resilience perspective.",
                "How did you design automated testing, telemetry logging, and error handling across your production codebase?"
            ),
            (
                "Great reflection on navigating real-world engineering constraints.",
                "Looking back at that project, what is one major architectural decision you would redesign today with what you now know?"
            )
        ]

        for review, q in turn_progression:
            if is_new(q):
                return f"{review} {q}"

        # 3. Project-specific fallback
        if projects:
            for p in projects:
                p_title = p.get("title", "") if isinstance(p, dict) else str(p)
                if p_title:
                    cand_q = f"In your project {p_title}, how did you ensure data consistency and handle unexpected system failures?"
                    if is_new(cand_q):
                        return f"I see you engineered {p_title}. {cand_q}"

        # 4. Skill-specific fallback
        if skills:
            for s in skills:
                cand_q = f"Could you describe a real-world debugging challenge you solved using {s}?"
                if is_new(cand_q):
                    return f"You've highlighted expertise in {s}. {cand_q}"

        return "That's very helpful context. Could you describe a complex production bug or technical roadblock you diagnosed and resolved recently?"

    async def _generate_evaluation_report(self, history: list, profile_json: dict, evaluation_signals: dict) -> str:
        """
        Generates a summary/evaluation report based on the candidate's responses and evaluation signals.
        """
        prompt = f"""You are a senior technical interviewer. Generate a concise but detailed candidate evaluation summary report.
Candidate Profile: {json.dumps(profile_json)}
Evaluation Scores: {json.dumps(evaluation_signals)}

Provide a professional summary of their performance, strong areas, and potential fit for the role. Keep it structured and clear."""
        
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat",
                    json={
                        "model": settings.MODEL_NAME,
                        "messages": [{"role": "system", "content": prompt}],
                        "stream": False
                    }
                )
                if resp.status_code == 200:
                    result = resp.json()
                    content = result.get("message", {}).get("content", "").strip()
                    if content:
                        return content
        except Exception as e:
            logger.error(f"Failed to generate report via LLM: {e}")
            
        # Fallback summary report
        summary = "Candidate Evaluation Summary:\n\n"
        summary += f"Skills Evaluated: {', '.join(evaluation_signals.keys()) if evaluation_signals else 'None'}\n"
        for skill, score in evaluation_signals.items():
            summary += f"- {skill}: {score}/100\n"
        return summary
