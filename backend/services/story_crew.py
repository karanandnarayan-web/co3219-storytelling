
import time
import os

from crewai import Agent, Task, Crew, Process, LLM


class StoryCrew:

    def __init__(self):
        self.timeout = int(os.getenv("MODEL_TIMEOUT", "90"))
        self.max_retries = int(os.getenv("MODEL_RETRIES", "1"))

        self.llm = LLM(
            model="ollama/llama3.2:1b",
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            timeout=self.timeout
        )

        self.planner = Agent(
            role="Story Planner",
            goal="Create a clear and imaginative story outline.",
            backstory="You are a creative fiction planner.",
            llm=self.llm,
            verbose=False,
            allow_delegation=False
        )

        self.character_creator = Agent(
            role="Character Creator",
            goal="Invent two fictional characters for every story.",
            backstory=(
                "You are a fiction character designer. "
                "You create original fictional people for stories."
            ),
            llm=self.llm,
            verbose=False,
            allow_delegation=False
        )

        self.writer = Agent(
            role="Story Writer",
            goal="Write a complete fictional story.",
            backstory="You write engaging fiction with dialogue and descriptive paragraphs.",
            llm=self.llm,
            verbose=False,
            allow_delegation=False
        )

        self.editor = Agent(
            role="Story Editor",
            goal="Polish the story without changing its plot.",
            backstory="You are a professional fiction editor.",
            llm=self.llm,
            verbose=False,
            allow_delegation=False
        )

    def run_stage(self, agent, description, expected_output):

        last_error = None

        for attempt in range(self.max_retries + 1):

            try:
                task = Task(
                    description=description,
                    expected_output=expected_output,
                    agent=agent
                )

                crew = Crew(
                    agents=[agent],
                    tasks=[task],
                    process=Process.sequential,
                    verbose=False
                )

                start = time.perf_counter()
                result = crew.kickoff()
                duration_ms = int(
                    (time.perf_counter() - start) * 1000
                )

                output = result.raw

                if not output or not output.strip():
                    raise RuntimeError("Agent returned an empty response.")

                return output, duration_ms

            except Exception as error:
                last_error = error

                if attempt < self.max_retries:
                    wait_seconds = 2 ** attempt
                    print(
                        f"{agent.role} failed. "
                        f"Retrying in {wait_seconds} seconds..."
                    )
                    time.sleep(wait_seconds)

        raise RuntimeError(
            f"{agent.role} failed after "
            f"{self.max_retries + 1} attempts: {last_error}"
        ) from last_error

    def generate_story(self, idea, progress_callback=None):

        def update_progress(agent, status, duration_ms=None, result=None):
            if progress_callback:
                progress_callback(
                    agent, status, duration_ms, result
                )

        # 1. Plot agent
        update_progress("Plot", "running")

        outline, plot_time = self.run_stage(
            self.planner,
            (
                f"Create a five-point outline for this fictional story idea: {idea}. "
                "Include the beginning, discovery, main problem, climax and ending. "
                "Do not write character profiles."
            ),
            "A five-point story outline."
        )

        update_progress("Plot", "complete", plot_time, outline)

        # 2. Character agent
        update_progress("Character", "running")

        character_prompt = (
            "You are writing fictional characters for a creative writing task. "
            "This is an ordinary fictional story. Invent exactly TWO characters. "
            f"Story idea: {idea}\n"
            f"Story outline: {outline}\n\n"
            "Use this exact format:\n"
            "Character 1:\n"
            "Name:\n"
            "Role in the story:\n"
            "Personality:\n"
            "Motivation:\n\n"
            "Character 2:\n"
            "Name:\n"
            "Role in the story:\n"
            "Personality:\n"
            "Motivation:\n\n"
            "Invent both characters. Do not refuse, give advice, or write the story. "
            "Return the two character profiles only."
        )

        characters, character_time = self.run_stage(
            self.character_creator,
            character_prompt,
            "Exactly two fictional character profiles using the requested format."
        )

        refusal_phrases = [
            "i can't provide",
            "i cannot provide",
            "i can't help with",
            "i cannot help with"
        ]

        invalid_characters = (
            not characters.strip()
            or any(phrase in characters.lower() for phrase in refusal_phrases)
        )

        if invalid_characters:
            characters, retry_time = self.run_stage(
                self.character_creator,
                (
                    f"Invent two imaginary characters for this story: {idea}. "
                    "Give each one a name, a role and two personality traits. "
                    "These are fictional characters. Return the two profiles only."
                ),
                "Two short fictional character profiles."
            )
            character_time += retry_time

        invalid_characters = (
            not characters.strip()
            or any(phrase in characters.lower() for phrase in refusal_phrases)
        )

        if invalid_characters:
            raise RuntimeError(
                "Character Creator failed to produce two character profiles."
            )

        update_progress(
            "Character", "complete", character_time, characters
        )

        # 3. Writing agent
        update_progress("Writer", "running")

        draft, writer_time = self.run_stage(
            self.writer,
            (
                f"Write a complete fictional story based on this idea: {idea}.\n"
                f"Use this outline:\n{outline}\n"
                f"Use these characters:\n{characters}\n"
                "Write approximately 6 to 8 paragraphs. Include dialogue, "
                "a beginning, middle, climax and satisfying ending. "
                "Start with a suitable title. Return only the story."
            ),
            "A complete fictional story in narrative paragraphs."
        )

        update_progress("Writer", "complete", writer_time, draft)

        # 4. Refinement / Editor agent
        update_progress("Editor", "running")

        edited_story, editor_time = self.run_stage(
            self.editor,
            (
                "Polish this complete fictional story. Correct spelling, "
                "grammar and sentence flow. Preserve the plot, characters "
                "and ending. Return only the complete edited story.\n\n"
                f"{draft}"
            ),
            "The complete polished fictional story."
        )

        update_progress(
            "Editor", "complete", editor_time, edited_story
        )

        return {
            "outline": outline,
            "characters": characters,
            "draft": draft,
            "story": edited_story
        }
