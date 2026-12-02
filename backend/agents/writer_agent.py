
from backend.services.ai_service import AIService


class WriterAgent:

    def __init__(self):
        self.ai = AIService()

    def write_story(self, idea: str, characters: dict):

        prompt = f"""
        Write an engaging story based on this idea:

        {idea}

        Use these characters:
        {characters}

        Include an interesting beginning, middle and ending.

        Return the story with its title on the first line.
        Put the actual story on the following lines.
        Do not include explanations.
        """

        response = self.ai.generate_text(prompt)

        lines = [
            line.strip()
            for line in response.splitlines()
            if line.strip()
        ]

        title = lines[0].replace("Title:", "").strip("* ")
        story = "\n".join(lines[1:]).strip()

        return {
            "title": title,
            "story": story
        }

