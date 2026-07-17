import logging
import json
import requests
from backend.agents.conversational_ai.config import settings
from backend.agents.conversational_ai.schemas.state import DialogueTurn, InterviewState, SkillCoverage
from backend.agents.conversational_ai.services.difficulty_controller import DifficultyController
from backend.agents.conversational_ai.services.guardrail import GuardrailService

logger = logging.getLogger("conversational_ai.orchestrator")

# Default mock candidate profile for testing
DEFAULT_CANDIDATE_PROFILE = {
    "skills": ["Python", "FastAPI", "PostgreSQL"],
    "projects": [
        {
            "title": "Resume Screener & Parser",
            "description": "Built a parser using Docling to extract text and calculate ATS scores for candidate resumes, saving records to PostgreSQL.",
            "technologies": ["Python", "Docling", "PostgreSQL"]
        },
        {
            "title": "Centralized Multi-Agent Gateway",
            "description": "Implemented a FastAPI orchestrator gateway to route chat transcriptions and evaluations across background workers.",
            "technologies": ["Python", "FastAPI", "Docker"]
        }
    ]
}

class InterviewOrchestrator:
    """
    Coordinates the dialogue, updates state, adjusts difficulty, and checks guardrails.
    """

    SYSTEM_INTERVIEWER_PROMPT = """You are a senior technical interviewer conducting a live voice interview.

STRICT RULES:
1. Ask EXACTLY ONE short question. Never ask multiple questions.
2. NEVER summarize, explain, or describe the candidate's resume or projects. Do NOT say "I see you worked on...", "Your resume shows...", "Based on your experience...", or "According to your profile...".
3. Do NOT output labels like "Question:", "Follow-up:", or "Interviewer:".
4. Ask about SPECIFIC architecture decisions, trade-offs, debugging strategies, or technical challenges from their projects.
5. Build your question from the candidate's LAST answer. React to what they said.
6. Keep your total response under 3 sentences.

Target Skill: {skill}
Difficulty: {difficulty}/5

Candidate's Project:
- Title: {project_title}
- Tech: {project_description}

Ask ONE focused technical question about this project. Do NOT explain the project back to them."""

    @classmethod
    def initialize_session(cls, session_id: str, candidate_id: str, candidate_profile: dict = None) -> InterviewState:
        """
        Initializes a new interview session state.
        """
        profile = candidate_profile or DEFAULT_CANDIDATE_PROFILE
        state = InterviewState(
            session_id=session_id,
            candidate_id=candidate_id,
            current_difficulty=3,
            current_question_index=0
        )
        
        # Initialize skill coverage tracking
        for skill in profile.get("skills", []):
            state.skill_coverage[skill] = SkillCoverage(skill_name=skill)
            
        logger.info(f"Initialized interview session {session_id} for candidate {candidate_id}")
        return state

    @classmethod
    def get_candidate_profile(cls, candidate_id: str) -> dict:
        """
        Helper to fetch candidate profile. In a full system, this would query CandidateProfile DB table.
        """
        return DEFAULT_CANDIDATE_PROFILE

    @classmethod
    def generate_next_question(cls, state: InterviewState, profile: dict) -> str:
        """
        Decides which skill to assess next and generates a targeted project-related question.
        """
        skills = profile.get("skills", [])
        projects = profile.get("projects", [])
        
        if not skills:
            state.interview_complete = True
            return cls.get_closing_message()
            
        # Determine current target skill
        # We rotate skills based on question index
        target_skill = skills[state.current_question_index % len(skills)]
        state.current_skill = target_skill
        
        # Find a project matching the target skill, or default to the first project
        target_project = projects[0] if projects else {"title": "General Experience", "description": "General software engineering projects"}
        for p in projects:
            if target_skill.lower() in [tech.lower() for tech in p.get("technologies", [])]:
                target_project = p
                break
                
        system_content = cls.SYSTEM_INTERVIEWER_PROMPT.format(
            skill=target_skill,
            difficulty=state.current_difficulty,
            project_title=target_project.get("title", ""),
            project_description=target_project.get("description", "")
        )
        
        # Build chat history dynamically to feed context to Ollama
        messages = [{"role": "system", "content": system_content}]
        for turn in state.chat_history:
            # We map interviewer to assistant and candidate to user
            role = "assistant" if turn.speaker == "interviewer" else "user"
            messages.append({"role": role, "content": turn.text})
            
        ollama_payload = {
            "model": settings.MODEL_NAME,
            "messages": messages,
            "stream": False
        }
        
        ollama_api_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
        
        try:
            logger.info(f"Generating question for skill: {target_skill} (Difficulty: {state.current_difficulty})")
            response = requests.post(ollama_api_url, json=ollama_payload, timeout=20)
            response.raise_for_status()
            
            result = response.json()
            question = result.get("message", {}).get("content", "").strip()
            
            # Post-process cleanup of any accidental internal annotations/headings
            question = cls._clean_output(question)
            
            # Record the question to state
            state.question_history.append({
                "question": question,
                "skill": target_skill,
                "difficulty": state.current_difficulty,
                "scores": {}
            })
            
            return question
            
        except Exception as e:
            logger.error(f"Failed to generate question via Ollama: {e}")
            fallback_questions = {
                "Python": "Can you describe how you managed dependencies and virtual environments in your project?",
                "FastAPI": "How did you set up route validation and handle errors in your FastAPI gateway?",
                "PostgreSQL": "What database indexing strategies did you implement in PostgreSQL for text extraction?"
            }
            fallback = fallback_questions.get(target_skill, f"Could you tell me more about how you utilized {target_skill} in your projects?")
            state.question_history.append({
                "question": fallback,
                "skill": target_skill,
                "difficulty": state.current_difficulty,
                "scores": {}
            })
            return fallback

    @classmethod
    def _clean_output(cls, text: str) -> str:
        """Clean LLM output of leaked labels and meta-commentary."""
        blocked_prefixes = [
            "next step:", "candidate answer:", "focus area:", "internal analysis:",
            "evaluation:", "reasoning:", "notes:", "question:", "answer:", "feedback:",
            "difficulty level:", "stage:", "objective:", "interviewer:",
            "based on the resume", "based on their resume", "from the resume",
            "according to the resume", "the candidate's resume shows",
            "the resume mentions", "looking at the resume", "i can see from",
            "i notice from your resume", "your resume shows", "your resume mentions",
            "i see you worked on", "i see that you", "based on your experience",
            "according to your profile"
        ]

        cleaned_lines = []
        for line in text.split("\n"):
            lower_line = line.lower().strip()
            if any(lower_line.startswith(prefix) for prefix in blocked_prefixes):
                continue
            stripped = line.strip()
            if stripped.startswith("Interviewer:"):
                stripped = stripped.replace("Interviewer:", "", 1).strip()
            if stripped:
                cleaned_lines.append(stripped)

        result = " ".join(cleaned_lines).strip()
        result = result.replace("```text", "").replace("```", "").replace("**", "").strip()
        if result.startswith('"') and result.endswith('"'):
            result = result[1:-1].strip()
        return result

    @classmethod
    def evaluate_response_directly(cls, question: str, candidate_answer: str, rubric: str) -> dict:
        """
        Directly queries the technical evaluation logic (or calls Akshya's running endpoint).
        """
        # Call Akshya's endpoint locally if available, otherwise call LLM directly
        eval_payload = {
            "session_id": "temp-eval",
            "question": question,
            "candidate_answer": candidate_answer,
            "grading_rubric": rubric
        }
        
        # Try evaluating via Akshya's server (port 8000 /health) or call Ollama directly
        try:
            # Check Akshya's endpoint or evaluate via direct Ollama prompt
            eval_url = "http://localhost:8000/api/v1/eval/technical"
            response = requests.post(eval_url, json=eval_payload, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data.get("criteria", {"correctness": 50, "depth": 50, "reasoning": 50})
        except Exception:
            pass
            
        # Fallback evaluator using Ollama
        eval_prompt = f"""You are a grading assistant. Evaluate the candidate's answer based on correctness, depth, and reasoning (each 0-100).
Question: {question}
Candidate Answer: {candidate_answer}
Rubric: {rubric}

Respond with a raw JSON object:
{{
  "correctness": float,
  "depth": float,
  "reasoning": float
}}"""
        
        try:
            ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
            res = requests.post(ollama_url, json={
                "model": settings.MODEL_NAME,
                "messages": [{"role": "user", "content": eval_prompt}],
                "stream": False,
                "format": "json"
            }, timeout=15)
            content = res.json().get("message", {}).get("content", "")
            return json.loads(content.strip())
        except Exception:
            return {"correctness": 60, "depth": 50, "reasoning": 55}

    @classmethod
    def process_candidate_turn(cls, state: InterviewState, candidate_answer: str) -> tuple:
        """
        Processes a single conversation turn from the candidate.
        Returns a tuple: (reply_text, next_step_ready)
        """
        if state.interview_complete:
            return cls.get_closing_message(), True

        current_q_idx = len(state.question_history) - 1
        if current_q_idx < 0:
            # Safeguard if no question has been asked yet
            return "Let's start the interview. Are you ready?", False
            
        current_q_data = state.question_history[current_q_idx]
        current_question = current_q_data["question"]
        current_skill = current_q_data["skill"]
        
        # 1. Add turn to chat history
        state.chat_history.append(DialogueTurn(speaker="candidate", text=candidate_answer))
        
        # 2. Run Guardrail check
        is_vague, is_insufficient, guardrail_reply = GuardrailService.process_guardrail(
            state, current_question, candidate_answer
        )
        
        if is_vague:
            if is_insufficient:
                # 2nd strike: mark as insufficient, record score of 0, and advance
                state.chat_history.append(DialogueTurn(speaker="interviewer", text=guardrail_reply, is_insufficient=True))
                current_q_data["scores"] = {"correctness": 0, "depth": 0, "reasoning": 0}
                
                # Decrement difficulty due to weak response
                state.current_difficulty = DifficultyController.adjust_difficulty(
                    state.current_difficulty, current_q_data["scores"]
                )
                
                state.current_question_index += 1
                return guardrail_reply, True
            else:
                # 1st strike: ask for clarification (do not advance question)
                state.chat_history.append(DialogueTurn(speaker="interviewer", text=guardrail_reply, is_vague=True))
                return guardrail_reply, False
                
        # 3. Substantive Answer: Evaluate & Score
        rubric = f"Assessing skill: {current_skill} in the context of the project. Look for specific technical terms and concrete implementation details."
        scores = cls.evaluate_response_directly(current_question, candidate_answer, rubric)
        current_q_data["scores"] = scores
        
        # 4. Update skill coverage statistics
        cov = state.skill_coverage[current_skill]
        cov.questions_asked += 1
        cov.correctness_sum += scores.get("correctness", 0.0)
        cov.depth_sum += scores.get("depth", 0.0)
        cov.reasoning_sum += scores.get("reasoning", 0.0)
        
        # 5. Adjust difficulty
        state.current_difficulty = DifficultyController.adjust_difficulty(
            state.current_difficulty, scores
        )
        
        # 6. Advance index
        state.current_question_index += 1
        
        # Check if interview is complete (e.g. asked 3 questions)
        # You can change the limit here (e.g., 3 questions for quick test)
        if state.current_question_index >= 3:
            state.interview_complete = True
            closing = cls.get_closing_message()
            state.chat_history.append(DialogueTurn(speaker="interviewer", text=closing))
            return closing, True
            
        return None, True

    @classmethod
    def get_closing_message(cls) -> str:
        return (
            "Thank you so much for completing the technical interview! Your responses and audio transcripts "
            "have been successfully submitted. Based on your interview performance, the HR team will review the "
            "comprehensive scorecard and send you an email detailing the status of your application shortly. Have a great day!"
        )
