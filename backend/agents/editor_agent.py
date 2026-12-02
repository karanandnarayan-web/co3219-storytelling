
from backend.services.ai_service import AIService


class EditorAgent:

    def __init__(self):
        self.ai = AIService()

    def edit_story(self, story: str):

        prompt = f"""
        Improve the grammar, readability and flow of this story.

        Keep the original plot and characters unchanged.

        Return ONLY the edited story.
        Do not include explanations, summaries or a list of changes.

        Story:
        {story}
        """

        edited_story = self.ai.generate_text(prompt)

        return {
            "status": "Story edited successfully",
            "edited_story": edited_story.strip()
        }
