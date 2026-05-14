"""LangGraph workflow assembly for 司南 Harness Builder."""
from __future__ import annotations
from langgraph.graph import StateGraph, END
from .state import HarnessBuilderState
from .nodes import (
    spec_expansion,
    spec_challenge,
    brief_debate,
    wait_brief,
    brief_compile,
    architecture_draft,
    architecture_challenge,
    arch_revise,
    approval_gate,
    wait_approval,
    final_spec,
    sinan_interact,
)


def build_graph() -> StateGraph:
    """Build and return the Sinan StateGraph."""
    g = StateGraph(HarnessBuilderState)

    # Register all nodes
    g.add_node("spec_expansion", _wrap(spec_expansion.spec_expansion_node))
    g.add_node("spec_challenge", _wrap(spec_challenge.spec_challenge_node))
    g.add_node("brief_debate", _wrap(brief_debate.brief_debate_node))
    g.add_node("wait_brief", _wrap(wait_brief.wait_brief_node))
    g.add_node("brief_compile", _wrap(brief_compile.brief_compile_node))
    g.add_node("architecture_draft", _wrap(architecture_draft.architecture_draft_node))
    g.add_node("architecture_challenge", _wrap(architecture_challenge.architecture_challenge_node))
    g.add_node("arch_revise", _wrap(arch_revise.arch_revise_node))
    g.add_node("approval_gate", _wrap(approval_gate.approval_gate_node))
    g.add_node("wait_approval", _wrap(wait_approval.wait_approval_node))
    g.add_node("final_spec", _wrap(final_spec.final_spec_node))
    g.add_node("sinan_interact", _wrap(sinan_interact.sinan_interact_node))

    # Entry point
    g.set_entry_point("spec_expansion")

    # ── 需求层：拓谱 → 诘问 → 辩论 → 用户表单 → 契约 ──
    g.add_edge("spec_expansion", "spec_challenge")
    g.add_edge("spec_challenge", "brief_debate")
    g.add_edge("brief_debate", "sinan_interact")
    g.add_edge("sinan_interact", "brief_compile")

    # ── 契约后进入架构层 ──
    g.add_edge("brief_compile", "architecture_draft")

    # ── 架构层：总工 → 逆审 → 审批门 ──
    g.add_edge("architecture_draft", "architecture_challenge")
    g.add_edge("architecture_challenge", "approval_gate")
    g.add_edge("arch_revise", "architecture_draft")

    # ── 审批门条件分支 ──
    g.add_conditional_edges(
        "approval_gate",
        _approval_gate_router,
        {
            "sinan_interact": "sinan_interact",
            "final_spec": "final_spec",
        },
    )

    # ── 用户审批结果路由 ──
    g.add_conditional_edges(
        "sinan_interact",
        _approval_outcome_router,
        {
            "arch_revise": "arch_revise",
            "final_spec": "final_spec",
        },
    )

    # ── 终态 ──
    g.add_edge("final_spec", END)

    return g


def _wrap(fn):
    """Wrap a node function so it receives and returns state dicts."""
    def wrapper(state: HarnessBuilderState) -> dict:
        return fn(state)
    return wrapper


def _approval_gate_router(state: HarnessBuilderState) -> str:
    if state.get("gate_flags", {}).get("needs_user_approval"):
        return "wait_approval"
    return "final_spec"


def _approval_outcome_router(state: HarnessBuilderState) -> str:
    """Handle user approval/reject/request_changes outcome."""
    payload = state.get("resume_payload") or {}
    choice = payload.get("approval", "")

    reject_count = state.get("arch_reject_count", 0)
    if choice in ("reject", "request_changes") and reject_count >= 2:
        raise RuntimeError(
            f"Architecture rejected {reject_count} times. "
            "Maximum retry limit reached. Please review the design manually."
        )

    if choice == "approve":
        return "final_spec"
    return "arch_revise"


def compile_graph() -> StateGraph:
    """Compile and return the executable graph."""
    return build_graph().compile()
