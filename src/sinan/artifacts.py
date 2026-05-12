"""Artifact persistence — run directory creation, JSON/YAML/MD file writes."""
from __future__ import annotations
import json
import os
import shutil
from pathlib import Path
from typing import Any
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RUNS_DIR = PROJECT_ROOT / "runs"


def get_run_dir(run_id: str) -> Path:
    return RUNS_DIR / run_id


def ensure_run_dir(run_id: str) -> Path:
    path = get_run_dir(run_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(run_id: str, filename: str, data: Any) -> Path:
    path = ensure_run_dir(run_id) / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return path


def write_yaml(run_id: str, filename: str, data: Any) -> Path:
    path = ensure_run_dir(run_id) / filename
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
    return path


def write_md(run_id: str, filename: str, content: str) -> Path:
    path = ensure_run_dir(run_id) / filename
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def update_run_state(run_id: str, phase: str, **kwargs) -> None:
    """Append/update phase entry in run_state.yaml."""
    state_path = ensure_run_dir(run_id) / "run_state.yaml"
    if state_path.exists():
        with open(state_path) as f:
            state = yaml.safe_load(f) or {}
    else:
        state = {
            "run_id": run_id,
            "started_at": "",
            "phase_history": [],
            "gate_status": {"spec_gate": {}, "arch_gate": {}},
            "artifact_versions": {},
        }

    state["current_phase"] = phase
    from datetime import datetime, timezone
    state["last_updated"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    if "started_at" in kwargs:
        state["started_at"] = kwargs["started_at"]

    # Append phase history entry
    entry = {
        "phase": phase,
        "entered_at": state["last_updated"],
        "exited_at": None,
        "status": "in_progress",
    }
    # Mark previous entry as completed
    for h in state.get("phase_history", []):
        if h.get("status") == "in_progress":
            h["exited_at"] = state["last_updated"]
            h["status"] = "completed"
    state.setdefault("phase_history", []).append(entry)

    with open(state_path, "w") as f:
        yaml.dump(state, f, default_flow_style=False, allow_unicode=True)


def finalize_phase(run_id: str) -> None:
    """Mark current phase as completed."""
    state_path = get_run_dir(run_id) / "run_state.yaml"
    if not state_path.exists():
        return
    with open(state_path) as f:
        state = yaml.safe_load(f) or {}
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    for h in state.get("phase_history", []):
        if h.get("status") == "in_progress":
            h["exited_at"] = now
            h["status"] = "completed"
            break
    with open(state_path, "w") as f:
        yaml.dump(state, f, default_flow_style=False, allow_unicode=True)


def append_decision_log(run_id: str, decision: dict) -> None:
    log_path = ensure_run_dir(run_id) / "decision_log.md"
    from datetime import datetime, timezone
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    entry = f"\n## [{timestamp}] {decision.get('phase', '?')} | {decision.get('type', 'decision')}\n\n"
    entry += f"**Decision:** {decision.get('content', '')}\n\n"
    if decision.get("rationale"):
        entry += f"**Rationale:** {decision['rationale']}\n\n"
    if decision.get("risks"):
        entry += f"**Risks:** {decision['risks']}\n\n"
    with open(log_path, "a") as f:
        f.write(entry)


def append_progress_log(run_id: str, phase: str, message: str) -> None:
    log_path = ensure_run_dir(run_id) / "progress_log.md"
    from datetime import datetime, timezone
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    entry = f"- [{timestamp}] **{phase}**: {message}\n"
    with open(log_path, "a") as f:
        f.write(entry)
