"""
STEP 4: Reader Agent — reads long-term memory and generates a report.

This agent is completely separate from the chatbot sessions. It:
  1. Loads all findings written to memory/findings.json.
  2. Groups them by tag.
  3. Asks Claude to synthesize a structured intelligence brief.
  4. Writes the brief to memory/brief.md.

Run this after chatting with step 3 to see cross-session memory in action.
"""

import json
from pathlib import Path
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic()
MODEL = "claude-haiku-4-5-20251001"

MEMORY_FILE = Path("memory/findings.json")
OUTPUT_FILE = Path("memory/brief.md")


def load_findings() -> list[dict]:
    if not MEMORY_FILE.exists():
        print(f"No memory file found at {MEMORY_FILE}. Run step 3 first.")
        return []
    return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))


def build_context(findings: list[dict]) -> str:
    lines = []
    for f in findings:
        lines.append(f"### Finding #{f['id']} — {f['topic']} ({f['timestamp']})")
        lines.append(f"Summary: {f['summary']}")
        if f.get("tags"):
            lines.append(f"Tags: {', '.join(f['tags'])}")
        if f.get("source_urls"):
            lines.append("Sources:")
            for url in f["source_urls"]:
                lines.append(f"  - {url}")
        lines.append("")
    return "\n".join(lines)


def synthesize(findings: list[dict]) -> str:
    context = build_context(findings)
    prompt = f"""
You are an intelligence analyst. Below are research findings gathered by a search agent
across multiple sessions. Synthesize them into a structured brief with:

1. **Executive Summary** (3-5 sentences)
2. **Key Themes** (bullet list of cross-cutting patterns)
3. **Top Findings** (ranked by importance, with source attribution)
4. **Gaps & Open Questions** (what's still unknown)
5. **Recommended Next Steps**

--- FINDINGS ---
{context}
--- END FINDINGS ---

Write the brief in clean Markdown.
"""
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def run() -> None:
    print("=== Reader Agent: synthesizing long-term memory ===\n")

    findings = load_findings()
    if not findings:
        return

    print(f"Loaded {len(findings)} finding(s) from {MEMORY_FILE}\n")

    print("Generating intelligence brief...")
    brief = synthesize(findings)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(brief, encoding="utf-8")

    print(f"\nBrief written to {OUTPUT_FILE.resolve()}\n")
    print("=" * 60)
    print(brief)
    print("=" * 60)


if __name__ == "__main__":
    run()
