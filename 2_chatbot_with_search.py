"""
STEP 2: ChatBot + Web Search Tool.

Adds a single tool — web_search — backed by the Tavily Search API.
The model decides when to call it; we execute the call and feed results back.

Still no persistent memory: context rot remains, but now the bot can fetch
fresh information on demand within a single session.
"""

import os
import json
import requests
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic()
TAVILY_KEY = os.getenv("TAVILY_API_KEY", "")

MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 4000   # slightly larger — tool results add bulk

SYSTEM = (
    "You are a research assistant with access to a web_search tool. "
    "Search the web whenever the user asks about current events, facts, or "
    "anything you're uncertain about. Summarize sources clearly."
)

# ----- Tool definition -----
WEB_SEARCH_TOOL = {
    "name": "web_search",
    "description": "Search the internet for up-to-date information on a query.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query to look up.",
            },
            "max_results": {
                "type": "integer",
                "description": "Number of results to return (1–5).",
                "default": 3,
            },
        },
        "required": ["query"],
    },
}


# ----- Tool executor -----
def run_web_search(query: str, max_results: int = 3) -> str:
    """Call Tavily Search API; return JSON-serialisable string of results."""
    if not TAVILY_KEY:
        return json.dumps({"error": "TAVILY_API_KEY not set — cannot search."})

    url = "https://api.tavily.com/search"
    payload = {
        "api_key": TAVILY_KEY,
        "query": query,
        "max_results": max(1, min(max_results, 5)),
        "search_depth": "basic",
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = [
            {"title": r.get("title"), "url": r.get("url"), "content": r.get("content", "")[:500]}
            for r in data.get("results", [])
        ]
        return json.dumps({"results": results})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


def dispatch_tool(tool_name: str, tool_input: dict) -> str:
    if tool_name == "web_search":
        return run_web_search(
            query=tool_input["query"],
            max_results=tool_input.get("max_results", 3),
        )
    return json.dumps({"error": f"Unknown tool: {tool_name}"})


# ----- Agentic loop -----
def chat() -> None:
    history: list[dict] = []
    print("=== ChatBot + Web Search ===")
    print("Type 'quit' to exit.\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"quit", "exit"}:
            break
        if not user_input:
            continue

        history.append({"role": "user", "content": user_input})

        # Inner loop: let the model call tools until it returns a final reply
        while True:
            response = client.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=SYSTEM,
                tools=[WEB_SEARCH_TOOL],
                messages=history,
            )

            # Collect any text content to display
            text_parts = [b.text for b in response.content if b.type == "text"]
            tool_uses = [b for b in response.content if b.type == "tool_use"]

            if response.stop_reason == "end_turn" or not tool_uses:
                reply = " ".join(text_parts) if text_parts else "(no reply)"
                history.append({"role": "assistant", "content": response.content})
                print(f"Bot: {reply}\n")
                break

            # Execute every tool the model requested
            history.append({"role": "assistant", "content": response.content})

            tool_results = []
            for tu in tool_uses:
                print(f"  [searching: {tu.input.get('query')}]")
                result = dispatch_tool(tu.name, tu.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tu.id,
                    "content": result,
                })

            history.append({"role": "user", "content": tool_results})


if __name__ == "__main__":
    chat()
