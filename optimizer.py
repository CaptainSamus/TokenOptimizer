"""Zero-token local Prompt Compiler & Antigravity Model Recommender."""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Literal

Domain = Literal["auto", "ue5", "coding", "research", "browser", "general"]
BudgetTier = Literal["strict_10", "balanced", "deep"]


@dataclass
class OptimizationResult:
    detected_domain: str
    complexity: str
    recommended_model: str
    recommended_thinking: str
    model_reason: str
    optimized_prompt: str
    guardrails_applied: list[str]
    estimated_naive_turns: str
    estimated_optimized_turns: str
    why_this_saves_quota: str

    def to_dict(self) -> dict:
        return asdict(self)


_DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "ue5": (
        "unreal", "ue5", "ue4", "scene", "material", "lumen", "nanite",
        "blueprint", "actor", "lighting", "photoreal", "level", "sequencer",
        "blender", "3d", "render", "shader", "mesh",
    ),
    "coding": (
        "code", "bug", "fix", "refactor", "function", "api", "script",
        "python", "typescript", "javascript", "react", "rust", "c++", "test",
        "build", "error", "app", "cli", "database", "sql",
    ),
    "browser": (
        "website", "browser", "click", "scrape", "form", "login", "page",
        "checkout", "dashboard", "youtube", "gmail",
    ),
    "research": (
        "research", "compare", "explain", "summarize", "find", "analyze",
        "docs", "documentation", "architecture", "review",
    ),
}

_HIGH_COMPLEXITY_HINTS = (
    "persistent", "autonomous", "entire", "full", "from scratch",
    "photoreal", "architecture", "migrate", "optimize", "complex",
    "multi-file", "end-to-end", "everything",
)

_LOW_COMPLEXITY_HINTS = (
    "quick", "simple", "small", "rename", "typo", "explain", "what is",
    "single", "one function", "list", "check",
)


def detect_domain(goal: str) -> str:
    lower = goal.lower()
    scores = {
        domain: sum(1 for kw in kws if kw in lower)
        for domain, kws in _DOMAIN_KEYWORDS.items()
    }
    best_domain, best_score = max(scores.items(), key=lambda item: item[1])
    return best_domain if best_score > 0 else "general"


def assess_complexity(goal: str) -> str:
    lower = goal.lower()
    high_hits = sum(1 for kw in _HIGH_COMPLEXITY_HINTS if kw in lower)
    low_hits = sum(1 for kw in _LOW_COMPLEXITY_HINTS if kw in lower)
    word_count = len(goal.split())

    if high_hits >= 2 or (high_hits >= 1 and word_count > 18):
        return "high"
    if low_hits >= 1 and high_hits == 0 and word_count <= 20:
        return "low"
    return "medium"


def recommend_model(domain: str, complexity: str, budget: BudgetTier) -> tuple[str, str, str]:
    """Return (model_name, thinking_level, reason)."""
    if budget == "strict_10":
        if complexity == "high":
            return (
                "Gemini 4 Hydrogen",
                "Medium",
                "Strict 10% budget: Hydrogen Medium keeps token cost low while having enough reasoning for structured batched scripts. Use /compact if it exceeds 6 turns.",
            )
        return (
            "Gemini 4 Hydrogen",
            "Low",
            "Strict 10% budget: Hydrogen Low is the fastest, lowest-quota option for bounded tasks and single-pass scripts.",
        )

    if budget == "balanced":
        if complexity == "high" or domain == "ue5":
            return (
                "Orchestrator (Carbon + Hydrogen) or Gemini 4 Hydrogen",
                "Medium",
                "Balanced budget: Orchestrator pairs a stronger planner with Hydrogen for execution, avoiding frontier-model rates on routine tool calls.",
            )
        return (
            "Gemini 4 Hydrogen",
            "Medium",
            "Balanced budget: Hydrogen Medium handles most coding, scripting, and research cleanly at a fraction of Neon/Carbon quota cost.",
        )

    # deep budget
    if complexity == "high":
        return (
            "Gemini 4 Carbon (or Gemini 4 Neon)",
            "High",
            "Deep mode on a complex task: Carbon/Neon High gives maximum reasoning quality—still pair with batched execution so you don't waste turns.",
        )
    return (
        "Gemini 4 Carbon",
        "Medium",
        "Deep mode on a medium/low task: Carbon Medium gives strong accuracy without paying Extra/High thinking overhead.",
    )


def _strip_wasteful_phrasing(goal: str) -> str:
    cleaned = goal.strip()
    cleaned = re.sub(
        r"\b(put it in persistent mode|in persistent mode|keep going until|do whatever it takes)\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.")
    return cleaned


def optimize_prompt(
    goal: str,
    domain: Domain = "auto",
    budget: BudgetTier = "strict_10",
) -> OptimizationResult:
    resolved_domain = detect_domain(goal) if domain == "auto" else domain
    complexity = assess_complexity(goal)
    model, thinking, model_reason = recommend_model(resolved_domain, complexity, budget)
    core_goal = _strip_wasteful_phrasing(goal)

    guardrails: list[str] = []
    domain_instructions: list[str] = []

    if resolved_domain == "ue5":
        domain_instructions.extend([
            "Execution strategy: Write ONE cohesive Python Editor script (or batch command) to create/configure the scene, lighting, and materials in a single pass—do NOT call individual spawn/modify tools one by one.",
            "Verification: Run at most 1 final viewport/render check after the script succeeds (skip intermediate screenshots).",
            "Scope: Use existing starter/project assets first; list any missing assets once instead of searching repeatedly.",
        ])
        guardrails.extend(["Single-script batching", "1 final visual check max", "No intermediate screenshots"])
    elif resolved_domain == "coding":
        domain_instructions.extend([
            "Discovery: Search with targeted patterns first and read only the relevant line ranges (avoid reading entire large files).",
            "Edits: Batch related changes together instead of making one small edit per turn.",
            "Verification: Run only the targeted test/build command once after edits are complete.",
        ])
        guardrails.extend(["Targeted line-range reads", "Batched edits", "Single targeted test run"])
    elif resolved_domain == "browser":
        domain_instructions.extend([
            "Batching: Combine multiple UI/form actions per step where possible and avoid repeated full-page screenshots.",
            "Stop condition: Pause and ask me immediately if login, payment, or an ambiguous choice is required.",
        ])
        guardrails.extend(["Minimal screenshots", "Pause on auth/ambiguity"])
    elif resolved_domain == "research":
        domain_instructions.extend([
            "Scope: Answer directly from the minimum necessary files/sources; stop once the core question is answered.",
            "Format: Concise bullet points with file paths or links—no long preamble.",
        ])
        guardrails.extend(["Minimal source reads", "Concise bullet output"])
    else:
        domain_instructions.extend([
            "Execution: Plan briefly, batch tool calls together, and avoid trial-and-error loops.",
        ])
        guardrails.extend(["Batched tool calls", "No retry loops"])

    if budget == "strict_10":
        budget_block = [
            "Budget & Turn Cap (STRICT): Target <= 5–6 tool turns total.",
            "If you hit 2 consecutive errors or need missing info, STOP and report the blocker instead of looping.",
            "Keep explanations concise (under 150 words) and avoid repeating code/outputs you already ran.",
        ]
        guardrails.extend(["Max 5-6 turns", "Stop after 2 errors", "Concise reply"])
        naive_turns = "20–40+ turns (unbounded)"
        opt_turns = "3–6 turns"
    elif budget == "balanced":
        budget_block = [
            "Budget & Turn Cap (BALANCED): Target <= 10 turns; batch operations whenever possible.",
            "If a step fails twice with the same error, pause and summarize the blocker.",
        ]
        guardrails.extend(["Max ~10 turns", "Pause on repeated error"])
        naive_turns = "20–35 turns"
        opt_turns = "6–10 turns"
    else:
        budget_block = [
            "Budget & Turn Cap (DEEP): Prioritize correctness and thorough verification, but still batch repetitive tool calls and avoid redundant full-file reads.",
        ]
        guardrails.extend(["Batched operations", "Avoid redundant reads"])
        naive_turns = "25–50 turns"
        opt_turns = "10–18 turns"

    prompt_lines = [
        f"Task: {core_goal}",
        "",
        "Constraints (Low-Token Execution):",
        *[f"- {line}" for line in domain_instructions],
        *[f"- {line}" for line in budget_block],
    ]

    why_msg = (
        "Replacing open-ended/persistent exploration with batched execution and a hard stop "
        "prevents quadratic context growth (re-sending 20+ turns of history and screenshots)."
    )

    return OptimizationResult(
        detected_domain=resolved_domain,
        complexity=complexity,
        recommended_model=model,
        recommended_thinking=thinking,
        model_reason=model_reason,
        optimized_prompt="\n".join(prompt_lines),
        guardrails_applied=guardrails,
        estimated_naive_turns=naive_turns,
        estimated_optimized_turns=opt_turns,
        why_this_saves_quota=why_msg,
    )
