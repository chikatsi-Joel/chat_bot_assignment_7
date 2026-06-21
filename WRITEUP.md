# Leçon 7 — Multi-Agent Memory System: Write-up

## What Was Built

| Step | File | What it does |
|------|------|--------------|
| 1 | `1_chatbot_basic.py` | Plain chatbot — no tools, rolling-window context (context rot visible) |
| 2 | `2_chatbot_with_search.py` | Adds `web_search` tool (Tavily API) via tool-use loop |
| 3 | `3_chatbot_with_memory_write.py` | Adds `save_to_memory` tool — persists findings to `memory/findings.json` |
| 4 | `4_reader_agent.py` | Separate agent reads the JSON store and synthesizes an intelligence brief |
| 5 | `5_improvement_loop.py` | Self-improvement loop: reviews project code every 15 min, applies one fix |

---

## Architecture Diagram

```
┌──────────────────────────────────────────┐
│  Session A (chatbot with tools)          │
│  ┌─────────────┐   ┌──────────────────┐ │
│  │ web_search  │   │ save_to_memory   │ │
│  │ (Tavily)    │   │ → findings.json  │ │
│  └─────────────┘   └────────┬─────────┘ │
└───────────────────────────-─┼───────────┘
                               │ persists
                               ▼
                     memory/findings.json   ← long-term store
                               │
                               │ reads
                               ▼
┌──────────────────────────────────────────┐
│  Session B (reader agent)                │
│  Loads JSON → Claude → brief.md          │
└──────────────────────────────────────────┘
```

---

## Key Concepts Demonstrated

### Context Rot (Step 1)
The basic chatbot keeps a rolling history capped at ~2 000 tokens. Ask it ten
questions and it will forget what you said in the first turn. This is the
fundamental limitation that motivates external memory.

### Tool Use / ReAct Loop (Steps 2–3)
Claude decides *when* to call a tool. The host code executes the call, appends
the result as a `tool_result` message, and sends it back. Claude then decides
to either call another tool or produce a final reply. This loop repeats until
`stop_reason == "end_turn"`.

### Cross-Session Memory (Steps 3–4)
`findings.json` is written by one agent and read by another, in a completely
separate Python process. This breaks the context-window barrier: knowledge
accumulates indefinitely across sessions.

### Self-Improving Agent Loop (Step 5)
The loop reads all `.py` files, asks Claude for the best single improvement,
and applies it. A `.bak` file is created before every write so no code is
permanently lost. The loop runs MAX_ITERATIONS times (default 4) then exits,
or can be stopped early with Ctrl-C.

---

## How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy env file and fill in keys
cp .env.example .env
# edit .env — add ANTHROPIC_API_KEY and TAVILY_API_KEY

# 3. Run each step in order
python 1_chatbot_basic.py           # demonstrate context rot
python 2_chatbot_with_search.py     # add web search
python 3_chatbot_with_memory_write.py  # search + save to disk

# 4. In a new terminal, run the reader agent
python 4_reader_agent.py            # synthesise memory/findings.json → memory/brief.md

# 5. Start (and observe) the improvement loop — stops after 4 cycles (~60 min)
python 5_improvement_loop.py
# Press Ctrl-C at any time to stop it cleanly
```

---

## Could I Do It All? Why or Why Not?

### What I delivered ✓
- All five code components, fully runnable.
- Seed memory file so step 4 works without completing a full session.
- Architecture that cleanly separates concerns across files.
- Safe self-improvement loop with `.bak` backups and a hard iteration cap.

### What requires you to do ✓
- **API keys**: You need a live `ANTHROPIC_API_KEY` and `TAVILY_API_KEY`. The
  code is wired but cannot call APIs without credentials.
- **Running the code**: Each step must be executed in your terminal.
- **Video**: Recording a screen capture of the running system is a manual step.
  Tools to do that: OBS Studio (free), Loom, or macOS/Windows built-in screen
  record. A typical demo flow: run steps 1 → 3 in one terminal, step 4 in
  another, start step 5 and show one cycle completing, then Ctrl-C.

### What I cannot do ✗
- **Record a video**: I have no screen-capture capability.
- **Submit to a platform**: I have no browser session to upload files.
- **Run the loop for real**: I can write and start the process but the 15-min
  wait cycles must run in your environment.

### Architectural trade-offs made
| Decision | Alternative | Reason chosen |
|---|---|---|
| JSON file as memory store | pgvector / Chroma | Zero setup — works without Docker |
| Tavily for search | SerpAPI / DuckDuckGo | Best structured API for tool use |
| Haiku as model | Sonnet / Opus | Cost-effective for a demo loop |
| Rolling trim for context rot | Summarization | Simplest way to *show* the effect |

---

## Repo Structure

```
leçon__7/
├── 1_chatbot_basic.py            # Step 1 — basic chatbot
├── 2_chatbot_with_search.py      # Step 2 — + web search
├── 3_chatbot_with_memory_write.py # Step 3 — + save to memory
├── 4_reader_agent.py             # Step 4 — reader/synthesiser
├── 5_improvement_loop.py         # Step 5 — self-improvement loop
├── requirements.txt
├── .env.example
├── WRITEUP.md                    # this file
└── memory/
    ├── findings.json             # written by step 3, read by step 4
    └── brief.md                  # generated by step 4
```
