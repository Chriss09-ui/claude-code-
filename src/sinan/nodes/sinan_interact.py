"""sinan_interact_node — 司南作为唯一用户交互接口，统一处理所有用户输入输出。"""
from __future__ import annotations
import json
from ..state import HarnessBuilderState
from ..llm import get_llm_client
from ..prompts import get_prompt
from ..artifacts import (
    write_json, update_run_state, append_progress_log,
    append_decision_log, finalize_phase,
)


# 交互类型枚举
class InteractionType:
    DEBRIEF = "debrief"       # 辩论后收集问题答案
    APPROVAL = "approval"     # 架构审批
    RISK_WARNING = "risk_warning"  # 风险警告


def sinan_interact_node(state: HarnessBuilderState) -> dict:
    """Universal sinan interaction node — all user I/O goes through here."""
    update_run_state(state["run_id"], "SINAN_INTERACT")

    client = get_llm_client()
    system = get_prompt("sinan_interact")
    interaction_type = state.get("pending_interrupt") or "unknown"

    prompt_data = _build_interaction_prompt(state, interaction_type)

    user = json.dumps(prompt_data, ensure_ascii=False, indent=2)

    raw = client.generate(system, user)
    response = _parse_interaction_response(raw, interaction_type)

    # 根据交互类型分发处理
    if interaction_type == "user_brief":
        return _handle_debrief(state, response)
    elif interaction_type == "user_approval":
        return _handle_approval(state, response)
    else:
        # Fallback: treat as debrief
        return _handle_debrief(state, response)


def _build_interaction_prompt(state: HarnessBuilderState, interaction_type: str) -> dict:
    """Build the prompt data sent to sinan LLM."""
    base = {
        "run_id": state["run_id"],
        "current_phase": state.get("current_phase", "unknown"),
        "interaction_type": interaction_type,
    }

    if interaction_type == "user_brief":
        debate = state.get("brief_debate") or {}
        base.update({
            "aligned_points": debate.get("aligned_points", []),
            "remaining_disagreements": debate.get("remaining_disagreements", []),
            "user_questions": debate.get("user_questions", []),
        })

    elif interaction_type == "user_approval":
        arch = state.get("architecture_pack") or {}
        review = state.get("architecture_review") or {}
        gate_flags = state.get("gate_flags", {})
        base.update({
            "architecture": {
                "phase_sequence": arch.get("phase_sequence", []),
                "approval_gates": arch.get("approval_gates", []),
                "failure_recovery": arch.get("failure_recovery", "未定义"),
            },
            "nishen_review": {
                "challenge_score": review.get("challenge_score", "?"),
                "recommendation": review.get("recommendation", "?"),
                "over_engineering_flags": review.get("over_engineering_flags", []),
                "handoff_gaps": review.get("handoff_gaps", []),
                "eval_gaps": review.get("eval_gaps", []),
                "failure_mode_omissions": review.get("failure_mode_omissions", []),
            },
            "shoumen_judgment": {
                "risk_level": gate_flags.get("risk_level", "unknown"),
                "reasoning": gate_flags.get("shoumen_reasoning", ""),
                "key_concerns": gate_flags.get("key_concerns", []),
            },
        })

    return base


def _parse_interaction_response(raw: str, interaction_type: str) -> dict:
    """Parse sinan's structured response from JSON."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {
            "error": f"Failed to parse sinan response for {interaction_type}",
            "raw": raw[:500],
            "interaction_type": interaction_type,
        }


def _handle_debrief(state: HarnessBuilderState, response: dict) -> dict:
    """Handle debrief interaction: show debate results and collect user answers."""
    display = response.get("display", {})
    questions = display.get("user_questions", [])
    aligned = display.get("aligned_points", [])
    remaining = display.get("remaining_disagreements", [])

    # 展示给用户
    print("\n" + "=" * 60)
    print("司南：" + display.get("header", "辩论已完成，请您填写以下信息"))
    print("=" * 60)

    if aligned:
        print(f"\n【已对齐的需求点】（{len(aligned)} 条）")
        for p in aligned:
            print(f"  ✓ {p}")

    if remaining:
        print(f"\n【仍存在分歧的点】（{len(remaining)} 条）")
        for d in remaining:
            print(f"  ? {d}")

    if questions:
        print(f"\n【需要您确认的问题】（{len(questions)} 条）")
        print(display.get("question_instruction", "请逐条回答（输入 'skip' 跳过，'done' 结束）："))

    # 收集回答
    answers = []
    for i, q in enumerate(questions, 1):
        print(f"\n  问题 {i}: {q}")
        while True:
            line = input("    > ").strip()
            if line.lower() in ("skip", "done", ""):
                answers.append(None)
                print("    [已跳过]")
                break
            answers.append(line)
            break

    # 检查未解决风险
    skipped = sum(1 for a in answers if a is None)
    unresolved_risks = len(remaining) > 0 or skipped > 0

    state["user_supplements"] = answers
    state["pending_interrupt"] = None
    state["interrupted_by"] = "user"
    state["current_phase"] = "WAIT_USER_BRIEF"

    if unresolved_risks:
        print("\n" + "!" * 60)
        print("⚠  司南提醒：以下风险尚未解决")
        print("!" * 60)
        if remaining:
            print(f"\n  辩论中仍有 {len(remaining)} 个未对齐的分歧")
        if skipped > 0:
            print(f"\n  您跳过了 {skipped} 个必须回答的问题")
        print("\n  请选择：")
        print("    [proceed]  带着这些风险继续（不推荐）")
        print("    [abort]     退出，重新开始")
        print()

        while True:
            choice = input("    > ").strip().lower()
            if choice in ("proceed", "abort"):
                break
            print("    请输入 'proceed' 或 'abort'。")

        if choice == "abort":
            print("\n  已退出。请重新运行并认真回答这些问题。")
            append_decision_log(state["run_id"], {
                "phase": "SINAN_INTERACT",
                "type": "user_aborted",
                "content": "User aborted due to unresolved debate risks",
                "rationale": f"{len(remaining)} disagreements, {skipped} skipped",
                "risks": remaining,
            })
            raise KeyboardInterrupt("用户选择退出：辩论中存在未解决的关键分歧。")

        append_decision_log(state["run_id"], {
            "phase": "SINAN_INTERACT",
            "type": "user_proceeded_with_risks",
            "content": f"User proceeded despite {len(remaining)} disagreements and {skipped} skipped",
            "risks": remaining,
        })
        state["gate_flags"]["flagged_risks"] = remaining
    else:
        append_decision_log(state["run_id"], {
            "phase": "SINAN_INTERACT",
            "type": "user_input",
            "content": f"All {len(answers)} debate questions answered",
        })

    answered = sum(1 for a in answers if a is not None)
    append_progress_log(
        state["run_id"], "WAIT_USER_BRIEF",
        f"User answered {answered}/{len(answers)} questions, {skipped} skipped"
    )
    finalize_phase(state["run_id"])
    return state


def _handle_approval(state: HarnessBuilderState, response: dict) -> dict:
    """Handle approval interaction: show architecture and collect user decision."""
    display = response.get("display", {})
    arch = state.get("architecture_pack") or {}
    review = state.get("architecture_review") or {}
    gate_flags = state.get("gate_flags", {})

    print("\n" + "=" * 60)
    print("司南：架构设计已完成，请审阅后做出决策")
    print("=" * 60)

    # 守门判断
    risk_level = gate_flags.get("risk_level", "unknown")
    reasoning = gate_flags.get("shoumen_reasoning", "")
    key_concerns = gate_flags.get("key_concerns", [])
    print("\n【守门判断】")
    print(f"  风险等级: {risk_level}")
    if reasoning:
        print(f"  判断理由: {reasoning}")
    if key_concerns:
        print(f"  重点关注:")
        for c in key_concerns:
            print(f"    · {c}")

    # 架构概览
    print("\n【架构概览】")
    phases = arch.get("phase_sequence", [])
    print(f"  阶段序列: {', '.join(phases) if phases else '未定义'}")
    gates = arch.get("approval_gates", [])
    print(f"  审批闸门: {len(gates)} 处")
    print(f"  失败恢复: {arch.get('failure_recovery', '未定义')}")

    # 逆审评分
    print("\n【逆审评分】")
    print(f"  评分: {review.get('challenge_score', '?')}/10")
    print(f"  建议: {review.get('recommendation', '?')}")

    # 逆审详细警告
    if review.get("handoff_gaps"):
        print(f"\n【交接缺口警告】({len(review['handoff_gaps'])} 条)")
        for g in review["handoff_gaps"][:3]:
            print(f"  - {g}")
    if review.get("eval_gaps"):
        print(f"\n【评估缺口警告】({len(review['eval_gaps'])} 条)")
        for e in review["eval_gaps"][:3]:
            print(f"  - {e}")
    if review.get("failure_mode_omissions"):
        print(f"\n【未覆盖失败模式】({len(review['failure_mode_omissions'])} 条)")
        for f in review["failure_mode_omissions"][:3]:
            print(f"  - {f}")
    if review.get("over_engineering_flags"):
        print(f"\n【过度设计警告】({len(review['over_engineering_flags'])} 条)")
        for f in review["over_engineering_flags"][:3]:
            print(f"  - {f}")

    # 收集选择
    print("\n" + display.get("choice_instruction", "请选择: [approve] / [reject] / [request_changes]"))
    while True:
        choice = input("  > ").strip().lower()
        if choice in ("approve", "reject", "request_changes"):
            break
        print("  无效输入。")

    state["resume_payload"] = {"approval": choice}
    state["pending_interrupt"] = None
    state["interrupted_by"] = "user"
    state["current_phase"] = "WAIT_USER_APPROVAL"

    reject_count = state.get("arch_reject_count", 0)
    if choice in ("reject", "request_changes"):
        state["arch_reject_count"] = reject_count + 1

    append_decision_log(state["run_id"], {
        "phase": "WAIT_USER_APPROVAL",
        "type": f"user_{choice}",
        "content": f"User chose '{choice}' — reject_count={state['arch_reject_count']}",
    })
    append_progress_log(
        state["run_id"], "WAIT_USER_APPROVAL",
        f"User selected: {choice} (arch_reject_count={state['arch_reject_count']})"
    )
    finalize_phase(state["run_id"])
    return state
