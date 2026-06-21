"""
STEP 1: Basic ChatBot — no tools, no memory, limited context window.

Demonstrates "context rot": as the conversation grows, the bot is forced to
truncate old messages to stay within MAX_TOKENS, so it literally forgets
what it discussed earlier in the session.
"""

import os
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic()

# Artificially small context window to accelerate context rot
MAX_TOKENS = 2000   # tokens kept in rolling history
MODEL = "claude-haiku-4-5-20251001"  # cheapest / fastest for demo

SYSTEM = (
    "You are a helpful assistant. You have NO tools, NO long-term memory, "
    "and a very small context window. If you can't remember something from "
    "earlier in this conversation, admit it openly."
)


def count_approx_tokens(messages: list[dict]) -> int:
    """Rough token count: 1 token ≈ 4 chars."""
    total = sum(len(m["content"]) for m in messages)
    return total // 4


def trim_history(messages: list[dict]) -> list[dict]:
    """Drop oldest user/assistant pairs until we're under MAX_TOKENS."""
    while count_approx_tokens(messages) > MAX_TOKENS and len(messages) > 2:
        # Remove the oldest user + assistant pair (indices 0 and 1)
        messages = messages[2:]
    return messages


def chat() -> None:
    history: list[dict] = []
    print("=== Basic ChatBot (no tools, no memory, limited context) ===")
    print("Type 'quit' to exit.\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"quit", "exit"}:
            break
        if not user_input:
            continue

        history.append({"role": "user", "content": user_input})
        history = trim_history(history)

        response = client.messages.create(
            model=MODEL,
            max_tokens=512,
            system=SYSTEM,
            messages=history,
        )

        reply = response.content[0].text
        history.append({"role": "assistant", "content": reply})

        approx = count_approx_tokens(history)
        print(f"Bot: {reply}")
        print(f"  [context ~{approx} tokens, {len(history)//2} turns kept]\n")


if __name__ == "__main__":
    chat()
