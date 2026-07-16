import logging
import json
import requests
from backend.agents.conversational_ai.config import settings

logger = logging.getLogger("conversational_ai.guardrail")

class GuardrailService:
    """
    Checks candidate responses for vagueness, evasiveness, or off-topic content.
    Implements a 1-strike warning system before marking an answer as insufficient.
    """

    SYSTEM_CLASSIFIER_PROMPT = """You are an expert technical interviewer. Analyze the candidate's answer to the given question and classify it.

An answer is "substantive" if:
- It directly addresses the question.
- It contains specific technical details, APIs, tools, concepts, or concrete experiences (e.g. naming PostgreSQL, describing index creation, explaining event loops).

An answer is "vague" if:
- It uses generalities, fluff, or hand-waving (e.g. "I have worked with databases before", "I did some coding in python").
- It avoids giving specific details or answers "I don't know" or "I'm not sure" without trying.
- It is completely off-topic or evasive.

Respond with a raw JSON object. Do not include markdown formatting, backticks, or extra text. The JSON object must strictly match this schema:
{
  "classification": "substantive" or "vague",
  "reason": "Short explanation of the classification."
}"""

    @classmethod
    def check_response_vagueness(cls, question: str, candidate_answer: str) -> dict:
        """
        Queries the Ollama server to classify the answer as either 'substantive' or 'vague'.
        """
        user_content = (
            f"Question: {question}\n"
            f"Candidate's Answer: {candidate_answer}\n"
        )
        
        ollama_payload = {
            "model": settings.MODEL_NAME,
            "messages": [
                {"role": "system", "content": cls.SYSTEM_CLASSIFIER_PROMPT},
                {"role": "user", "content": user_content}
            ],
            "stream": False,
            "format": "json"
        }
        
        ollama_api_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
        
        try:
            logger.info(f"Querying guardrail classifier at {ollama_api_url}")
            response = requests.post(ollama_api_url, json=ollama_payload, timeout=15)
            response.raise_for_status()
            
            result = response.json()
            content_str = result.get("message", {}).get("content", "")
            
            parsed_result = json.loads(content_str.strip())
            classification = parsed_result.get("classification", "substantive").lower()
            reason = parsed_result.get("reason", "")
            
            logger.info(f"Guardrail classification: {classification} (Reason: {reason})")
            return {
                "classification": "vague" if "vague" in classification else "substantive",
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Failed to check vagueness via Ollama: {e}. Defaulting to substantive.")
            # Fallback to substantive to avoid blocking the interview flow
            return {"classification": "substantive", "reason": "Fallback due to connection error"}
            
    @classmethod
    def process_guardrail(cls, state, question: str, candidate_answer: str) -> tuple:
        """
        Main guardrail processing logic.
        Updates state and returns (is_vague, is_insufficient, reply_text).
        If the answer is vague:
          - First time: request clarification.
          - Second time: proceed to the next question.
        """
        check = cls.check_response_vagueness(question, candidate_answer)
        
        if check["classification"] == "vague":
            state.vagueness_warnings_count += 1
            logger.warning(f"Vague answer detected. Warning count: {state.vagueness_warnings_count}")
            
            if state.vagueness_warnings_count == 1:
                reply_text = (
                    "I notice your answer is a bit general. Could you go into more technical detail or "
                    "provide a specific example from your experience or projects?"
                )
                return True, False, reply_text
            else:
                # 2nd strike: skip question and mark as insufficient
                reply_text = "Understood. Let's move on to the next topic."
                # Reset warning count for the next question
                state.vagueness_warnings_count = 0
                return True, True, reply_text
                
        # Substantive answer, reset vagueness warning count
        state.vagueness_warnings_count = 0
        return False, False, None
