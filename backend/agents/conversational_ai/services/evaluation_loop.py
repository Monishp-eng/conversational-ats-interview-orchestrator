import logging
import json
from typing import Dict, Any, Tuple
import httpx
from backend.agents.conversational_ai.config import settings

logger = logging.getLogger(__name__)

class ContinuousEvaluationLoop:
    """
    Continuous scoring loop and adaptive difficulty analyzer.
    After every turn:
    1. Evaluates candidate's last answer against resume competencies & rubrics.
    2. Updates scores for Python, Docker, Kubernetes, RAG, System Design, Problem Solving, Communication.
    3. Adjusts adaptive difficulty level:
       - High scores (> 80) -> Increase difficulty (probe deeper, scale to 100M users, edge cases)
       - Low scores (< 60) -> Decrease difficulty (ask hints, simplify follow-up)
    4. Determines if all competencies are sufficiently evaluated -> should_conclude = True.
    """
    async def evaluate_turn(
        self,
        candidate_answer: str,
        last_question: str,
        current_memory: Dict[str, Any],
        profile_skills: list[str]
    ) -> Tuple[Dict[str, Any], bool]:
        """
        Runs evaluation analysis and returns (memory_updates, should_conclude).
        """
        turn_count = len([m for m in current_memory.get("conversation_history", []) if m["sender"] == "candidate"])
        
        # If >= 6 candidate turns, conclude naturally to keep the interview to exactly 5-6 questions overall
        if turn_count >= 6:
            logger.info("Maximum interview turns reached (6). Concluding session naturally.")
            return {}, True

        current_focus = current_memory.get("current_focus_topic", current_memory.get("current_stage", "Core Technologies"))
        topics_covered = current_memory.get("topics_covered", [])
        pending_topics = current_memory.get("pending_topics", [])

        # Fast heuristic / LLM evaluation of answer quality & unexpected mentions
        skills_list = json.dumps(profile_skills) if profile_skills else '["General Technical Skills"]'
        example_skill = profile_skills[0] if profile_skills else "Python"
        prompt = f"""You are an expert technical interviewer evaluating a candidate's answer during a live voice screening.
Assess the candidate's response against the last question, update competency signals, and determine if the current topic is complete.

Last AI Question: "{last_question}"
Candidate Answer: "{candidate_answer}"
Currently Discussing Topic: "{current_focus}"
Candidate Profile Skills: {skills_list}
Already Covered Topics: {json.dumps(topics_covered)}
Still Missing / Pending Topics: {json.dumps(pending_topics)}
Current Scores: {json.dumps(current_memory.get('evaluation_signals', {}))}

Output ONLY a JSON object matching this exact structure:
{{
  "score_updates": {{"{example_skill}": 85.0}},
  "strong_areas_added": ["list of demonstrated strong skills from Candidate Profile Skills"],
  "weak_areas_added": ["list of struggling skills if any from Candidate Profile Skills"],
  "difficulty_level": "Increased" | "Normal" | "Decreased",
  "topic_completed": "Exact name of topic if fully evaluated and ready to transition, else null",
  "ready_to_conclude": false
}}

CRITICAL RULES FOR score_updates:
- The keys in "score_updates" MUST be actual skill names from the Candidate Profile Skills list above (e.g., "{example_skill}").
- Do NOT use generic placeholders like "Skill or Competency Name" or "Skill" — always use the real skill name.
- Score each skill between 0 and 100 based on the candidate's demonstrated knowledge.

Other Rules:
- If the candidate gives a detailed, architecturally sound explanation (e.g. trade-offs, scaling, failure handling), set difficulty_level to "Increased" (probe architecture/scaling next) and add to strong_areas.
- If the candidate struggles, says they don't know, or gives a very brief answer, set difficulty_level to "Decreased" (ask simpler hint/question next) and add to weak_areas.
- If the current topic has been deeply explored across 2+ turns, return topic_completed as "{current_focus}".
- If all core competencies and projects from pending_topics are evaluated, set ready_to_conclude to true.
Respond ONLY with the JSON object.
"""

        # Try to run the actual LLM turn evaluation using remote model
        llm_success = False
        updates = {}
        try:
            ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(ollama_url, json={
                    "model": settings.MODEL_NAME,
                    "messages": [{"role": "system", "content": prompt}],
                    "stream": False,
                    "format": "json"
                })
                if resp.status_code == 200:
                    raw = resp.json().get("message", {}).get("content", "").strip()
                    data = json.loads(raw)
                    
                    difficulty_val = data.get("difficulty_level", "Normal")
                    if difficulty_val not in ("Increased", "Normal", "Decreased"):
                        difficulty_val = "Normal"
                        
                    updates = {
                        "difficulty_level": difficulty_val,
                        "topic_completed": data.get("topic_completed"),
                    }
                    if "score_updates" in data and isinstance(data["score_updates"], dict):
                        # Filter out placeholder keys that the LLM may have copied from the example
                        placeholder_keys = {"skill or competency name", "skill", "competency", "competency name", "skill name"}
                        updates["evaluation_signals"] = {
                            str(k): float(v) for k, v in data["score_updates"].items()
                            if str(k).strip().lower() not in placeholder_keys
                        }
                    if "strong_areas_added" in data and isinstance(data["strong_areas_added"], list):
                        updates["strong_areas"] = [str(x) for x in data["strong_areas_added"]]
                    if "weak_areas_added" in data and isinstance(data["weak_areas_added"], list):
                        updates["weak_areas"] = [str(x) for x in data["weak_areas_added"]]
                    
                    llm_success = True
                    logger.info(f"LLM turn evaluation succeeded: {updates}")
        except Exception as e:
            logger.warning(f"Ollama turn evaluation failed: {e}. Falling back to heuristics.")

        if not llm_success:
            # Local intelligent fallback heuristic evaluation if LLM times out
            updates = {}
            ans_len = len(candidate_answer.split())
            current_diff = current_memory.get("difficulty_level", "Normal")
            
            # Detect unexpected technologies by keyword scanning
            unexpected = []
            known_keywords = ["qdrant", "redis streams", "pinecone", "faiss", "kafka", "clickhouse", "graphql", "grpc", "ray", "langchain", "llama_index", "vllm"]
            lower_ans = candidate_answer.lower()
            for kw in known_keywords:
                if kw in lower_ans and kw not in last_question.lower():
                    unexpected.append(kw.title())
            if unexpected:
                updates["unexpected_topics"] = unexpected
    
            if ans_len > 35:
                # Good detailed answer -> Increase difficulty
                updates["difficulty_level"] = "Increased" if current_diff == "Normal" else "Normal"
                if profile_skills and turn_count <= len(profile_skills):
                    sk = profile_skills[min(turn_count - 1, len(profile_skills) - 1)]
                    updates["strong_areas"] = [sk]
                    updates["evaluation_signals"] = {sk: 85.0}
            elif ans_len < 10:
                # Short / struggling answer -> Decrease difficulty
                updates["difficulty_level"] = "Decreased"
                if profile_skills and turn_count <= len(profile_skills):
                    sk = profile_skills[min(turn_count - 1, len(profile_skills) - 1)]
                    updates["weak_areas"] = [sk]
                    updates["evaluation_signals"] = {sk: 55.0}
            else:
                updates["difficulty_level"] = "Normal"
    
            # Advance topic every 2 candidate turns in local mode
            if turn_count > 0 and turn_count % 2 == 0 and current_focus != "Introduction":
                updates["topic_completed"] = current_focus
                updates["topics_covered"] = [current_focus]
    
        # Require at least 5 candidate turns before concluding naturally
        should_conclude = (turn_count >= 5)
        return updates, should_conclude
