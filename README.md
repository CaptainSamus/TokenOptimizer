# Antigravity Token Optimizer & Session Analyzer

100% local Python prototype (zero external dependencies, **0 tokens used** to run or monitor).

## Features
- **Live Quota Monitor:** Reads `agy usage --json` directly (0 tokens) to show your 5-hour and weekly Gemini & Claude/GPT quota remaining.
- **Intent → Low-Token Prompt Compiler + Model Recommender:** Translates plain-English requests (e.g. UE5 scenes, coding, research) into batched, turn-bounded prompts and recommends the right Antigravity model (`Gemini 4 Hydrogen`, `Orchestrator`, `Carbon`, or `Neon`) + thinking level (`Low`, `Medium`, `High`).
- **Transcript Post-Mortem (`transcript.jsonl`):** Parses your local Antigravity conversation logs to show exact fresh input, cache-read, and output/thinking tokens per turn, plus waste hotspots (oversized tool outputs, repeated tool loops, context bloat).

## Run
```powershell
python d:\AI\TokenOptimizer\server.py
```
This opens the local dashboard at `http://127.0.0.1:8799` (automatically picks the next free port if busy). Pass `--no-browser` if you don't want it to auto-open.
