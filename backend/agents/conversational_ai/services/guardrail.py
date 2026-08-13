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

    @classmethod
    def check_unrelated_response(cls, candidate_answer: str) -> dict:
        """
        Checks if candidate response is unrelated/off-topic to the professional technical interview.
        """
        ans_clean = candidate_answer.strip().strip(".").strip()
        ans_lower = ans_clean.lower()
        
        # Fast path for common greetings
        greetings = {"hello", "hi", "hey", "good morning", "good afternoon", "good evening", "how are you", "hello there", "hi there"}
        if ans_lower in greetings or any(g == ans_lower for g in greetings):
            return {"is_unrelated": False, "unrelated_topic": "", "category": "topic"}

        # Simple common countries list for instant/fallback detection
        common_regions = {
            "pakistan", "india", "bangladesh", "nepal", "sri lanka", "china", "usa", "america", 
            "united states", "canada", "uk", "united kingdom", "germany", "france", "australia", 
            "japan", "russia", "brazil", "mexico", "egypt", "south africa", "singapore", "malaysia"
        }
        
        # Fast path for country names
        words = ans_lower.split()
        if len(words) <= 6:
            for w in words:
                w_clean = w.strip(",.?!")
                if w_clean in common_regions:
                    orig_topic = ans_clean
                    for orig_w in candidate_answer.split():
                        if orig_w.strip(",.?!").lower() == w_clean:
                            orig_topic = orig_w.strip(",.?!")
                            break
                    return {
                        "is_unrelated": True,
                        "unrelated_topic": orig_topic,
                        "category": "region"
                    }

        # Query the LLM classifier for complex off-topic responses
        system_prompt = """You are an expert technical interviewer. Analyze the candidate's latest answer in the context of a technical/professional job interview.
    
Determine if the candidate's response is completely off-topic or unrelated to the interview question, the resume, or professional experience (e.g., they mention a random country, food, hobby, or non-professional topic instead of addressing the question).

Examples of unrelated:
- Candidate answers "Pakistan" when asked about their tech stack.
- Candidate answers "I like eating pizza" when asked about projects.
- Candidate answers "What is the weather today?"

If the response is unrelated, set "is_unrelated" to true, extract the main topic of their response in "unrelated_topic" (e.g., "Pakistan", "pizza", "weather"), and determine the "category" (use "region" for countries/cities/geographical areas, or "topic" for others).
If the response is related to the interview, technical skills, or professional experience, set "is_unrelated" to false.

Respond ONLY with a raw JSON object. Do not include markdown formatting, backticks, or extra text.
{
  "is_unrelated": bool,
  "unrelated_topic": string,
  "category": "region" | "topic"
}"""

        ollama_payload = {
            "model": settings.MODEL_NAME,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Candidate's Answer: {candidate_answer}"}
            ],
            "stream": False,
            "format": "json"
        }
        
        ollama_api_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
        
        try:
            logger.info(f"Querying off-topic classifier at {ollama_api_url}")
            response = requests.post(ollama_api_url, json=ollama_payload, timeout=10)
            response.raise_for_status()
            
            result = response.json()
            content_str = result.get("message", {}).get("content", "")
            
            parsed_result = json.loads(content_str.strip())
            is_unrelated = bool(parsed_result.get("is_unrelated", False))
            unrelated_topic = parsed_result.get("unrelated_topic", "").strip()
            category = parsed_result.get("category", "topic").strip().lower()
            if category not in ("region", "topic"):
                category = "topic"
                
            return {
                "is_unrelated": is_unrelated,
                "unrelated_topic": unrelated_topic,
                "category": category
            }
        except Exception as e:
            logger.error(f"Failed to check off-topic via Ollama: {e}")
            return {"is_unrelated": False, "unrelated_topic": "", "category": "topic"}
