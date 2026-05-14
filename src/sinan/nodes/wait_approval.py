"""wait_approval_node — 司南 requests user final approval."""
from __future__ import annotations
import json
from ..state import HarnessBuilderState
from ..artifacts import append_progress_log, append_decision_log


def wait_approval_node(state: HarnessBuilderState) -> dict:
    arch = state.get("architecture_pack") or {}
    review = state.get("architecture_review") or {}

    print("\n" + "=" * 60)
    print("司南：架构设计已完成，请审阅后做出决策")
    print("=" * 60)

    print("\n【架构概览】")
    print(f"  阶段序列: {', '.join(arch.get('phase_sequence', ['未定义']))}")
    print(f"  节点数: {len(arch.get('graph_description', '').split()) // 5 if arch.get('graph_description') else '?'}")
    print(f"  审批闸门: {len(arch.get('approval_gates', []))} 处")
    print(f"  失败恢复: {arch.get('failure_recovery', '未定义')}")

    print("\n【守门判断】")
    risk_level = state.get("gate_flags", {}).get("risk_level", "unknown")
    reasoning = state.get("gate_flags", {}).get("shoumen_reasoning", "")
    key_concerns = state.get("gate_flags", {}).get("key_concerns", [])
    print(f"  风险等级: {risk_level}")
    if reasoning:
        print(f"  判断理由: {reasoning}")
    if key_concerns:
        print(f"  重点关注:")
        for c in key_concerns:
            print(f"    · {c}")

    print("\n【逆审评分】")
    print(f"  评分: {review.get('challenge_score', '?')}/10")
    print(f"  建议: {review.get('recommendation', '?')}")

    if review.get("over_engineering_flags"):
        print(f"\n【过度设计警告】({len(review['over_engineering_flags'])} 条)")
        for f in review["over_engineering_flags"][:5]:
            print(f"  - {f}")
    if review.get("handoff_gaps"):
        print(f"\n【交接缺口警告】({len(review['handoff_gaps'])} 条)")
        for g in review["handoff_gaps"][:3]:
            print(f"  - {g}")
    if review.get("failure_mode_omissions"):
        print(f"\n【未覆盖失败模式】({len(review['failure_mode_omissions'])} 条)")
        for f in review["failure_mode_omissions"][:3]:
            print(f"  - {f}")

    while True:
        print("\n请选择: [approve] / [reject] / [request_changes]")
        choice = input("  > ").strip().lower()
        if choice in ("approve", "reject", "request_changes"):
            break
        print("  无效输入，请重新输入。")

    state["resume_payload"] = {"approval": choice}
    state["pending_interrupt"] = None
    state["interrupted_by"] = "user"
    state["current_phase"] = "WAIT_USER_APPROVAL"

    if choice in ("reject", "request_changes"):
        state["arch_reject_count"] = state.get("arch_reject_count", 0) + 1
        append_decision_log(state["run_id"], {
            "phase": "WAIT_USER_APPROVAL",
            "type": "user_rejection",
            "content": f"User chose '{choice}' — reject_count={state['arch_reject_count']}",
        })
    else:
        append_decision_log(state["run_id"], {
            "phase": "WAIT_USER_APPROVAL",
            "type": "user_approval",
            "content": "User APPROVED the architecture",
        })

    append_progress_log(state["run_id"], "WAIT_USER_APPROVAL",
                        f"User selected: {choice} (arch_reject_count={state.get('arch_reject_count', 0)})")

    return state
