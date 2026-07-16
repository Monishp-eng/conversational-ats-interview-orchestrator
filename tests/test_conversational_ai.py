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

if __name__ == "__main__":
    unittest.main()
