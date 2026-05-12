"""wait_brief_node — 司南向用户展示辩论结论并收集核心需求表单。"""
from __future__ import annotations
from ..state import HarnessBuilderState
from ..artifacts import append_progress_log, append_decision_log


def wait_brief_node(state: HarnessBuilderState) -> dict:
    debate = state.get("brief_debate") or {}
    user_questions = debate.get("user_questions", [])
    aligned_points = debate.get("aligned_points", [])
    remaining = debate.get("remaining_disagreements", [])

    print("\n" + "=" * 60)
    print("司南：拓谱与诘问已完成需求辩论，请您填写以下信息")
    print("=" * 60)

    # 展示辩论结论
    if aligned_points:
        print(f"\n【已对齐的需求点】（{len(aligned_points)} 条）")
        for p in aligned_points:
            print(f"  ✓ {p}")

    if remaining:
        print(f"\n【仍存在分歧的点】（{len(remaining)} 条）")
        for d in remaining:
            print(f"  ? {d}")

    # 展示必须回答的问题
    if user_questions:
        print(f"\n【需要您确认的问题】（{len(user_questions)} 条）")
        for i, q in enumerate(user_questions, 1):
            print(f"  {i}. {q}")
        print()

    answers = []
    if user_questions:
        print("请逐条回答上述问题（输入 'skip' 跳过某条，输入 'done' 结束）：")
        for i, q in enumerate(user_questions, 1):
            print(f"\n  问题 {i}: {q}")
            while True:
                line = input("    > ").strip()
                if line.lower() == "skip":
                    answers.append(None)
                    print("    [已跳过]")
                    break
                if line.lower() == "done":
                    # 停止回答，直接进入下一阶段
                    answers.append(None)
                    break
                if line:
                    answers.append(line)
                    break
                print("    请输入内容，或输入 'skip' 跳过，或 'done' 结束。")

    # 处理跳过或 done 的情况
    state["user_supplements"] = answers
    state["pending_interrupt"] = None
    state["interrupted_by"] = "user"
    state["current_phase"] = "WAIT_USER_BRIEF"

    answered = sum(1 for a in answers if a is not None)
    skipped = sum(1 for a in answers if a is None)
    append_progress_log(state["run_id"], "WAIT_USER_BRIEF",
                        f"User answered {answered}/{len(answers)} questions, {skipped} skipped")
    append_decision_log(state["run_id"], {
        "phase": "WAIT_USER_BRIEF",
        "type": "user_input",
        "content": f"User answered {answered}/{len(answers)} debate questions",
    })

    return state
