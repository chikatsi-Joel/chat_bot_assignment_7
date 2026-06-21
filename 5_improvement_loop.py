"""
STEP 5: Self-Improvement Loop.

Scans this project every 15 minutes and asks Claude to suggest (and apply)
one concrete improvement — better error handling, a docstring, a missing
edge case, etc.

Run:  python 5_improvement_loop.py
Stop: Ctrl-C  (or let it run MAX_ITERATIONS cycles then exit cleanly)

The loop:
  1. Reads all .py files in the project.
  2. Asks Claude to identify the single highest-value improvement.
  3. Applies the suggestion by rewriting the target file.
  4. Logs each cycle to memory/improvement_log.json.
  5. Waits INTERVAL_MINUTES before repeating.
"""

import os
import json
import time
import signal
import sys
from pathlib import Path
from datetime import datetime
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic()
MODEL = "claude-haiku-4-5-20251001"

INTERVAL_MINUTES = 15
MAX_ITERATIONS = 4       # safety cap — change to None for infinite
LOG_FILE = Path("memory/improvement_log.json")
PROJECT_DIR = Path(".")

SYSTEM = """You are an expert Python code reviewer and refactorer.
Your job is to identify the SINGLE most valuable improvement to make in this codebase
and apply it. The improvement must be:
- A real code change (not just a comment or whitespace fix)
- Safe (does not break existing behaviour)
- Focused on one file

Respond ONLY with valid JSON in this exact schema:
{
  "file": "<relative file path>",
  "reason": "<one sentence explaining why this is the top improvement>",
  "improved_code": "<complete new content of the file>"
}
"""

_stop = False


def _handle_sigint(sig, frame):  # noqa: ANN001
    global _stop
    print("\n[loop] Ctrl-C received — finishing current cycle then exiting.")
    _stop = True


signal.signal(signal.SIGINT, _handle_sigint)


def read_project_files() -> dict[str, str]:
    """Return {relative_path: content} for every .py in the project."""
    files: dict[str, str] = {}
    for p in sorted(PROJECT_DIR.glob("*.py")):
        try:
            files[p.name] = p.read_text(encoding="utf-8")
        except Exception:
            pass
    return files


def build_review_prompt(files: dict[str, str]) -> str:
    parts = ["Here is the current state of the project:\n"]
    for name, content in files.items():
        parts.append(f"--- {name} ---\n{content}\n")
    parts.append(
        "\nIdentify the single most valuable improvement and return it as JSON "
        "per the schema in your system prompt."
    )
    return "\n".join(parts)


def apply_improvement(file_path: str, new_content: str) -> bool:
    target = PROJECT_DIR / file_path
    if not target.exists():
        print(f"  [loop] WARNING: {file_path} not found — skipping write.")
        return False
    backup = target.with_suffix(".py.bak")
    backup.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
    target.write_text(new_content, encoding="utf-8")
    print(f"  [loop] Applied improvement to {file_path}  (backup → {backup.name})")
    return True


def log_cycle(cycle: int, suggestion: dict, applied: bool) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []
    if LOG_FILE.exists():
        try:
            log = json.loads(LOG_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            log = []
    log.append({
        "cycle": cycle,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "file": suggestion.get("file"),
        "reason": suggestion.get("reason"),
        "applied": applied,
    })
    LOG_FILE.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")


def run_cycle(cycle: int) -> None:
    print(f"\n{'='*60}")
    print(f"[loop] Cycle {cycle}  —  {datetime.utcnow().isoformat()}Z")
    print(f"{'='*60}")

    files = read_project_files()
    if not files:
        print("  [loop] No Python files found.")
        return

    print(f"  [loop] Reviewing {len(files)} file(s): {', '.join(files)}")

    prompt = build_review_prompt(files)

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown fences if the model wraps the JSON
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        suggestion = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"  [loop] Could not parse JSON response: {exc}\n  Raw:\n{raw[:300]}")
        log_cycle(cycle, {"error": str(exc)}, applied=False)
        return

    print(f"  [loop] Suggested improvement: {suggestion.get('reason')}")
    print(f"  [loop] Target file: {suggestion.get('file')}")

    applied = apply_improvement(
        file_path=suggestion.get("file", ""),
        new_content=suggestion.get("improved_code", ""),
    )
    log_cycle(cycle, suggestion, applied)


def main() -> None:
    print("=== Self-Improvement Loop ===")
    print(f"Interval: {INTERVAL_MINUTES} min | Max cycles: {MAX_ITERATIONS or '∞'}")
    print("Press Ctrl-C to stop cleanly.\n")

    cycle = 1
    while not _stop:
        run_cycle(cycle)

        if MAX_ITERATIONS and cycle >= MAX_ITERATIONS:
            print(f"\n[loop] Reached MAX_ITERATIONS ({MAX_ITERATIONS}). Stopping.")
            break

        if _stop:
            break

        print(f"\n[loop] Sleeping {INTERVAL_MINUTES} min until next cycle...")
        for _ in range(INTERVAL_MINUTES * 60):
            if _stop:
                break
            time.sleep(1)

        cycle += 1

    print("\n[loop] Improvement loop stopped.")
    print(f"[loop] Log at: {LOG_FILE.resolve()}")


if __name__ == "__main__":
    main()
