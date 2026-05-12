"""approval_gate_node — 守门 (Shoumen) decides if user approval is required."""
from __future__ import annotations
from ..state import HarnessBuilderState
from ..artifacts import update_run_state, append_progress_log, append_decision_log


def approval_gate_node(state: HarnessBuilderState) -> dict:
    update_run_state(state["run_id"], "APPROVAL_GATE")
    review = state.get("architecture_review") or {}
    score = review.get("challenge_score", 0)
    flagged_risks = review.get("over_engineering_flags", []) + review.get("failure_mode_omissions", [])

    # Per the spec: score >= 4 AND flagged_risks non-empty => forced approval
    needs_approval = score >= 4 and len(flagged_risks) > 0

    state["gate_flags"]["needs_user_approval"] = needs_approval
    state["gate_flags"]["architecture_passed"] = not needs_approval
    state["gate_flags"]["flagged_risks"] = flagged_risks

    state["current_phase"] = "APPROVAL_GATE"

    if needs_approval:
        state["pending_interrupt"] = "user_approval"
        append_progress_log(state["run_id"], "APPROVAL_GATE",
                            f"needs_user_approval=True (score={score}, risks={len(flagged_risks)})")
        append_decision_log(state["run_id"], {
            "phase": "APPROVAL_GATE",
            "type": "gate_decision",
            "content": "Architecture gate: user approval required",
            "rationale": f"challenge_score={score} >= 4 with {len(flagged_risks)} flagged risks",
            "risks": flagged_risks,
        })
    else:
        state["pending_interrupt"] = None
        append_progress_log(state["run_id"], "APPROVAL_GATE",
                            f"needs_user_approval=False (score={score})")
        append_decision_log(state["run_id"], {
            "phase": "APPROVAL_GATE",
            "type": "gate_decision",
            "content": "Architecture gate passed — proceeding to final compilation",
            "rationale": f"challenge_score={score} < 4 or no flagged risks",
        })

    return state
