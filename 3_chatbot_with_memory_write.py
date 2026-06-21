"""
STEP 3: ChatBot + Web Search + Write-to-Memory Tool.

Adds a second tool — save_to_memory — that writes structured findings to
./memory/findings.json so they persist across sessions (long-term memory).

The model can now:
  1. Search the web for information.
  2. Decide to save key findings to disk.

Another agent (step 4) will later read that file.
"""

import os
import json
from pathlib import Path
from datetime import datetime

import requests
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic()
TAVILY_KEY = os.getenv("TAVILY_API_KEY", "")

MODEL = "claude-haiku-4-5-20251001"
MEMORY_FILE = Path("memory/findings.json")

SYSTEM = (
    "You are a research assistant with two tools: web_search and save_to_memory. "
    "After you find useful information online, always save key findings using "
    "save_to_memory so a colleague agent can read them later. "
    "Be explicit about what you save and why."
)


# ----- Tool definitions -----
WEB_SEARCH_TOOL = {
    "name": "web_search",
    "description": "Search the internet for current information.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query."},
            "max_results": {"type": "integer", "default": 3},
        },
        "required": ["query"],
    },
}

SAVE_MEMORY_TOOL = {
    "name": "save_to_memory",
    "description": (
        "Persist a structured finding to long-term memory (a JSON file on disk). "
        "Another agent will read this file in a later session."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "topic": {"type": "string", "description": "Short label for this finding."},
            "summary": {"type": "string", "description": "2-4 sentence summary of the finding."},
            "source_urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "URLs that support this finding.",
            },
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Keywords for retrieval.",
            },
        },
        "required": ["topic", "summary"],
    },
}


# ----- Tool executors -----
def run_web_search(query: str, max_results: int = 3) -> str:
    if not TAVILY_KEY:
        return json.dumps({"error": "TAVILY_API_KEY not set."})
    url = "https://api.tavily.com/search"
    payload = {"api_key": TAVILY_KEY, "query": query, "max_results": max(1, min(max_results, 5))}
    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        results = [
            {"title": r.get("title"), "url": r.get("url"), "content": r.get("content", "")[:500]}
            for r in resp.json().get("results", [])
        ]
        return json.dumps({"results": results})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


def save_to_memory(topic: str, summary: str, source_urls: list[str] | None = None, tags: list[str] | None = None) -> str:
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)

    existing: list[dict] = []
    if MEMORY_FILE.exists():
        try:
            existing = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = []

    entry = {
        "id": len(existing) + 1,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "topic": topic,
        "summary": summary,
        "source_urls": source_urls or [],
        "tags": tags or [],
    }
    existing.append(entry)
    MEMORY_FILE.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    return json.dumps({"status": "saved", "id": entry["id"], "topic": topic})


def dispatch_tool(tool_name: str, tool_input: dict) -> str:
    if tool_name == "web_search":
        return run_web_search(tool_input["query"], tool_input.get("max_results", 3))
    if tool_name == "save_to_memory":
        return save_to_memory(
            topic=tool_input["topic"],
            summary=tool_input["summary"],
            source_urls=tool_input.get("source_urls"),
            tags=tool_input.get("tags"),
        )
    return json.dumps({"error": f"Unknown tool: {tool_name}"})


# ----- Agentic loop -----
def chat() -> None:
    history: list[dict] = []
    print("=== ChatBot + Web Search + Memory Write ===")
    print(f"Findings saved to: {MEMORY_FILE.resolve()}")
    print("Type 'quit' to exit.\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"quit", "exit"}:
            break
        if not user_input:
            continue

        history.append({"role": "user", "content": user_input})

        while True:
            response = client.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=SYSTEM,
                tools=[WEB_SEARCH_TOOL, SAVE_MEMORY_TOOL],
                messages=history,
            )

            text_parts = [b.text for b in response.content if b.type == "text"]
            tool_uses = [b for b in response.content if b.type == "tool_use"]

            if response.stop_reason == "end_turn" or not tool_uses:
                reply = " ".join(text_parts) if text_parts else "(no reply)"
                history.append({"role": "assistant", "content": response.content})
                print(f"Bot: {reply}\n")
                break

            history.append({"role": "assistant", "content": response.content})

            tool_results = []
            for tu in tool_uses:
                label = tu.input.get("query") or tu.input.get("topic") or tu.name
                print(f"  [{tu.name}: {label}]")
                result = dispatch_tool(tu.name, tu.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tu.id,
                    "content": result,
                })

            history.append({"role": "user", "content": tool_results})


if __name__ == "__main__":
    chat()
