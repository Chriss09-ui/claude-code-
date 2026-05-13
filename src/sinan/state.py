"""HarnessBuilderState — the central state schema for the Sinan workflow."""
from __future__ import annotations
from typing import TypedDict, Optional, Literal
from datetime import datetime, timezone


class GateFlags(TypedDict, total=False):
    challenge_passed: bool
    architecture_passed: bool
    needs_user_brief: bool
    needs_user_approval: bool
    flagged_risks: list[str]
    arch_reject_count: int


class HarnessBuilderState(TypedDict):
    # ── Meta ──
    run_id: str
    started_at: str
    current_phase: str

    # ── User Input ──
    user_raw_input: str
    user_supplements: list[str]

    # ── Core Artifacts ──
    requirement_pack: Optional[dict]
    spec_review: Optional[dict]
    brief_debate: Optional[dict]
    user_brief_form: Optional[dict]
    architecture_pack: Optional[dict]
    architecture_review: Optional[dict]
    arch_revision_brief: Optional[dict]
    harness_design_draft: Optional[dict]

    # ── Gatekeeping ──
    gate_flags: GateFlags

    # ── Scribe ──
    decision_log: list[dict]
    progress_log: list[dict]
    artifact_versions: dict[str, str]

    # ── Flow Control ──
    pending_interrupt: Optional[
        Literal["user_brief", "user_approval"]
    ]
    interrupted_by: Optional[str]
    resume_payload: Optional[dict]
    arch_reject_count: int

    # ── Risk ──
    risk_register: list[dict]

    # ── Messages ──
    messages: list[dict]


def make_initial_state(run_id: str) -> HarnessBuilderState:
    return HarnessBuilderState(
        run_id=run_id,
        started_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        current_phase="INTAKE",
        user_raw_input="",
        user_supplements=[],
        requirement_pack=None,
        spec_review=None,
        brief_debate=None,
        user_brief_form=None,
        architecture_pack=None,
        architecture_review=None,
        arch_revision_brief=None,
        harness_design_draft=None,
        gate_flags=GateFlags(
            challenge_passed=False,
            architecture_passed=False,
            needs_user_brief=False,
            needs_user_approval=False,
            flagged_risks=[],
            arch_reject_count=0,
        ),
        decision_log=[],
        progress_log=[],
        artifact_versions={},
        pending_interrupt=None,
        interrupted_by=None,
        resume_payload=None,
        arch_reject_count=0,
        risk_register=[],
        messages=[],
    )
