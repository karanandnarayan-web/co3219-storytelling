
import json
from backend.services.ai_service import AIService


class CharacterAgent:

    def __init__(self):
        self.ai = AIService()

    def create_characters(self, idea: str):

        prompt = f"""
        Create two interesting characters for this story idea: {idea}

        Return ONLY valid JSON using this exact structure:
        {{
            "protagonist": {{
                "name": "",
                "role": "",
                "personality": "",
                "motivation": ""
            }},
            "supporting_character": {{
                "name": "",
                "role": "",
                "personality": "",
                "motivation": ""
            }}
        }}
        """

        response = self.ai.generate_text(prompt)

        return json.loads(response)
