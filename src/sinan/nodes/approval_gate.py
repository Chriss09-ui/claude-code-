"""approval_gate_node — 守门 (Shoumen) uses LLM to judge whether user approval is required."""
from __future__ import annotations
import json
from ..state import HarnessBuilderState
from ..llm import get_llm_client
from ..artifacts import (
    update_run_state, append_progress_log, append_decision_log,
    finalize_phase,
)
from .spec_expansion import _parse_json


def approval_gate_node(state: HarnessBuilderState) -> dict:
    update_run_state(state["run_id"], "APPROVAL_GATE")
    append_progress_log(state["run_id"], "APPROVAL_GATE", "Shoumen evaluating approval requirement")

    review = state.get("architecture_review") or {}
    arch = state.get("architecture_pack") or {}
    brief = state.get("user_brief_form") or {}

    client = get_llm_client()

    system = (
        "你是守门（Shoumen），闸门守护者。\n"
        "你的职责是根据逆审的完整审查结果，判断系统是否需要强制要求用户审批。\n\n"
        "评估原则：\n"
        "- 不是分数高就必须审批，也不是分数低就可以跳过\n"
        "- 关键看问题是否触及 harness 的核心能力（交接、容错、评估机制）\n"
        "- 过度工程化是次要问题，不应强制阻止流程\n"
        "- 缺少交接协议、失败恢复、评估钩子等核心机制是严重问题，必须审批\n"
        "- 如果 Nishen 的 recommendation 是 'reject'，无论分数高低都必须审批\n\n"
        "输出格式（JSON）：\n"
        "{\n"
        '  "needs_approval": true或false,\n'
        '  "risk_level": "low | medium | high | critical",\n'
        '  "reasoning": "判断理由，2-3句话",\n'
        '  "key_concerns": ["最需要用户关注的1-2个核心问题"]\n'
        "}\n\n"
        "只输出有效 JSON。"
    )

    user = (
        f"【逆审（Nishen）审查结果】\n"
        f"challenge_score: {review.get('challenge_score', '?')}/10\n"
        f"recommendation: {review.get('recommendation', '?')}\n\n"
        f"over_engineering_flags（过度设计，可忽略）:\n"
        + "\n".join(f"  - {f}" for f in review.get("over_engineering_flags", []) or ["无"]) + "\n\n"
        f"handoff_gaps（交接缺口，严重）:\n"
        + "\n".join(f"  - {g}" for g in review.get("handoff_gaps", []) or ["无"]) + "\n\n"
        f"eval_gaps（评估缺口，严重）:\n"
        + "\n".join(f"  - {e}" for e in review.get("eval_gaps", []) or ["无"]) + "\n\n"
        f"failure_mode_omissions（未覆盖失败模式，严重）:\n"
        + "\n".join(f"  - {f}" for f in review.get("failure_mode_omissions", []) or ["无"]) + "\n\n"
        f"cost_complexity_concerns（复杂度问题）:\n"
        + "\n".join(f"  - {c}" for c in review.get("cost_complexity_concerns", []) or ["无"]) + "\n\n"
        f"【架构设计摘要】\n"
        f"阶段序列: {', '.join(arch.get('phase_sequence', []))}\n"
        f"审批闸门: {', '.join(arch.get('approval_gates', [])) or '无'}\n"
        f"失败恢复策略: {arch.get('failure_recovery', '未定义')}\n\n"
        f"【用户需求契约】\n"
        f"核心目标: {brief.get('primary_goal', '未定义')}\n"
        f"风险承受度: {brief.get('risk_tolerance', brief.get('risk_tolerance', '未定义'))}\n\n"
        f"请根据以上所有信息，判断是否需要用户审批。"
    )

    raw = client.generate(system, user)
    judgment = _parse_json(raw, "shoumen_judgment")

    needs_approval = judgment.get("needs_approval", False)
    risk_level = judgment.get("risk_level", "unknown")
    reasoning = judgment.get("reasoning", "")
    key_concerns = judgment.get("key_concerns", [])

    state["gate_flags"]["needs_user_approval"] = needs_approval
    state["gate_flags"]["architecture_passed"] = not needs_approval
    state["gate_flags"]["risk_level"] = risk_level
    state["gate_flags"]["shoumen_reasoning"] = reasoning
    state["gate_flags"]["key_concerns"] = key_concerns
    state["gate_flags"]["flagged_risks"] = key_concerns
    state["current_phase"] = "APPROVAL_GATE"

    if needs_approval:
        state["pending_interrupt"] = "user_approval"
        append_progress_log(
            state["run_id"], "APPROVAL_GATE",
            f"needs_user_approval=True (risk_level={risk_level}, concerns={len(key_concerns)})"
        )
        append_decision_log(state["run_id"], {
            "phase": "APPROVAL_GATE",
            "type": "gate_decision",
            "content": f"Shoumen: user approval required — risk_level={risk_level}",
            "rationale": reasoning,
            "risk_level": risk_level,
            "key_concerns": key_concerns,
            "challenge_score": review.get("challenge_score"),
            "nishen_recommendation": review.get("recommendation"),
        })
    else:
        state["pending_interrupt"] = None
        append_progress_log(
            state["run_id"], "APPROVAL_GATE",
            f"needs_user_approval=False (risk_level={risk_level})"
        )
        append_decision_log(state["run_id"], {
            "phase": "APPROVAL_GATE",
            "type": "gate_decision",
            "content": f"Shoumen: auto-pass — risk_level={risk_level}",
            "rationale": reasoning,
            "risk_level": risk_level,
        })

    finalize_phase(state["run_id"])
    return state
