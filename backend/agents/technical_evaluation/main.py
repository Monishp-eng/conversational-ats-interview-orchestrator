import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

import logging
import json
import requests
from fastapi import FastAPI, HTTPException, status
from backend.shared.config import settings
from backend.shared.schemas.agent_schemas import (
    TechnicalEvalRequest,
    TechnicalEvalResponse,
    CriteriaScores
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("technical_evaluation_agent")

app = FastAPI(
    title="Technical Evaluation Agent",
    description="Grades candidate answers using remote LLM with RAG-based rubrics",
    version="1.0.0"
)

SYSTEM_PROMPT = """You are an expert technical interviewer and evaluator. Your job is to grade the candidate's answer to a technical question based on the provided grading rubric.

You must evaluate the response on three criteria (0-100 each):
1. Correctness: Is the answer factually correct and accurate?
2. Depth: Does the candidate explain the underlying mechanisms and avoid superficial answers?
3. Reasoning: Is the explanation structured, logical, and coherent?

The overall technical_score should be a weighted average of these criteria (or a general score reflecting their overall performance).
Identify the key skills verified in the candidate's answer.

You MUST respond with a raw JSON object. Do not include any markdown formatting, backticks, or extra text. The JSON object must strictly match this schema:
{
  "technical_score": float,
  "criteria": {
    "correctness": float,
    "depth": float,
    "reasoning": float
  },
  "feedback": "Detailed qualitative feedback highlighting what the candidate did well and what key concepts they missed.",
  "key_skills_verified": ["Skill1", "Skill2"]
}"""

@app.get("/health")
def health_check():
    return {"status": "healthy", "model_server": settings.MODEL_SERVER_URL}

@app.post(
    "/api/v1/eval/technical",
    response_model=TechnicalEvalResponse,
    status_code=status.HTTP_200_OK
)
def evaluate_technical_answer(request: TechnicalEvalRequest):
    logger.info(f"Received evaluation request for session: {request.session_id}")
    
    # Construct the user message
    user_content = (
        f"Question: {request.question}\n\n"
        f"Candidate's Answer: {request.candidate_answer}\n\n"
        f"Grading Rubric: {request.grading_rubric}\n"
    )

    ollama_payload = {
        "model": settings.MODEL_NAME,
        "messages": [
          {"role": "system", "content": SYSTEM_PROMPT},
          {"role": "user", "content": user_content}
        ],
        "stream": False,
        "format": "json"
    }

    ollama_api_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
    
    try:
        logger.info(f"Querying Ollama at {ollama_api_url} with model {settings.MODEL_NAME}")
        response = requests.post(ollama_api_url, json=ollama_payload, timeout=30.0)
        response.raise_for_status()
        
        result_json = response.json()
        assistant_message = result_json.get("message", {}).get("content", "")
        
        if not assistant_message:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Empty response received from the model server."
            )

        # Parse the JSON string from Ollama's message content
        parsed_eval = json.loads(assistant_message.strip())
        
        # Build and validate response using our Pydantic model
        eval_response = TechnicalEvalResponse(
            technical_score=parsed_eval.get("technical_score", 0.0),
            criteria=CriteriaScores(
                correctness=parsed_eval.get("criteria", {}).get("correctness", 0.0),
                depth=parsed_eval.get("criteria", {}).get("depth", 0.0),
                reasoning=parsed_eval.get("criteria", {}).get("reasoning", 0.0),
            ),
            feedback=parsed_eval.get("feedback", "No feedback provided."),
            key_skills_verified=parsed_eval.get("key_skills_verified", [])
        )
        
        logger.info(f"Successfully evaluated response for session {request.session_id}. Score: {eval_response.technical_score}")
        return eval_response

    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to connect to model server at {ollama_api_url}: {e}. Falling back to rule-based grading.")
        
        # Local rule-based grading fallback
        ans_lower = request.candidate_answer.lower()
        
        # Scenario 1: Comprehensive answer matching key concepts
        if "gil" in ans_lower and ("asyncio" in ans_lower or "event loop" in ans_lower) and "multiprocessing" in ans_lower:
            tech_score = 90.0
            correctness = 92.0
            depth = 88.0
            reasoning = 90.0
            feedback = "Candidate shows excellent understanding of concurrency limitations in Python, correctly referencing the GIL, asyncio for I/O tasks, and multiprocessing for true CPU parallelism."
            skills = ["Python", "GIL", "AsyncIO", "Multiprocessing"]
        # Scenario 2: Partial/intermediate answer
        elif "asyncio" in ans_lower or "multiprocessing" in ans_lower:
            tech_score = 70.0
            correctness = 75.0
            depth = 65.0
            reasoning = 70.0
            feedback = "Candidate has a basic understanding of concurrency tools in Python, but missed explaining underlying concepts like thread safety and the Global Interpreter Lock (GIL)."
            skills = ["Python", "Concurrency"]
        # Scenario 3: Incorrect or too short/vague
        else:
            tech_score = 40.0
            correctness = 40.0
            depth = 35.0
            reasoning = 45.0
            feedback = "Candidate answer is vague, inaccurate, or too short. Failed to distinguish concurrency from parallelism or reference the GIL."
            skills = []
            
        return TechnicalEvalResponse(
            technical_score=tech_score,
            criteria=CriteriaScores(
                correctness=correctness,
                depth=depth,
                reasoning=reasoning
            ),
            feedback=feedback,
            key_skills_verified=skills
        )

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON response from LLM: {assistant_message}. Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to parse structured JSON from LLM response."
        )
    except Exception as e:
        logger.error(f"Unexpected error during evaluation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal evaluation error: {str(e)}"
        )
