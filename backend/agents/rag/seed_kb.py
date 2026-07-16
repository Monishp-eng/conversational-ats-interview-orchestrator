import requests
import json
import sys

RAG_URL = "http://127.0.0.1:8040/api/v1/rag/ingest"

# Default seed documents representing interview criteria and rubrics
SEED_DOCS = [
    {
        "document_title": "Python Backend Developer JD Rubric",
        "category": "rubric",
        "content": "Evaluate candidate on: 1. Python decorators (parameter passing, @wraps, closures). 2. AsyncIO (event loops, coroutines, tasks, asyncio.gather). 3. GIL details (thread safety, CPU-bound vs IO-bound, multiprocessing)."
    },
    {
        "document_title": "Soft Skills Evaluation Guide",
        "category": "policy",
        "content": "Assess candidates for communication integrity, clarity, and structural reasoning. Watch for flags like copy-pasting code or excessive tab switching during assessment."
    },
    {
        "document_title": "Coding Challenge - Time Complexity expectations",
        "category": "rubric",
        "content": "Candidates should explain time complexity of their code. Expect explanation of Big O notation, average and worst-case runtime complexity for arrays, hashtables, and trees."
    }
]

def seed_database():
    print("Seeding RAG Knowledge Base...")
    success_count = 0
    for doc in SEED_DOCS:
        try:
            response = requests.post(RAG_URL, json=doc, timeout=30)
            if response.status_code in [200, 201]:
                print(f"Successfully ingested: '{doc['document_title']}'")
                print(f"  Response: {response.json()}\n")
                success_count += 1
            else:
                print(f"Failed to ingest '{doc['document_title']}': Status {response.status_code}")
                print(f"  Details: {response.text}\n")
        except Exception as e:
            print(f"Error connecting to RAG service at {RAG_URL}: {e}")
            print("Make sure the RAG agent FastAPI service is running locally on port 8002!")
            sys.exit(1)
            
    print(f"Seeding completed. Ingested {success_count}/{len(SEED_DOCS)} documents successfully.")

if __name__ == "__main__":
    seed_database()
