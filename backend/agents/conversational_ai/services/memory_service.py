import logging
import json
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.shared.models.db_models import InterviewSession, InterviewPlan, CandidateProfile, Message
from backend.shared.database.connection import get_redis

logger = logging.getLogger(__name__)

class MemoryService:
    """
    Manages structured interview memory across turns.
    Stores and retrieves:
    - AI Question & Candidate Answer history
    - Detected Skills & Competencies
    - Weak Areas & Strong Areas
    - Topics Covered & Pending Topics
    - Evaluation Signals & Scores
    - Adaptive Difficulty state
    """
    def __init__(self, db: Session):
        self.db = db
        self.redis = get_redis()

    def _get_cache_key(self, session_id: str) -> str:
        return f"interview_memory:{session_id}"

    def get_memory_state(self, session_id: str) -> Dict[str, Any]:
        """Load current structured memory state for the session."""
        # 1. Try Redis/cache
        cached = self.redis.get(self._get_cache_key(session_id))
        if cached:
            try:
                state = json.loads(cached)
                # Ensure all dynamic buckets exist
                if "topics_covered" not in state: state["topics_covered"] = []
                if "pending_topics" not in state: state["pending_topics"] = []
                if "current_focus_topic" not in state: state["current_focus_topic"] = state.get("current_stage", "Career Walkthrough & Core Technologies")
                if "unexpected_topics" not in state: state["unexpected_topics"] = []
                return state
            except Exception as e:
                logger.warning(f"Error decoding cached memory: {e}")

        # 2. Build or initialize from database
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        plan = self.db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
        messages = self.db.query(Message).filter(Message.session_id == session_id).order_by(Message.created_at.asc()).all()

        current_stage = "Career Walkthrough & Core Technologies"
        current_focus_topic = "Career Walkthrough & Core Technologies"
        pending_topics = []
        topics_covered = []
        detected_skills = []
        projects_to_explore = []

        # Load profile skills if available
        if session and session.candidate_id:
            profile = self.db.query(CandidateProfile).filter(CandidateProfile.candidate_id == session.candidate_id).first()
            if profile and profile.profile_json:
                detected_skills = profile.profile_json.get("skills", [])
                raw_projs = profile.profile_json.get("projects", [])
                for p in raw_projs:
                    if isinstance(p, dict) and p.get("title"):
                        projects_to_explore.append(p.get("title"))
                    elif isinstance(p, str):
                        projects_to_explore.append(p)

        if plan and plan.steps_order_json:
            plan_data = plan.steps_order_json
            if isinstance(plan_data, dict):
                # Extract competencies and projects from RAG-grounded plan
                for comp in plan_data.get("competencies", []):
                    if isinstance(comp, dict) and comp.get("domain"):
                        pending_topics.append(comp["domain"])
                for proj in plan_data.get("projects_to_explore", []):
                    if isinstance(proj, dict) and proj.get("name"):
                        pending_topics.append(f"Project: {proj['name']}")
                steps = plan_data.get("steps", [])
                idx = plan.current_step_index or 0
                if isinstance(steps, list) and len(steps) > 0:
                    first_step = steps[idx] if idx < len(steps) else steps[0]
                    if isinstance(first_step, dict):
                        current_stage = first_step.get("focus_area", current_stage)
                        current_focus_topic = first_step.get("focus_area", current_stage)
                    elif isinstance(first_step, str):
                        current_stage = first_step
                        current_focus_topic = first_step
            elif isinstance(plan_data, list):
                # Legacy or list steps
                steps = plan_data
                idx = plan.current_step_index or 0
                for s in steps:
                    if isinstance(s, dict):
                        pending_topics.append(s.get("focus_area", "Technical Topic"))
                    elif isinstance(s, str):
                        pending_topics.append(s)
                if idx < len(steps):
                    st = steps[idx]
                    current_stage = st.get("focus_area") if isinstance(st, dict) else st
                    current_focus_topic = current_stage

        if not pending_topics:
            pending_topics = [
                "Backend Engineering & API Design",
                "Distributed Systems & Data Consistency",
                "Cloud Infrastructure & Kubernetes",
                "AI/ML Systems & RAG Pipelines",
                "System Design & Scalability Trade-offs",
                "Behavioral & Leadership Scenarios"
            ]
            if projects_to_explore:
                for pj in projects_to_explore:
                    pending_topics.insert(1, f"Project Deep Dive: {pj}")

        # Reconstruct conversation history
        history = []
        for m in messages:
            history.append({
                "sender": m.sender,
                "content": m.content
            })

        # Remove current_focus_topic from pending if present
        if current_focus_topic in pending_topics:
            pending_topics.remove(current_focus_topic)

        state = {
            "session_id": session_id,
            "current_stage": current_stage,
            "current_focus_topic": current_focus_topic,
            "topics_covered": topics_covered,
            "pending_topics": pending_topics,
            "detected_skills": detected_skills,
            "projects_to_explore": projects_to_explore,
            "unexpected_topics": [],
            "strong_areas": [],
            "weak_areas": [],
            "evaluation_signals": {s: 50.0 for s in detected_skills[:6]}, # baseline scores
            "difficulty_level": "Normal",
            "conversation_history": history
        }

        self.save_memory_state(session_id, state)
        return state

    def save_memory_state(self, session_id: str, state: Dict[str, Any]) -> None:
        """Persist structured memory state across turns."""
        try:
            self.redis.setex(self._get_cache_key(session_id), 86400, json.dumps(state))
        except Exception as e:
            logger.error(f"Failed to cache memory state: {e}")

    def add_turn_message(self, session_id: str, sender: str, content: str, audio_url: Optional[str] = None) -> None:
        """Append message to DB and update structured history."""
        msg = Message(
            session_id=session_id,
            sender=sender,
            content=content,
            audio_url=audio_url
        )
        self.db.add(msg)
        self.db.commit()

        state = self.get_memory_state(session_id)
        state["conversation_history"].append({
            "sender": sender,
            "content": content
        })
        self.save_memory_state(session_id, state)

    def update_evaluation_signals(self, session_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Update scores, strong/weak areas, difficulty level, and topics covered vs pending."""
        state = self.get_memory_state(session_id)
        if "evaluation_signals" in updates and isinstance(updates["evaluation_signals"], dict):
            state["evaluation_signals"].update(updates["evaluation_signals"])
        
        if "strong_areas" in updates and isinstance(updates["strong_areas"], list):
            for sa in updates["strong_areas"]:
                if sa not in state["strong_areas"]:
                    state["strong_areas"].append(sa)
                if sa in state["weak_areas"]:
                    state["weak_areas"].remove(sa)
        
        if "weak_areas" in updates and isinstance(updates["weak_areas"], list):
            for wa in updates["weak_areas"]:
                if wa not in state["weak_areas"] and wa not in state["strong_areas"]:
                    state["weak_areas"].append(wa)
        
        if "difficulty_level" in updates:
            state["difficulty_level"] = updates["difficulty_level"]
        
        if "unexpected_topics" in updates and isinstance(updates["unexpected_topics"], list):
            for ut in updates["unexpected_topics"]:
                if ut not in state["unexpected_topics"]:
                    state["unexpected_topics"].append(ut)

        # Handle topic transition
        if updates.get("topic_completed") or updates.get("topics_covered"):
            completed_list = updates.get("topics_covered", [])
            if updates.get("topic_completed") and updates.get("topic_completed") not in completed_list:
                completed_list.append(updates.get("topic_completed"))
            
            for tc in completed_list:
                if tc not in state["topics_covered"]:
                    state["topics_covered"].append(tc)
                if tc in state["pending_topics"]:
                    state["pending_topics"].remove(tc)
                if tc == state["current_focus_topic"]:
                    # Advance the plan's step index in the database
                    plan = self.db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
                    if plan:
                        plan.current_step_index = (plan.current_step_index or 0) + 1
                        self.db.commit()
                        logger.info(f"DB InterviewPlan step advanced. Session: {session_id}, New Step Index: {plan.current_step_index}")
                    
                    if state["pending_topics"]:
                        # Transition to next logical focus topic
                        next_topic = state["pending_topics"].pop(0)
                        state["current_focus_topic"] = next_topic
                        state["current_stage"] = next_topic

        if "current_stage" in updates and updates["current_stage"]:
            state["current_stage"] = updates["current_stage"]
        if "current_focus_topic" in updates and updates["current_focus_topic"]:
            state["current_focus_topic"] = updates["current_focus_topic"]

        self.save_memory_state(session_id, state)
        return state
