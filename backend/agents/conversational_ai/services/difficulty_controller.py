import logging

logger = logging.getLogger("conversational_ai.difficulty_controller")

class DifficultyController:
    """
    Adjusts the interview difficulty level dynamically based on candidate performance.
    Difficulty levels range from 1 (Junior/Basic) to 5 (Senior/Expert).
    """

    @staticmethod
    def adjust_difficulty(current_difficulty: int, scores: dict) -> int:
        """
        Adjusts difficulty based on evaluation scores for the last answer.
        Expected scores dict format:
        {
            "correctness": float (0-100),
            "depth": float (0-100),
            "reasoning": float (0-100)
        }
        """
        if not scores:
            return current_difficulty

        # Calculate average performance score
        correctness = scores.get("correctness", 0.0)
        depth = scores.get("depth", 0.0)
        reasoning = scores.get("reasoning", 0.0)
        
        avg_score = (correctness + depth + reasoning) / 3.0
        logger.info(f"Adjusting difficulty: current={current_difficulty}, avg_score={avg_score:.2f}")

        new_difficulty = current_difficulty
        if avg_score >= 80.0:
            new_difficulty = min(5, current_difficulty + 1)
            logger.info(f"High performance detected. Increased difficulty to {new_difficulty}")
        elif avg_score <= 45.0:
            new_difficulty = max(1, current_difficulty - 1)
            logger.info(f"Low performance detected. Decreased difficulty to {new_difficulty}")
        else:
            logger.info(f"Moderate performance detected. Kept difficulty at {new_difficulty}")

        return new_difficulty
