"""final_spec_node — 司南 compiles the final Harness Design Draft."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from ..state import HarnessBuilderState
from ..artifacts import (
    write_json, write_md, update_run_state, append_progress_log,
    append_decision_log, finalize_phase, get_artifact_summary,
)


def final_spec_node(state: HarnessBuilderState) -> dict:
    update_run_state(state["run_id"], "FINAL_SPEC")
    append_progress_log(state["run_id"], "FINAL_SPEC", "Compiling final design draft")

    arch = state.get("architecture_pack") or {}
    review = state.get("architecture_review") or {}
    brief = state.get("user_brief_form") or state.get("requirement_pack") or {}

    draft = {
        "version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "run_id": state["run_id"],
        "use_case": brief.get("use_case_summary", brief.get("primary_goal", "未定义")),
        "primary_goal": brief.get("primary_goal", "未定义"),
        "scope": {
            "inclusions": brief.get("scope_inclusions", []),
            "exclusions": brief.get("scope_exclusions", []),
        },
        "success_criteria": brief.get("success_criteria", []),
        "architecture": {
            "graph_description": arch.get("graph_description", "V1 placeholder"),
            "state_schema_summary": arch.get("state_schema_summary", {}),
            "phase_sequence": arch.get("phase_sequence", []),
            "handoff_protocol_summary": arch.get("handoff_protocol_summary", "V1 placeholder"),
            "approval_gates": arch.get("approval_gates", []),
            "failure_recovery": arch.get("failure_recovery", "V1 placeholder"),
        },
        "memory_policy_summary": arch.get("memory_policy_summary", "V1 placeholder"),
        "eval_strategy_summary": arch.get("eval_strategy_summary", "V1 placeholder"),
        "design_risks": review.get("over_engineering_flags", []) + review.get("failure_mode_omissions", []),
        "review_summary": {
            "spec_review_score": state.get("spec_review", {}).get("challenge_score", "N/A"),
            "arch_review_score": review.get("challenge_score", "N/A"),
            "spec_recommendation": state.get("spec_review", {}).get("recommendation", "N/A"),
            "arch_recommendation": review.get("recommendation", "N/A"),
        },
        "artifact_version_summary": get_artifact_summary(state["run_id"]),
    }

    write_json(state["run_id"], "harness_design_draft.json", draft)
    state["harness_design_draft"] = draft
    state["current_phase"] = "FINAL_SPEC"
    state["artifact_versions"]["harness_design_draft"] = "1.0"

    # Also write a human-readable markdown version
    md = _render_markdown(draft, state)
    write_md(state["run_id"], "harness_design_final.md", md)

    append_progress_log(state["run_id"], "FINAL_SPEC", "Final design draft compiled and saved")
    append_decision_log(state["run_id"], {
        "phase": "FINAL_SPEC",
        "type": "final_deliverable",
        "content": "Harness Design Draft v1.0 generated",
    })
    finalize_phase(state["run_id"])

    return state


def _render_markdown(draft: dict, state: HarnessBuilderState) -> str:
    md = f"""# 司南 Harness 设计稿 v{draft['version']}

**Run ID:** `{state['run_id']}`
**生成时间:** {draft['generated_at']}

---

## 一、需求确认

### 核心目标
{draft['primary_goal']}

### 范围

**包含:**
{chr(10).join(f"- {s}" for s in draft['scope']['inclusions'])}

**排除:**
{chr(10).join(f"- {s}" for s in draft['scope']['exclusions'])}

### 成功标准
{chr(10).join(f"{i+1}. {s}" for i, s in enumerate(draft['success_criteria']))}

---

## 二、架构设计

### Agent Graph
{draft['architecture']['graph_description']}

### 状态 Schema
```
{json.dumps(draft['architecture']['state_schema_summary'], indent=2, ensure_ascii=False)}
```

### 阶段序列
{chr(10).join(f"{i+1}. {p}" for i, p in enumerate(draft['architecture']['phase_sequence']))}

### 交接协议
{draft['architecture']['handoff_protocol_summary']}

### 审批闸门
{chr(10).join(f"- {g}" for g in draft['architecture']['approval_gates']) if draft['architecture']['approval_gates'] else '无'}

### 失败恢复
{draft['architecture']['failure_recovery']}

---

## 三、记忆与评估策略（V1 占位）

### Memory Policy
{draft['memory_policy_summary']}

### Eval Strategy
{draft['eval_strategy_summary']}

---

## 四、风险摘要

| 风险类型 | 描述 |
|----------|------|
"""
    for r in draft["design_risks"]:
        md += f"| 设计风险 | {r} |\n"

    spec_score = draft["review_summary"]["spec_review_score"]
    spec_rec = draft["review_summary"]["spec_recommendation"]
    arch_score = draft["review_summary"]["arch_review_score"]
    arch_rec = draft["review_summary"]["arch_recommendation"]

    md += f"""

---

## 五、审查摘要

| 审查项 | 评分 | 建议 |
|--------|------|------|
| 需求审查 | {spec_score}/10 | {spec_rec} |
| 架构审查 | {arch_score}/10 | {arch_rec} |

---

## 六、Artifact 版本历史

"""
    version_summary = draft.get("artifact_version_summary", {})
    if version_summary:
        for artifact, info in version_summary.items():
            versions = info.get("versions", [])
            if len(versions) > 1:
                md += f"**{artifact}** — 共 {info['total_versions']} 个版本\n"
                md += "| 版本 | 文件 |\n|--------|------|\n"
                for v in sorted(versions):
                    md += f"| v{v} | {artifact}_v{v}.json |\n"
                md += "\n"
    else:
        md += "无多版本历史。\n"

    md += """
---

*本设计稿由司南 Harness Builder 自动生成。*
"""
    return md
