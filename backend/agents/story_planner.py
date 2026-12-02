
from backend.services.ai_service import AIService


class StoryPlanner:

    def __init__(self):
        self.ai = AIService()

    def create_outline(self, idea: str):

        prompt = f"""
        Create a story outline based on this idea: {idea}

        Include:
        - Beginning: Introduce the characters and setting.
        - Middle: Develop the conflict and challenges.
        - Ending: Resolve the conflict and conclude the story.

        Return a clear and concise outline.
        """

        outline = self.ai.generate_text(prompt)

        return {
            "idea": idea,
            "outline": outline
        }
