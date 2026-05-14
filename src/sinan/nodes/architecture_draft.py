"""architecture_draft_node — 总工 (Zonggong) coordinates sub-agents to design harness architecture."""
from __future__ import annotations
import json
from ..state import HarnessBuilderState
from ..llm import get_llm_client
from ..prompts import get_prompt
from ..artifacts import (
    write_json, update_run_state, append_progress_log,
    append_decision_log, finalize_phase, get_artifact_summary,
)
from .spec_expansion import _parse_json


def architecture_draft_node(state: HarnessBuilderState) -> dict:
    update_run_state(state["run_id"], "ARCHITECTURE_DRAFT")
    append_progress_log(state["run_id"], "ARCHITECTURE_DRAFT", "Starting architecture design")

    client = get_llm_client()
    brief = state.get("user_brief_form") or state.get("requirement_pack") or {}
    brief_text = json.dumps(brief, indent=2, ensure_ascii=False)

    revision_brief = state.get("arch_revision_brief")
    revision_context = ""
    if revision_brief:
        revision_round = revision_brief.get("revision_round", "?")
        preserve = revision_brief.get("preserve_points", [])
        revision_context = (
            f"\n\n【第 {revision_round} 轮修复指令 — 请仔细阅读并针对性修复】\n"
            f"修复概述: {revision_brief.get('revision_summary', '')}\n\n"
            f"需要修复的具体问题:\n"
            + "\n".join(
                f"  - 问题: {i.get('issue', '')}\n"
                f"    上版体现: {i.get('in_previous_design', '')}\n"
                f"    修复指令: {i.get('fix_instruction', '')}"
                for i in revision_brief.get("specific_issues", [])
            )
            + f"\n\n保持不变的部分:\n  - " + "\n  - ".join(preserve) if preserve else "\n  （无）"
        )

    append_progress_log(state["run_id"], "ARCHITECTURE_DRAFT", "Calling sub-agents in parallel...")

    # Step 1: Call sub-agents in parallel for framework, memory, handoff, eval
    framework = _call_sub_agent(
        client, "zonggong_framework",
        f"User Brief Form:\n{brief_text}\n{revision_context}\n\n请设计 harness 的整体框架结构。"
    )

    memory = _call_sub_agent(
        client, "zonggong_memory",
        f"User Brief Form:\n{brief_text}\n\nFramework:\n{json.dumps(framework, indent=2, ensure_ascii=False)}\n\n请设计 agent 的记忆模块。"
    )

    handoff = _call_sub_agent(
        client, "zonggong_handoff",
        f"User Brief Form:\n{brief_text}\n\nFramework:\n{json.dumps(framework, indent=2, ensure_ascii=False)}\n\n请设计 agent 之间的交接协议。"
    )

    evaluation = _call_sub_agent(
        client, "zonggong_eval",
        f"User Brief Form:\n{brief_text}\n\nFramework:\n{json.dumps(framework, indent=2, ensure_ascii=False)}\n\n请设计评估和质量检查机制。"
    )

    append_progress_log(state["run_id"], "ARCHITECTURE_DRAFT", "Sub-agents completed, integrating...")

    # Step 2: Zonggong integrates all sub-agent outputs
    integration_prompt = get_prompt("zonggong")

    integration_user = f"""User Brief Form:
{brief_text}
{revision_context}

Framework Design:
{json.dumps(framework, indent=2, ensure_ascii=False)}

Memory Module Design:
{json.dumps(memory, indent=2, ensure_ascii=False)}

Handoff Protocol Design:
{json.dumps(handoff, indent=2, ensure_ascii=False)}

Evaluation Design:
{json.dumps(evaluation, indent=2, ensure_ascii=False)}

请整合以上所有子专家的设计，生成完整的 Harness 架构包。
确保各模块之间没有冲突，并补充以下字段：
- state_schema_summary：harness 状态必须携带的关键字段
- approval_gates：需要人工审批的阶段列表
- failure_recovery：某个步骤失败时 harness 如何降级处理
- risks_identified：架构层面的风险
- alternative_options：考虑过的其他架构方案及其被拒绝的原因
"""

    if revision_brief:
        integration_user += (
            f"\n\n【本轮修复重点】\n"
            + "\n".join(
                f"- 修复 {i.get('issue', '')}: {i.get('fix_instruction', '')}"
                for i in revision_brief.get("specific_issues", [])
            )
        )

    raw = client.generate(integration_prompt, integration_user)
    arch = _parse_json(raw, "architecture_pack")

    # Include sub-agent outputs for traceability
    arch["sub_agent_outputs"] = {
        "framework": framework,
        "memory_module": memory,
        "handoff_protocol": handoff,
        "eval_placements": evaluation,
    }

    # Versioned write: if architecture_pack.json already exists, archive old version first
    revision_round = revision_brief.get("revision_round", "?") if revision_brief else None
    version_note = f"Archived before round {revision_round} revision" if revision_round else ""
    write_json(state["run_id"], "architecture_pack.json", arch, versioned=True, version_note=version_note)

    state["architecture_pack"] = arch
    state["current_phase"] = "ARCHITECTURE_DRAFT"

    from ..artifacts import get_artifact_summary
    version_info = get_artifact_summary(state["run_id"])
    arch_versions = version_info.get("architecture_pack", {})
    arch_version_count = arch_versions.get("total_versions", 0)
    arch_current = arch_versions.get("current_version", "?")

    append_progress_log(
        state["run_id"], "ARCHITECTURE_DRAFT",
        f"Architecture Pack generated (version {arch_current}, total versions: {arch_version_count})"
    )
    append_decision_log(state["run_id"], {
        "phase": "ARCHITECTURE_DRAFT",
        "type": "artifact_generated",
        "content": "Generated Architecture Pack via multi-agent collaboration",
        "sub_agents": ["framework", "memory", "handoff", "eval"],
        "rationale": "Used Zonggong (Harness Architect) + 4 sub-agents",
    })
    finalize_phase(state["run_id"])

    return state


def _call_sub_agent(client, agent_name: str, user_prompt: str) -> dict:
    """Call a sub-agent and return parsed JSON output."""
    system = get_prompt(agent_name)
    raw = client.generate(system, user_prompt)
    return _parse_json(raw, agent_name)
