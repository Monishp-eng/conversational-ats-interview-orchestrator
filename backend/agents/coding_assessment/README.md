# 💻 Coding Assessment Agent
**Developer:** Shaylaja

## 📋 Responsibilities
You are responsible for generating, executing, and grading candidate coding challenges (Python, Java, SQL, System Design):
1. **Challenge Ingestion**: Fetch a suitable coding challenge and test cases from the RAG database.
2. **Safe Code Execution (Sandbox)**: Safely run the candidate's code against pre-written unit test cases.
3. **Performance Metrics**: Capture execution time, memory usage, and syntax/logic errors.
4. **LLM Code Review**: Query the LLM to grade code optimization, time/space complexity (Big O), and structural clean-coding practices.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Code Sandbox**: Isolated docker containers (or an isolated, restricted subprocess sandbox) to safely run untrusted code on the developer's system.
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL`)

## 🔌 API Schema Contracts

### 1. Execute & Grade Candidate Code (`POST /api/v1/eval/coding`)
**Request Body (`CodingEvalRequest`):**
```json
{
  "session_id": "s7b8c901-44ab-45e0-91a0-381c8b7c7b8c",
  "problem_id": "array-two-sum",
  "language": "python",
  "candidate_code": "def twoSum(nums, target):\n    seen = {}\n    for i, num in enumerate(nums):\n        diff = target - num\n        if diff in seen:\n            return [seen[diff], i]\n        seen[num] = i\n    return []"
}
```
**Response Body (`CodingEvalResponse`):**
```json
{
  "coding_score": 95,
  "test_cases_passed": 5,
  "total_test_cases": 5,
  "execution_time_ms": 0.05,
  "complexity_analysis": {
    "time_complexity": "O(N)",
    "space_complexity": "O(N)"
  },
  "feedback": "Code is clean, well-commented, and runs in optimal O(N) time using a single-pass hash map.",
  "errors": ""
}
```

---

## 📅 Shaylaja's Coding Agent Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in `backend/agents/coding_assessment/`.
  - Expose `/api/v1/eval/coding` returning a mock scoring response.
- [ ] **Day 2: Subprocess Code Execution Sandbox**
  - Implement a basic local python code executor using Python's `subprocess` library.
  - **CRITICAL SECURITY NOTE**: Ensure execution has strict timeouts (e.g. max 2 seconds) and runs with restricted permissions so a candidate cannot run malicious code (like deleting directories).
- [ ] **Day 3: Test Case Runner**
  - Design a test harness that appends assertions to the candidate's code, runs it in the sandbox, and parses output to count passed test cases.
- [ ] **Day 4: LLM Optimization Analysis**
  - Implement an LLM analysis step calling the remote Linux server to inspect time/space complexity and return the Big O rating.
- [ ] **Day 5: SQL/Java support**
  - Add simple database checks or shell compilation for SQL/Java mock challenges if requested.
