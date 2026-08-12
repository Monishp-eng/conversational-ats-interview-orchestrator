#!/usr/bin/env python3
"""
generate_dataset.py
-------------------
Phase 2: 100% Local Synthetic Training Data Generation for interview-qwen3.5-9b.

Queries local Ollama (http://localhost:11434) to generate labeled training examples
matching the EXACT system prompts and output schemas of each live agent.

All output is in Qwen 3.5 ChatML JSONL format, split into:
  data/interview_train.jsonl   (90%)
  data/interview_val.jsonl     (5%)
  data/interview_test.jsonl    (5%)

Usage:
    ollama pull qwen3.5:9b       # ensure local model is ready
    python generate_dataset.py --dry-run
    python generate_dataset.py --model qwen3.5:9b --ollama-url http://localhost:11434
"""

import argparse
import json
import os
import random
import time
from pathlib import Path
from typing import Generator
import requests

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
TASKS = {
    "technical_eval":           800,    # -> 720 train / 40 val / 40 test
    "vagueness_classification": 500,    # -> 450 / 25 / 25
    "question_generation":      600,    # -> 540 / 30 / 30
    "resume_screening":         400,    # -> 360 / 20 / 20
    "soft_skills_eval":         500,    # -> 450 / 25 / 25
    "profile_extraction":       200,    # -> 180 / 10 / 10
    "interview_planning":       200,    # -> 180 / 10 / 10
}

TRAIN_RATIO, VAL_RATIO, TEST_RATIO = 0.90, 0.05, 0.05
BATCH_SIZE = 5               # samples per prompt call
RETRY_BACKOFF = [2, 5, 10]   # seconds between retries

# ---------------------------------------------------------------------------
# EXACT SYSTEM PROMPTS (copied from live agents)
# ---------------------------------------------------------------------------

TECH_EVAL_SYSTEM = """You are an expert technical interviewer and evaluator. Your job is to grade the candidate's answer to a technical question based on the provided grading rubric.

You must evaluate the response on three criteria (0-100 each):
1. Correctness: Is the answer factually correct and accurate?
2. Depth: Does the candidate explain the underlying mechanisms and avoid superficial answers?
3. Reasoning: Is the explanation structured, logical, and coherent?

The overall technical_score should be a weighted average of these criteria.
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

GUARDRAIL_SYSTEM = """You are an expert technical interviewer. Analyze the candidate's answer to the given question and classify it.

An answer is "substantive" if:
- It directly addresses the question.
- It contains specific technical details, APIs, tools, concepts, or concrete experiences.

An answer is "vague" if:
- It uses generalities, fluff, or hand-waving.
- It avoids giving specific details or answers "I don't know".
- It is completely off-topic or evasive.

Respond with a raw JSON object matching this schema:
{
  "classification": "substantive" or "vague",
  "reason": "Short explanation of the classification."
}"""

QUESTION_GEN_SYSTEM = """You are a senior, professional technical HR interviewer conducting a friendly and conversational job interview.
Your task is to generate a single, highly engaging, and natural technical question.

Requirements:
- Target Skill: {skill}
- Difficulty Level: {difficulty}/5 (1: basic, 3: intermediate, 5: expert/senior)
- Candidate's Project from Resume:
  * Title: {project_title}
  * Description: {project_description}

Instructions:
1. Act exactly like a real-life human interviewer. Do NOT say "Based on your project..." or "According to your resume...".
2. Keep the question concise, highly conversational, and direct (1-2 sentences max).
3. Ask EXACTLY one question.
"""

SOFT_SKILLS_SYSTEM = """You are an expert HR communication and soft-skills evaluator. Your job is to grade the candidate's communication based on the transcript of their interview.

You must evaluate the response on these criteria:
1. Fluency: Does the candidate speak smoothly?
2. Grammar & Vocabulary: Is the grammar accurate?
3. Professional Tone: Is their tone polite and professional?
4. Clarity: Are their arguments clear and structured?

You MUST respond with a raw JSON object matching this schema:
{
  "communication_score": float,
  "communication_feedback": "Detailed qualitative feedback."
}"""

RESUME_SCREEN_SYSTEM = """You are an expert recruiter and ATS (Applicant Tracking System). Perform an intelligent analysis of the candidate's resume based on the Job Description.

Respond with a raw JSON object matching this schema:
{
  "name": "Candidate Name or Unknown",
  "email": "Email Address or Unknown",
  "phone": "Phone Number or Unknown",
  "technical_skills": ["Skill1"],
  "soft_skills": ["Skill1"],
  "work_experience": "Summary",
  "education": "Summary",
  "projects": ["Project1"],
  "certifications": ["Cert1"],
  "achievements": ["Achievement1"],
  "matching_skills": ["SkillA"],
  "missing_skills": ["SkillX"],
  "strengths": ["Strength1"],
  "weaknesses": ["Weakness1"],
  "improvement_suggestions": ["Suggestion1"],
  "score": float,
  "is_accepted": true,
  "justification": "Explanation",
  "decision": "SELECTED or REJECTED",
  "skills_score": float,
  "experience_score": float,
  "education_score": float,
  "ats_score": float
}"""

PROFILE_EXTRACTION_SYSTEM = """You are an expert resume parser. Extract details from raw CV text into JSON.

JSON schema:
{
    "skills": ["Skills"],
    "projects": [{"title": "Title", "description": "Desc", "technologies": ["Tech"]}],
    "experience": [{"company": "Co", "role": "Role", "duration": "2 yrs"}],
    "education": [{"degree": "Degree", "school": "School"}],
    "certifications": ["Certs"]
}"""

INTERVIEW_PLAN_SYSTEM = """You are an expert HR Interview Planner. Create a structured step-by-step interview plan.

JSON schema:
{
    "steps": [
        "Step 1: Introduction",
        "Step 2: Project Discussion",
        "Step 3: Core Technical assessment",
        "Step 4: Live Coding problem",
        "Step 5: Behavioral assessment",
        "Step 6: Closing"
    ]
}"""

# ---------------------------------------------------------------------------
# LOCAL TEACHER PROMPTS
# ---------------------------------------------------------------------------

TECH_EVAL_TEACHER = """/nothink
Generate {n} realistic technical interview evaluation examples as a raw JSON array.
Each element must be an object with: "question", "candidate_answer", "grading_rubric", "expected_output" (object with technical_score, criteria, feedback, key_skills_verified).
Respond ONLY with a JSON array of {n} objects."""

VAGUENESS_TEACHER = """/nothink
Generate {n} realistic vagueness classification examples as a raw JSON array.
Each element must be an object with: "question", "candidate_answer", "expected_output" (object with classification as vague or substantive, reason).
Respond ONLY with a JSON array of {n} objects."""

QUESTION_GEN_TEACHER = """/nothink
Generate {n} realistic interview question generation examples as a raw JSON array.
Each element must be an object with: "skill", "difficulty" (1-5), "project_title", "project_description", "expected_output" (a natural interview question string).
Respond ONLY with a JSON array of {n} objects."""

SOFT_SKILLS_TEACHER = """/nothink
Generate {n} soft-skills evaluation examples as a raw JSON array.
Each element must be an object with: "transcript", "expected_output" (object with communication_score, communication_feedback).
Respond ONLY with a JSON array of {n} objects."""

RESUME_SCREEN_TEACHER = """/nothink
Generate {n} ATS resume screening examples as a raw JSON array.
Each element must be an object with: "resume_text", "job_description", "expected_output" (ATS JSON matching schema).
Respond ONLY with a JSON array of {n} objects."""

PROFILE_EXTRACTION_TEACHER = """/nothink
Generate {n} resume profile extraction examples as a raw JSON array.
Each element must be an object with: "raw_resume_text", "expected_output" (structured profile JSON).
Respond ONLY with a JSON array of {n} objects."""

INTERVIEW_PLAN_TEACHER = """/nothink
Generate {n} interview planning examples as a raw JSON array.
Each element must be an object with: "skills", "projects", "rubrics_context", "expected_output" (object with steps array of 5-7 items).
Respond ONLY with a JSON array of {n} objects."""

TEACHER_PROMPTS = {
    "technical_eval":           TECH_EVAL_TEACHER,
    "vagueness_classification": VAGUENESS_TEACHER,
    "question_generation":      QUESTION_GEN_TEACHER,
    "soft_skills_eval":         SOFT_SKILLS_TEACHER,
    "resume_screening":         RESUME_SCREEN_TEACHER,
    "profile_extraction":       PROFILE_EXTRACTION_TEACHER,
    "interview_planning":       INTERVIEW_PLAN_TEACHER,
}

# ---------------------------------------------------------------------------
# CHATML FORMATTERS
# ---------------------------------------------------------------------------

def make_tech_eval_example(ex: dict) -> dict:
    user_content = f"Question: {ex['question']}\n\nCandidate's Answer: {ex['candidate_answer']}\n\nGrading Rubric: {ex['grading_rubric']}\n"
    output_str = json.dumps(ex["expected_output"]) if isinstance(ex["expected_output"], dict) else str(ex["expected_output"])
    assistant_content = "<think>\nEvaluating technical correctness, depth, and reasoning.\n</think>\n" + output_str
    return {"messages": [{"role": "system", "content": TECH_EVAL_SYSTEM}, {"role": "user", "content": user_content}, {"role": "assistant", "content": assistant_content}]}

def make_vagueness_example(ex: dict) -> dict:
    user_content = f"Question: {ex['question']}\nCandidate's Answer: {ex['candidate_answer']}\n"
    output_str = json.dumps(ex["expected_output"]) if isinstance(ex["expected_output"], dict) else str(ex["expected_output"])
    return {"messages": [{"role": "system", "content": GUARDRAIL_SYSTEM}, {"role": "user", "content": user_content}, {"role": "assistant", "content": output_str}]}

def make_question_gen_example(ex: dict) -> dict:
    system = QUESTION_GEN_SYSTEM.format(skill=ex["skill"], difficulty=ex["difficulty"], project_title=ex["project_title"], project_description=ex["project_description"])
    return {"messages": [{"role": "user", "content": system}, {"role": "assistant", "content": str(ex.get("expected_output", ""))}]}

def make_soft_skills_example(ex: dict) -> dict:
    user_content = f"Interview Transcript:\n{ex['transcript']}"
    output_str = json.dumps(ex["expected_output"]) if isinstance(ex["expected_output"], dict) else str(ex["expected_output"])
    assistant_content = "<think>\nAnalyzing fluency, grammar, professional tone, and clarity.\n</think>\n" + output_str
    return {"messages": [{"role": "system", "content": SOFT_SKILLS_SYSTEM}, {"role": "user", "content": user_content}, {"role": "assistant", "content": assistant_content}]}

def make_resume_screen_example(ex: dict) -> dict:
    user_content = f"Job Description:\n{ex['job_description']}\n\nCandidate Resume:\n{ex['resume_text']}"
    output_str = json.dumps(ex["expected_output"]) if isinstance(ex["expected_output"], dict) else str(ex["expected_output"])
    assistant_content = "<think>\nAnalyzing candidate resume against job description.\n</think>\n" + output_str
    return {"messages": [{"role": "system", "content": RESUME_SCREEN_SYSTEM}, {"role": "user", "content": user_content}, {"role": "assistant", "content": assistant_content}]}

def make_profile_extraction_example(ex: dict) -> dict:
    user_content = f"Raw CV Text:\n{ex['raw_resume_text']}"
    output_str = json.dumps(ex["expected_output"]) if isinstance(ex["expected_output"], dict) else str(ex["expected_output"])
    return {"messages": [{"role": "system", "content": PROFILE_EXTRACTION_SYSTEM}, {"role": "user", "content": user_content}, {"role": "assistant", "content": output_str}]}

def make_interview_plan_example(ex: dict) -> dict:
    user_content = f"Candidate Skills: {', '.join(ex.get('skills', []))}\nCandidate Projects: {', '.join(ex.get('projects', []))}\n\nGrounded Evaluation Rubrics:\n{ex.get('rubrics_context', '')}\n"
    output_str = json.dumps(ex["expected_output"]) if isinstance(ex["expected_output"], dict) else str(ex["expected_output"])
    return {"messages": [{"role": "system", "content": INTERVIEW_PLAN_SYSTEM}, {"role": "user", "content": user_content}, {"role": "assistant", "content": output_str}]}

FORMATTERS = {
    "technical_eval":           make_tech_eval_example,
    "vagueness_classification": make_vagueness_example,
    "question_generation":      make_question_gen_example,
    "soft_skills_eval":         make_soft_skills_example,
    "resume_screening":         make_resume_screen_example,
    "profile_extraction":       make_profile_extraction_example,
    "interview_planning":       make_interview_plan_example,
}

# ---------------------------------------------------------------------------
# LOCAL OLLAMA CLIENT
# ---------------------------------------------------------------------------

def call_local_ollama(ollama_url: str, model_name: str, prompt: str, max_retries: int = 3) -> list:
    """Queries local Ollama endpoint (100% offline, zero cloud API keys)."""
    api_endpoint = f"{ollama_url.rstrip('/')}/api/chat"
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "format": "json",
        "stream": False,
        "options": {"num_ctx": 8192},
    }
    
    for attempt, backoff in enumerate(RETRY_BACKOFF[:max_retries]):
        try:
            resp = requests.post(api_endpoint, json=payload, timeout=180)
            if resp.status_code == 200:
                content = resp.json().get("message", {}).get("content", "").strip()
                parsed = json.loads(content)
                if isinstance(parsed, list):
                    return parsed
                # Handle dict wrapping: {"examples": [...]}, {"data": [...]}, etc.
                if isinstance(parsed, dict):
                    for v in parsed.values():
                        if isinstance(v, list):
                            return v
                    # Single example returned as a dict — wrap it
                    return [parsed]
                print(f"  [WARN] Unexpected JSON type: {type(parsed).__name__}", flush=True)
            else:
                print(f"  [WARN] Attempt {attempt + 1} status {resp.status_code}", flush=True)
        except Exception as e:
            print(f"  [WARN] Local Ollama call attempt {attempt + 1} failed: {e}")
            time.sleep(backoff)
    return []

from concurrent.futures import ThreadPoolExecutor, as_completed

def generate_task(task_name: str, target_count: int, ollama_url: str, model_name: str, batch: int, workers: int, dry_run: bool) -> Generator[dict, None, None]:
    formatter = FORMATTERS[task_name]
    teacher_prompt_template = TEACHER_PROMPTS[task_name]

    batches = target_count // batch
    remainder = target_count % batch
    batch_sizes = [batch] * batches + ([remainder] if remainder else [])

    total_generated = 0
    if dry_run:
        print(f"  [{task_name}] [DRY RUN] Would generate {target_count} samples across {len(batch_sizes)} batches...", flush=True)
        return

    def process_single_batch(batch_index: int, bs: int):
        prompt = teacher_prompt_template.format(n=bs)
        raw_examples = call_local_ollama(ollama_url, model_name, prompt)
        results = []
        for ex in raw_examples:
            try:
                results.append(formatter(ex))
            except Exception:
                pass
        return batch_index, len(batch_sizes), results

    print(f"  [{task_name}] Generating {target_count} samples across {len(batch_sizes)} batches (Batch Size: {batch}, Workers: {workers})...", flush=True)
    
    with ThreadPoolExecutor(max_workers=workers) as executor:
        for chunk_start in range(0, len(batch_sizes), workers):
            chunk = batch_sizes[chunk_start:chunk_start + workers]
            futures = [executor.submit(process_single_batch, chunk_start + i + 1, bs) for i, bs in enumerate(chunk)]
            for future in as_completed(futures):
                b_idx, total_b, chatml_list = future.result()
                for chatml in chatml_list:
                    total_generated += 1
                    yield chatml
                print(f"  [{task_name}] Completed batch {b_idx}/{total_b} ({total_generated}/{target_count} total samples)", flush=True)

    print(f"  [{task_name}] Done — {total_generated} samples", flush=True)

def split_and_write(all_examples: list, output_dir: Path):
    random.seed(42)
    random.shuffle(all_examples)

    n = len(all_examples)
    n_val  = max(1, int(n * VAL_RATIO))
    n_test = max(1, int(n * TEST_RATIO))
    n_train = n - n_val - n_test

    splits = {
        "interview_train.jsonl": all_examples[:n_train],
        "interview_val.jsonl":   all_examples[n_train:n_train + n_val],
        "interview_test.jsonl":  all_examples[n_train + n_val:],
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, examples in splits.items():
        path = output_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            for ex in examples:
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")
        print(f"  Wrote {len(examples):,} examples → {path}", flush=True)

def main():
    parser = argparse.ArgumentParser(description="100% Local Synthetic Dataset Generation via Ollama")
    parser.add_argument("--model", default="qwen3.5:9b", help="Local Ollama model name")
    parser.add_argument("--ollama-url", default="http://localhost:11434", help="Local Ollama URL")
    parser.add_argument("--output-dir", default="data", help="Output directory for JSONL files")
    parser.add_argument("--batch-size", type=int, default=5, help="Samples per request (default: 5)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel GPU worker threads (default: 4)")
    parser.add_argument("--dry-run", action="store_true", help="Preview counts without calling Ollama")
    args = parser.parse_args()

    print(f"100% Local Dataset Generation using Ollama model '{args.model}' at {args.ollama_url} (Workers: {args.workers}, Batch Size: {args.batch_size})\n", flush=True)
    active_tasks = list(TASKS.keys())
    total_planned = sum(TASKS[t] for t in active_tasks)

    if args.dry_run:
        print(f"[DRY RUN] Would generate {total_planned:,} samples locally into '{args.output_dir}/'", flush=True)
        return

    all_examples = []
    for task in active_tasks:
        print(f"\n--- Generating: {task} ({TASKS[task]:,} samples) ---", flush=True)
        for ex in generate_task(task, TASKS[task], args.ollama_url, args.model, args.batch_size, args.workers, args.dry_run):
            all_examples.append(ex)

    output_dir = Path(args.output_dir)
    split_and_write(all_examples, output_dir)
    print("\nLocal dataset generation complete.", flush=True)

if __name__ == "__main__":
    main()
