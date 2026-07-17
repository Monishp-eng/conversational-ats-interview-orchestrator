import os
import sys
import unittest
from unittest.mock import patch, MagicMock

# Add workspace to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.agents.conversational_ai.schemas.state import InterviewState
from backend.agents.conversational_ai.services.difficulty_controller import DifficultyController
from backend.agents.conversational_ai.services.guardrail import GuardrailService
from backend.agents.conversational_ai.services.orchestrator import InterviewOrchestrator

class TestDifficultyController(unittest.TestCase):
    def test_increase_difficulty(self):
        # Average >= 80 should increase difficulty
        scores = {"correctness": 85, "depth": 80, "reasoning": 80}
        new_diff = DifficultyController.adjust_difficulty(3, scores)
        self.assertEqual(new_diff, 4)
        
        # Max out at 5
        new_diff = DifficultyController.adjust_difficulty(5, scores)
        self.assertEqual(new_diff, 5)

    def test_decrease_difficulty(self):
        # Average <= 45 should decrease difficulty
        scores = {"correctness": 40, "depth": 40, "reasoning": 40}
        new_diff = DifficultyController.adjust_difficulty(3, scores)
        self.assertEqual(new_diff, 2)
        
        # Min out at 1
        new_diff = DifficultyController.adjust_difficulty(1, scores)
        self.assertEqual(new_diff, 1)

    def test_keep_difficulty(self):
        # Average between 45 and 80 should stay the same
        scores = {"correctness": 60, "depth": 65, "reasoning": 70}
        new_diff = DifficultyController.adjust_difficulty(3, scores)
        self.assertEqual(new_diff, 3)

class TestGuardrailService(unittest.TestCase):
    @patch("backend.agents.conversational_ai.services.guardrail.GuardrailService.check_response_vagueness")
    def test_guardrail_strike_flow(self, mock_check):
        state = InterviewState(session_id="test", candidate_id="test")
        
        # First vague answer: warning should be returned, is_vague=True, is_insufficient=False
        mock_check.return_value = {"classification": "vague", "reason": "Too general"}
        is_vague, is_insufficient, reply = GuardrailService.process_guardrail(
            state, "What is PostgreSQL?", "It is a database."
        )
        self.assertTrue(is_vague)
        self.assertFalse(is_insufficient)
        self.assertIn("general", reply.lower())
        self.assertEqual(state.vagueness_warnings_count, 1)

        # Second vague answer: skip should be triggered, is_vague=True, is_insufficient=True
        is_vague, is_insufficient, reply = GuardrailService.process_guardrail(
            state, "What is PostgreSQL?", "It stores things."
        )
        self.assertTrue(is_vague)
        self.assertTrue(is_insufficient)
        self.assertIn("move on", reply.lower())
        self.assertEqual(state.vagueness_warnings_count, 0) # Reset on advance

    @patch("backend.agents.conversational_ai.services.guardrail.GuardrailService.check_response_vagueness")
    def test_substantive_answer(self, mock_check):
        state = InterviewState(session_id="test", candidate_id="test")
        state.vagueness_warnings_count = 1 # simulated initial warning
        
        mock_check.return_value = {"classification": "substantive", "reason": "Specific technical details"}
        is_vague, is_insufficient, reply = GuardrailService.process_guardrail(
            state, "What is PostgreSQL?", "It is an open-source relational database that supports SQL querying."
        )
        self.assertFalse(is_vague)
        self.assertFalse(is_insufficient)
        self.assertIsNone(reply)
        self.assertEqual(state.vagueness_warnings_count, 0) # Reset on substantive

    def test_unrelated_response_fast_path(self):
        # geographical country names should hit fast path immediately
        res = GuardrailService.check_unrelated_response("Pakistan")
        self.assertTrue(res["is_unrelated"])
        self.assertEqual(res["unrelated_topic"], "Pakistan")
        self.assertEqual(res["category"], "region")

        res_sentence = GuardrailService.check_unrelated_response("I live in Germany")
        self.assertTrue(res_sentence["is_unrelated"])
        self.assertEqual(res_sentence["unrelated_topic"], "Germany")
        self.assertEqual(res_sentence["category"], "region")

    @patch("requests.post")
    def test_unrelated_response_llm_fallback(self, mock_post):
        # Mock requests.post to return a JSON off-topic response for "pizza"
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "message": {
                "content": '{"is_unrelated": true, "unrelated_topic": "eating pizza", "category": "topic"}'
            }
        }
        mock_post.return_value = mock_response

        res = GuardrailService.check_unrelated_response("I prefer eating pizza over coding")
        self.assertTrue(res["is_unrelated"])
        self.assertEqual(res["unrelated_topic"], "eating pizza")
        self.assertEqual(res["category"], "topic")

class TestInterviewConductorService(unittest.TestCase):
    @patch("backend.agents.conversational_ai.services.speech_service.SpeechService.create_tts_audio")
    @patch("backend.agents.conversational_ai.services.conductor_service.MemoryService")
    def test_process_turn_unrelated_topic(self, mock_memory_class, mock_create_tts):
        mock_db = MagicMock()
        mock_memory = MagicMock()
        mock_memory_class.return_value = mock_memory
        
        mock_create_tts.return_value = "http://mock-audio-url"
        
        # Simulate conversation state: last question asked was "What is PostgreSQL?"
        # And the candidate responded with something unrelated
        mock_memory.get_memory_state.return_value = {
            "conversation_history": [
                {"sender": "interviewer", "content": "What is PostgreSQL?"},
                {"sender": "candidate", "content": "Pakistan"}
            ],
            "difficulty_level": "Normal"
        }
        
        from backend.agents.conversational_ai.services.conductor_service import InterviewConductorService
        conductor = InterviewConductorService(db=mock_db)
        conductor.memory = mock_memory
        
        import asyncio
        reply_text, audio_url, is_completed, diff, state = asyncio.run(
            conductor.process_turn("test-session", "Pakistan")
        )
        
        self.assertFalse(is_completed)
        self.assertIn("Pakistan", reply_text)
        self.assertIn("What is PostgreSQL?", reply_text)
        self.assertIn("However, please focus on the interview and answer my question", reply_text)

if __name__ == "__main__":
    unittest.main()
