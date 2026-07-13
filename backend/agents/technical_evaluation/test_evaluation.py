import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

import logging
from fastapi.testclient import TestClient
from backend.agents.technical_evaluation.main import app

# Configure logging to show info during test execution
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_evaluation")

client = TestClient(app)

# Test cases representing different levels of candidate answers
TEST_CASES = [
    {
        "name": "Excellent/Senior Answer",
        "question": "What is the difference between concurrency and parallelism in Python?",
        "candidate_answer": (
            "Concurrency is about dealing with lots of things at once, whereas parallelism is about "
            "doing lots of things at once. In Python, due to the Global Interpreter Lock (GIL), "
            "standard threads cannot run CPU-bound tasks in parallel. For I/O-bound tasks, we can use "
            "concurrency via asyncio (event loop) or multithreading. For CPU-bound tasks, we must use "
            "multiprocessing to achieve true parallelism across multiple CPU cores."
        ),
        "grading_rubric": "Expected key concepts: GIL (Global Interpreter Lock), CPU bound vs I/O bound, Event loop, Processes vs Threads."
    },
    {
        "name": "Partial/Junior Answer",
        "question": "What is the difference between concurrency and parallelism in Python?",
        "candidate_answer": (
            "Concurrency is doing many things at once, like using asyncio event loop. Parallelism is "
            "doing them at the exact same time, using multiprocessing."
        ),
        "grading_rubric": "Expected key concepts: GIL (Global Interpreter Lock), CPU bound vs I/O bound, Event loop, Processes vs Threads."
    },
    {
        "name": "Incorrect/Vague Answer",
        "question": "What is the difference between concurrency and parallelism in Python?",
        "candidate_answer": "I think concurrency and parallelism are the same thing, just running code faster.",
        "grading_rubric": "Expected key concepts: GIL (Global Interpreter Lock), CPU bound vs I/O bound, Event loop, Processes vs Threads."
    }
]

def run_tests():
    print("=" * 60)
    print("🚀 Running Technical Evaluation Agent Tests...")
    print("=" * 60)
    
    passed_all = True
    for i, tc in enumerate(TEST_CASES, 1):
        print(f"\n📝 Test Case {i}: {tc['name']}")
        print(f"❓ Question: {tc['question']}")
        print(f"✍️ Candidate Answer: {tc['candidate_answer']}")
        print(f"📋 Rubric: {tc['grading_rubric']}")
        print("-" * 40)
        
        payload = {
            "session_id": f"test-session-{i}",
            "question": tc["question"],
            "candidate_answer": tc["candidate_answer"],
            "grading_rubric": tc["grading_rubric"]
        }
        
        try:
            # We call the FastAPI endpoint directly via TestClient
            response = client.post("/api/v1/eval/technical", json=payload)
            
            if response.status_code == 200:
                data = response.json()
                print("🟢 Success! Response Schema Validated.")
                print(f"📊 Technical Score: {data['technical_score']}/100")
                print(f"⭐ Criteria Scores:")
                print(f"   - Correctness: {data['criteria']['correctness']}/100")
                print(f"   - Depth: {data['criteria']['depth']}/100")
                print(f"   - Reasoning: {data['criteria']['reasoning']}/100")
                print(f"💬 Feedback: {data['feedback']}")
                print(f"🛠️ Key Skills Verified: {', '.join(data['key_skills_verified'])}")
            else:
                print(f"🔴 Failed with status code: {response.status_code}")
                print(f"Response: {response.text}")
                passed_all = False
        except Exception as e:
            print(f"💥 Error invoking test: {e}")
            passed_all = False
            
    print("\n" + "=" * 60)
    if passed_all:
        print("🏆 All tests passed successfully!")
    else:
        print("⚠️ Some tests failed or the model server was unreachable.")
    print("=" * 60)

if __name__ == "__main__":
    run_tests()
