"""CO3219 storytelling agent: one image, four roles.

The role is chosen with AGENT_NAME (plot, character, dialogue, refinement).
A request flows plot -> character -> dialogue -> refinement; each agent does
its stage, then forwards the story to NEXT_URL (if set).

LLM access: set OLLAMA_URL to use a local Ollama model. Without it the agents run in
placeholder mode so the pipeline and cluster can still be tested end to end.
"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAME = os.environ.get("AGENT_NAME", "agent")
NEXT_URL = os.environ.get("NEXT_URL", "")
PORT = int(os.environ.get("PORT", "8080"))
NODE = os.environ.get("NODE_NAME", "unknown")  # from the Kubernetes downward API
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "600"))
# Local model via Ollama
OLLAMA_URL = os.environ.get("OLLAMA_URL", "")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
USE_LLM = bool(OLLAMA_URL)

SYSTEM = {
    "plot": "You are the Plot agent of a collaborative storytelling system. "
            "Write a concise three-act plot outline (about 120 words) for the user's idea.",
    "character": "You are the Character agent. Given the story idea and plot, define 3 to 4 "
                 "characters, each with a name, a role and one defining trait. Be concise.",
    "dialogue": "You are the Dialogue agent. Given the plot and characters, write one short "
                "key scene (about 8 lines) as dialogue between the characters.",
    "refinement": "You are the Refinement agent. Combine the plot, characters and dialogue into "
                  "one polished short story (about 250 words). Fix inconsistencies and improve flow.",
}
PLACEHOLDER = {
    "plot": "Three-act outline for: {prompt}",
    "character": "Hero (brave), Mentor (wise), Rival (cunning)",
    "dialogue": "Hero: 'We start at dawn.'",
    "refinement": "Refined draft combining plot, characters and dialogue.",
}


def call_ollama(system: str, user: str) -> str:
    body = json.dumps({
        "model": OLLAMA_MODEL,
        "stream": False,
        "options": {"num_predict": MAX_TOKENS},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(OLLAMA_URL.rstrip("/") + "/api/chat", data=body,
                                 headers={"content-type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.loads(resp.read()).get("message", {}).get("content", "")


def call_llm(system: str, user: str) -> str:
    return call_ollama(system, user)


def stage_input(story: dict) -> str:
    parts = [f"Story idea: {story.get('prompt', '')}"]
    if story.get("plot"):
        parts.append(f"Plot:\n{story['plot']}")
    if story.get("characters"):
        parts.append(f"Characters:\n{story['characters']}")
    if story.get("dialogue"):
        parts.append(f"Dialogue:\n{story['dialogue']}")
    return "\n\n".join(parts)


def run_stage(story: dict) -> dict:
    key = {"plot": "plot", "character": "characters", "dialogue": "dialogue", "refinement": "final"}.get(NAME)
    mode = "ollama" if USE_LLM else "placeholder"
    if key:
        if USE_LLM:
            story[key] = call_llm(SYSTEM[NAME], stage_input(story))
        else:
            story[key] = PLACEHOLDER[NAME].format(prompt=story.get("prompt", ""))
    story.setdefault("trace", []).append({"agent": NAME, "node": NODE, "mode": mode})
    return story


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self._send(200, {"status": "ok", "agent": NAME, "node": NODE,
                             "mode": "ollama" if USE_LLM else "placeholder"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/story":
            self._send(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            story = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send(400, {"error": "invalid JSON"})
            return
        try:
            story = run_stage(story)
        except Exception as exc:  # report only the error type
            self._send(502, {"error": f"{NAME} stage failed: {type(exc).__name__}", "partial": story})
            return
        if NEXT_URL:
            req = urllib.request.Request(
                NEXT_URL + "/story",
                data=json.dumps(story).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=1500) as resp:
                    story = json.loads(resp.read())
            except Exception as exc:
                self._send(502, {"error": f"downstream call failed: {exc}", "partial": story})
                return
        self._send(200, story)

    def log_message(self, fmt, *args):
        print(f"[{NAME}] " + fmt % args, flush=True)


if __name__ == "__main__":
    print(f"[{NAME}] listening on :{PORT}, next={NEXT_URL or 'none'}, "
          f"mode={'ollama' if USE_LLM else 'placeholder'}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
