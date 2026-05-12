"""brief_debate_node — 拓谱与诘问辩论对齐，输出共同问题清单供用户填写。"""
from __future__ import annotations
import json
from ..state import HarnessBuilderState
from ..llm import get_llm_client
from ..prompts import get_prompt
from ..artifacts import (
    write_json, update_run_state, append_progress_log,
    append_decision_log, finalize_phase,
)
from .spec_expansion import _parse_json


def brief_debate_node(state: HarnessBuilderState) -> dict:
    update_run_state(state["run_id"], "BRIEF_DEBATE")
    append_progress_log(state["run_id"], "BRIEF_DEBATE", "Starting Tuopu-Jiewen debate")

    client = get_llm_client()

    # 让 LLM 扮演拓谱和诘问进行一轮辩论，输出对齐结果
    system = (
        "你是辩论协调者（Debate Moderator）。\n"
        "你的任务是在拓谱（需求扩展者）和诘问（需求质疑者）之间主持一轮辩论，"
        "然后输出：(1) 双方对齐后的结论，(2) 仍存在的分歧，(3) 必须向用户确认的核心问题清单。\n\n"
        "辩论流程：\n"
        "1. 拓谱陈述其需求扩展的要点和假设\n"
        "2. 诘问提出最关键的质疑\n"
        "3. 拓谱回应质疑\n"
        "4. 双方形成共识\n"
        "5. 列出必须由用户回答的问题\n\n"
        "输出格式（JSON）：\n"
        "{\n"
        '  "tuopu_position": "拓谱的核心主张",\n'
        '  "jiewen_challenges": ["诘问提出的关键质疑"],\n'
        '  "tuopu_responses": ["拓谱的回应"],\n'
        '  "aligned_points": ["双方已达成的共识"],\n'
        '  "remaining_disagreements": ["仍存在的分歧"],\n'
        '  "user_questions": ["必须由用户回答的问题列表"]\n'
        "}\n\n"
        "只输出有效 JSON，不要有其他文字。"
    )

    rp = state.get("requirement_pack") or {}
    review = state.get("spec_review") or {}

    user = (
        f"【拓谱的需求扩展】\n{json.dumps(rp, indent=2, ensure_ascii=False)}\n\n"
        f"【诘问的审查发现】\n{json.dumps(review, indent=2, ensure_ascii=False)}\n\n"
        "请主持辩论并输出结果。"
    )

    raw = client.generate(system, user)
    debate_result = _parse_json(raw, "brief_debate")

    write_json(state["run_id"], "brief_debate.json", debate_result)
    state["brief_debate"] = debate_result
    state["current_phase"] = "BRIEF_DEBATE"
    state["artifact_versions"]["brief_debate"] = "1.0"

    user_questions = debate_result.get("user_questions", [])
    aligned_points = debate_result.get("aligned_points", [])
    remaining = debate_result.get("remaining_disagreements", [])

    append_progress_log(
        state["run_id"], "BRIEF_DEBATE",
        f"Debate complete: {len(aligned_points)} aligned, "
        f"{len(remaining)} disagreements, {len(user_questions)} user questions"
    )
    append_decision_log(state["run_id"], {
        "phase": "BRIEF_DEBATE",
        "type": "debate",
        "content": f"Tuopu-Jiewen debate: {len(aligned_points)} aligned, {len(remaining)} disagreements",
        "rationale": "辩论必须在进入架构设计前完成，确保需求共识",
        "risks": remaining,
    })
    finalize_phase(state["run_id"])

    return state
