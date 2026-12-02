
import json
import os
import time
import urllib.request
import urllib.error


class AIService:

    def __init__(self):
        self.provider = os.getenv("MODEL_PROVIDER", "ollama").lower()

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        ).rstrip("/")

        self.model = os.getenv(
            "OLLAMA_MODEL",
            "llama3.2:1b"
        )

        self.timeout = int(os.getenv("MODEL_TIMEOUT", "90"))
        self.max_retries = int(os.getenv("MODEL_RETRIES", "1"))
        self.max_output_chars = int(
            os.getenv("MAX_OUTPUT_CHARS", "12000")
        )

    def generate_text(self, prompt: str) -> str:

        # Fake model for fast testing without Ollama
        if self.provider == "fake":

            if "Create two interesting characters" in prompt:
                return json.dumps({
                    "protagonist": {
                        "name": "Alex",
                        "role": "Explorer",
                        "personality": "Brave",
                        "motivation": "Find a lost city"
                    },
                    "supporting_character": {
                        "name": "Sam",
                        "role": "Friend",
                        "personality": "Clever",
                        "motivation": "Help Alex"
                    }
                })

            if "Write an engaging story" in prompt:
                return (
                    "The Lost City\n"
                    "Alex and Sam discover a hidden city."
                )

            if "Improve the grammar" in prompt:
                return "Alex and Sam discover a hidden city."

            return (
                "Beginning: Alex discovers a mystery.\n"
                "Middle: Alex faces a challenge.\n"
                "Ending: Alex solves the mystery."
            )

        # Real local Ollama model
        if self.provider != "ollama":
            raise ValueError(
                f"Unsupported MODEL_PROVIDER: {self.provider}"
            )

        url = f"{self.base_url}/api/generate"

        data = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_predict": 1200
            }
        }

        request = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )

        for attempt in range(self.max_retries + 1):

            try:
                with urllib.request.urlopen(
                    request,
                    timeout=self.timeout
                ) as response:

                    result = json.loads(
                        response.read().decode("utf-8")
                    )

                output = result.get("response", "")

                if not output:
                    raise RuntimeError(
                        "Ollama returned an empty response"
                    )

                return output[:self.max_output_chars]

            except (urllib.error.URLError, TimeoutError) as error:

                if attempt == self.max_retries:
                    raise RuntimeError(
                        f"Model request failed: {error}"
                    ) from error

                time.sleep(2 ** attempt)

        raise RuntimeError("Model request failed")
