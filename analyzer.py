"""Zero-token local Antigravity Transcript & Usage Analyzer."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


ANTIGRAVITY_DIR = Path.home() / ".gemini" / "antigravity"
DEFAULT_BRAIN_DIR = ANTIGRAVITY_DIR / "brain"
SUMMARIES_DB = ANTIGRAVITY_DIR / "conversation_summaries.db"


@dataclass
class TurnMetric:
    step_index: int
    model: str
    input_tokens: int
    cache_read_tokens: int
    output_tokens: int
    total_context_tokens: int
    tools_called: list[str]
    created_at: str


@dataclass
class Hotspot:
    kind: str
    severity: str
    detail: str
    recommendation: str


def get_live_agy_usage() -> dict[str, Any]:
    """Run `agy usage --json` locally (costs 0 tokens)."""
    try:
        proc = subprocess.run(
            ["agy", "usage", "--json"],
            capture_output=True,
            text=True,
            timeout=10,
            shell=(os.name == "nt"),
        )
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr.strip() or f"Exit code {proc.returncode}"}
        data = json.loads(proc.stdout)
        return {"ok": True, "data": data.get("command", {}).get("data", data)}
    except FileNotFoundError:
        return {"ok": False, "error": "`agy` CLI not found in PATH."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _load_conversation_titles(db_path: Path = SUMMARIES_DB) -> dict[str, dict[str, Any]]:
    """Read official Antigravity conversation titles from conversation_summaries.db (0 tokens)."""
    titles: dict[str, dict[str, Any]] = {}
    if not db_path.exists():
        return titles
    try:
        uri = f"file:{db_path.as_posix()}?mode=ro"
        with sqlite3.connect(uri, uri=True, timeout=2.0) as con:
            rows = con.execute(
                "SELECT conversation_id, title, parent_conversation_id FROM conversation_summaries"
            ).fetchall()
            for conv_id, title, parent_id in rows:
                titles[conv_id] = {
                    "title": (title or "").strip(),
                    "is_subagent": bool((parent_id or "").strip()),
                }
    except Exception:
        pass
    return titles


def discover_sessions(brain_dir: Path = DEFAULT_BRAIN_DIR, limit: int = 35) -> list[dict[str, Any]]:
    """Find local Antigravity conversation transcripts sorted by newest first."""
    if not brain_dir.exists():
        return []

    meta_map = _load_conversation_titles()
    sessions: list[dict[str, Any]] = []
    for conv_dir in brain_dir.iterdir():
        if not conv_dir.is_dir():
            continue
        transcript = conv_dir / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            continue
        stat = transcript.stat()
        meta = meta_map.get(conv_dir.name, {})
        title = meta.get("title") or _peek_first_user_prompt(transcript)
        if meta.get("is_subagent"):
            title = f"[Subagent] {title}"
        sessions.append({
            "conversation_id": conv_dir.name,
            "path": str(transcript),
            "size_kb": round(stat.st_size / 1024, 1),
            "modified_ts": stat.st_mtime,
            "title": title,
            "preview": title,
        })

    sessions.sort(key=lambda s: s["modified_ts"], reverse=True)
    return sessions[:limit]


def _peek_first_user_prompt(transcript_path: Path) -> str:
    try:
        with transcript_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                if obj.get("type") == "USER_INPUT":
                    content = obj.get("content", "")
                    content = content.replace("<USER_REQUEST>", "").replace("</USER_REQUEST>", "").strip()
                    first_line = content.splitlines()[0] if content else "(empty)"
                    return (first_line[:90] + "...") if len(first_line) > 90 else first_line
    except Exception:
        pass
    return "(no preview)"


def analyze_transcript(transcript_path: str | Path) -> dict[str, Any]:
    """Parse a transcript.jsonl and compute exact token usage + waste hotspots."""
    path = Path(transcript_path)
    if not path.exists():
        raise FileNotFoundError(f"Transcript not found: {path}")

    turns: list[TurnMetric] = []
    tool_counts: dict[str, int] = {}
    large_tool_outputs: list[dict[str, Any]] = []
    models_used: dict[str, int] = {}
    user_turns = 0

    raw_records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                raw_records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    last_tools: list[str] = []
    for rec in raw_records:
        rtype = rec.get("type")
        if rtype == "USER_INPUT":
            user_turns += 1
        elif rtype == "PLANNER_RESPONSE":
            model = rec.get("model") or "unknown"
            models_used[model] = models_used.get(model, 0) + 1
            inp = int(rec.get("input_tokens") or 0)
            cache = int(rec.get("cache_read_tokens") or 0)
            out = int(rec.get("output_tokens") or 0)
            tools = [tc.get("name", "unknown") for tc in (rec.get("tool_calls") or []) if isinstance(tc, dict)]
            for t in tools:
                tool_counts[t] = tool_counts.get(t, 0) + 1
            last_tools = tools
            turns.append(TurnMetric(
                step_index=int(rec.get("step_index") or 0),
                model=model,
                input_tokens=inp,
                cache_read_tokens=cache,
                output_tokens=out,
                total_context_tokens=inp + cache,
                tools_called=tools,
                created_at=rec.get("created_at") or "",
            ))
        elif rtype == "GENERIC":
            content = rec.get("content") or ""
            char_len = len(content)
            if char_len > 6000:
                large_tool_outputs.append({
                    "step_index": rec.get("step_index"),
                    "chars": char_len,
                    "est_tokens": round(char_len / 4),
                    "after_tools": last_tools,
                })

    total_fresh_input = sum(t.input_tokens for t in turns)
    total_cache_read = sum(t.cache_read_tokens for t in turns)
    total_output = sum(t.output_tokens for t in turns)
    peak_context = max((t.total_context_tokens for t in turns), default=0)

    hotspots = _detect_hotspots(turns, tool_counts, large_tool_outputs, models_used, peak_context)

    return {
        "path": str(path),
        "summary": {
            "user_prompts": user_turns,
            "model_turns": len(turns),
            "total_fresh_input_tokens": total_fresh_input,
            "total_cache_read_tokens": total_cache_read,
            "total_output_tokens": total_output,
            "total_all_tokens": total_fresh_input + total_cache_read + total_output,
            "peak_context_tokens": peak_context,
            "models_used": models_used,
            "tool_counts": dict(sorted(tool_counts.items(), key=lambda x: x[1], reverse=True)),
        },
        "turns": [asdict(t) for t in turns],
        "large_tool_outputs": sorted(large_tool_outputs, key=lambda x: x["chars"], reverse=True)[:10],
        "hotspots": [asdict(h) for h in hotspots],
    }


def _detect_hotspots(
    turns: list[TurnMetric],
    tool_counts: dict[str, int],
    large_tool_outputs: list[dict[str, Any]],
    models_used: dict[str, int],
    peak_context: int,
) -> list[Hotspot]:
    hotspots: list[Hotspot] = []

    if len(turns) >= 12 or peak_context >= 50000:
        hotspots.append(Hotspot(
            kind="context_growth",
            severity="high" if peak_context >= 80000 else "medium",
            detail=f"Session reached {len(turns)} model turns and {peak_context:,} peak context tokens.",
            recommendation="Run `/compact` mid-session or split independent subtasks into a new chat so turns don't keep re-reading old history.",
        ))

    if large_tool_outputs:
        biggest = large_tool_outputs[0]
        hotspots.append(Hotspot(
            kind="large_tool_output",
            severity="high" if biggest["chars"] > 15000 else "medium",
            detail=f"Tool output at step {biggest['step_index']} was {biggest['chars']:,} chars (~{biggest['est_tokens']:,} tokens) after {biggest['after_tools']}.",
            recommendation="Ask the agent to read targeted line ranges or filter command output (e.g., `Select-Object -First 30`) instead of dumping full files/logs.",
        ))

    # Detect consecutive repeated single-tool calls (retry/unbatched loop)
    streak = 1
    prev_sig = None
    max_streak = 1
    max_streak_tool = ""
    for t in turns:
        sig = tuple(t.tools_called)
        if sig and sig == prev_sig:
            streak += 1
            if streak > max_streak:
                max_streak = streak
                max_streak_tool = ", ".join(sig)
        else:
            streak = 1
        prev_sig = sig

    if max_streak >= 3:
        hotspots.append(Hotspot(
            kind="unbatched_or_retry_loop",
            severity="high" if max_streak >= 5 else "medium",
            detail=f"Repeated identical tool pattern `{max_streak_tool}` {max_streak} turns in a row.",
            recommendation="Use a batched script (one Python/PowerShell script) instead of calling tools one-by-one, and add a 'stop after 2 consecutive errors' guardrail.",
        ))

    # Check if high/extra or frontier model was used for many turns
    heavy_turns = sum(
        cnt for m, cnt in models_used.items()
        if any(k in m.lower() for k in ("neon", "carbon", "opus", "high", "extra", "xhigh"))
    )
    if heavy_turns >= 8:
        hotspots.append(Hotspot(
            kind="heavy_model_or_effort",
            severity="medium",
            detail=f"{heavy_turns} turns ran on a frontier model or High/Extra thinking level.",
            recommendation="Switch to Gemini 4 Hydrogen (Low/Medium) for routine edits/execution, or use Orchestrator so only planning uses the heavier model.",
        ))

    if not hotspots:
        hotspots.append(Hotspot(
            kind="healthy_session",
            severity="low",
            detail="No major token-waste patterns detected in this session.",
            recommendation="Keep using bounded prompts and batching!",
        ))

    return hotspots
