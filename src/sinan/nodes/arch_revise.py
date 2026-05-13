"""arch_revise_node — 司南将逆审的结构化发现翻译为总工的修复指令。"""
from __future__ import annotations
import json
from ..state import HarnessBuilderState
from ..llm import get_llm_client
from ..artifacts import (
    write_json, update_run_state, append_progress_log,
    append_decision_log, finalize_phase,
)
from .spec_expansion import _parse_json


def arch_revise_node(state: HarnessBuilderState) -> dict:
    update_run_state(state["run_id"], "ARCH_REVISE")
    append_progress_log(state["run_id"], "ARCH_REVISE", "Generating revision brief for Zonggong")

    client = get_llm_client()

    arch = state.get("architecture_pack") or {}
    review = state.get("architecture_review") or {}
    brief = state.get("user_brief_form") or {}
    revision_round = state.get("arch_reject_count", 0)

    system = (
        "你是司南（Sinan）的修复协调者。\n"
        "你的任务是将逆审（Nishen）的结构化质疑，翻译为总工程师（Zonggong）的具体修复指令。\n\n"
        "输出格式（JSON）：\n"
        "{\n"
        '  "revision_summary": "本次修复的核心目标概述",\n'
        '  "specific_issues": [\n'
        '    {\n'
        '      "issue": "问题描述",\n'
        '      "in_previous_design": "在上版架构中的具体位置或体现",\n'
        '      "fix_instruction": "给总工程师的具体修复指令"\n'
        '    }\n'
        '  ],\n'
        '  "preserve_points": ["保持不变的部分列表"],\n'
        '  "revision_round": "当前是第几轮修复"\n'
        "}\n\n"
        "只输出有效 JSON，不要有其他文字。"
    )

    user = (
        f"【第 {revision_round} 轮逆审发现 — 这是第 {revision_round} 次被拒绝后的修复】\n"
        f"逆审评分: {review.get('challenge_score', '?')}/10\n"
        f"建议: {review.get('recommendation', '?')}\n\n"
        f"过度设计警告:\n"
        + "\n".join(f"  - {f}" for f in review.get("over_engineering_flags", [])) + "\n\n"
        f"交接缺口:\n"
        + "\n".join(f"  - {g}" for g in review.get("handoff_gaps", [])) + "\n\n"
        f"评估缺口:\n"
        + "\n".join(f"  - {e}" for e in review.get("eval_gaps", [])) + "\n\n"
        f"未覆盖失败模式:\n"
        + "\n".join(f"  - {f}" for f in review.get("failure_mode_omissions", [])) + "\n\n"
        f"复杂度关注:\n"
        + "\n".join(f"  - {c}" for c in review.get("cost_complexity_concerns", [])) + "\n\n"
        f"【上版架构设计】\n{json.dumps(arch, indent=2, ensure_ascii=False)}\n\n"
        f"【用户需求契约】\n{json.dumps(brief, indent=2, ensure_ascii=False)}\n\n"
        "请将以上逆审发现翻译为具体的修复指令。"
    )

    raw = client.generate(system, user)
    revision_brief = _parse_json(raw, "arch_revision_brief")

    write_json(state["run_id"], "arch_revision_brief.json", revision_brief)
    state["arch_revision_brief"] = revision_brief
    state["current_phase"] = "ARCH_REVISE"
    state["artifact_versions"]["arch_revision_brief"] = "1.0"

    issues = revision_brief.get("specific_issues", [])
    append_progress_log(
        state["run_id"], "ARCH_REVISE",
        f"Generated revision brief with {len(issues)} specific issues for Zonggong"
    )
    append_decision_log(state["run_id"], {
        "phase": "ARCH_REVISE",
        "type": "revision_brief_generated",
        "content": f"Generated revision brief: {revision_brief.get('revision_summary', '')}",
        "rationale": f"Translated Nishen's {len(issues)} findings into actionable fix instructions for Zonggong",
        "issues": [i.get("issue") for i in issues],
    })
    finalize_phase(state["run_id"])

    return state
