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
        
        # If >= 10 candidate turns and all core competencies are covered, conclude naturally
        if turn_count >= 10:
            logger.info("Maximum interview turns reached (10). Concluding session naturally.")
            return {}, True

        current_focus = current_memory.get("current_focus_topic", current_memory.get("current_stage", "Core Technologies"))
        topics_covered = current_memory.get("topics_covered", [])
        pending_topics = current_memory.get("pending_topics", [])

        # Fast heuristic / LLM evaluation of answer quality & unexpected mentions
        prompt = f"""You are an expert technical interviewer evaluating a candidate's answer during a live voice screening.
Assess the candidate's response against the last question, identify any unexpected technologies mentioned, update competency signals, and determine if the current topic is complete.

Last AI Question: "{last_question}"
Candidate Answer: "{candidate_answer}"
Currently Discussing Topic: "{current_focus}"
Already Covered Topics: {json.dumps(topics_covered)}
Still Missing / Pending Topics: {json.dumps(pending_topics)}
Current Scores: {json.dumps(current_memory.get('evaluation_signals', {}))}

Output ONLY a JSON object matching this exact structure:
{{
  "score_updates": {{"Skill or Competency Name": 85.0}},
  "strong_areas_added": ["list of demonstrated strong skills"],
  "weak_areas_added": ["list of struggling skills if any"],
  "unexpected_topics_mentioned": ["any unexpected tool or solution candidate mentioned like Qdrant, Redis Streams, etc."],
  "difficulty_level": "Increased" | "Normal" | "Decreased",
  "topic_completed": "Exact name of topic if fully evaluated and ready to transition, else null",
  "ready_to_conclude": false
}}

Rules:
- If the candidate gives a detailed, architecturally sound explanation (e.g. trade-offs, scaling, failure handling), set difficulty_level to "Increased" (probe architecture/scaling next) and add to strong_areas.
- If the candidate struggles, says they don't know, or gives a very brief answer, set difficulty_level to "Decreased" (ask simpler hint/question next) and add to weak_areas.
- If the candidate mentions an unexpected technology or approach not directly asked, include it in unexpected_topics_mentioned so the interviewer can explore it next.
- If the current topic has been deeply explored across 2+ turns, return topic_completed as "{current_focus}".
- If all core competencies and projects from pending_topics are evaluated, set ready_to_conclude to true.
Respond ONLY with the JSON object.
"""

        try:
            ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/generate"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(ollama_url, json={
                    "model": settings.MODEL_NAME,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                })
                if resp.status_code == 200:
                    res_json = resp.json()
                    raw_text = res_json.get("response", "").strip()
                    if not raw_text and res_json.get("thinking"):
                        raw_text = res_json.get("thinking", "").strip()

                    # Strip markdown code fences if present
                    if raw_text.startswith("```"):
                        lines = raw_text.split("\n")
                        if lines[0].startswith("```"):
                            lines = lines[1:]
                        if lines and lines[-1].strip().startswith("```"):
                            lines = lines[:-1]
                        raw_text = "\n".join(lines).strip()

                    data = json.loads(raw_text or "{}")
                    
                    updates = {
                        "evaluation_signals": data.get("score_updates", {}),
                        "strong_areas": data.get("strong_areas_added", []),
                        "weak_areas": data.get("weak_areas_added", []),
                        "unexpected_topics": data.get("unexpected_topics_mentioned", []),
                        "difficulty_level": data.get("difficulty_level", "Normal")
                    }
                    if data.get("topic_completed"):
                        updates["topic_completed"] = data["topic_completed"]
                        updates["topics_covered"] = [data["topic_completed"]]

                    should_conclude = data.get("ready_to_conclude", False) or (turn_count >= 9 and len(pending_topics) == 0)
                    return updates, should_conclude
        except Exception as e:
            logger.warning(f"Remote evaluation loop check failed or timed out: {e}. Using intelligent local heuristics.")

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

        should_conclude = (turn_count >= 8 and len(pending_topics) <= 1)
        return updates, should_conclude
