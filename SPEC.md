# 司南 Harness Builder — 总体技术设计 v0.1

## 1. 项目定位理解

司南是一个**元 harness 构建系统**：它不直接帮用户完成任务，而是引导用户从模糊想法出发，通过结构化、多阶段、有人类审批闸门的工作流，最终产出一个可构建、可测试的 agentic harness 设计。

核心矛盾是：**用户需求是模糊的，但 harness 构建需要精确**。系统的职责是在模糊与精确之间搭建一座桥梁——通过阶段式扩展、挑战审查、人工审批，逐步将自然语言压缩为结构化的 artifact，最终交付一个经过风险审查的 harness 设计方案。

这不是一个"多 agent 聊天"系统。它是一个**状态机驱动的流水线**：每个阶段有明确的输入、输出、验收标准和出口条件；重大决策必须经过守门的 Gate 审查；用户在任何高风险转向前必须做出明确的审批选择。

---

## 2. 为什么适合用 LangGraph

| 维度 | 司南的需求 | LangGraph 的能力 |
|------|------------|-----------------|
| 状态机 | 12 个阶段的显式流转 | `StateGraph` + 条件边 |
| 多节点编排 | 8 个角色的有序协作 | 节点作为函数，可串可并 |
| 人工审批闸门 | 流程暂停，等用户确认 | `interrupt()` + `resume()` |
| checkpoint / resume | 可中断、可恢复 | 内置持久化 checkpoint |
| artifact 传递 | 结构化 artifact 跨节点交接 | shared `State` 对象 |
| 条件分支 | 根据阶段类型决定走向 | `conditional_edges` |
| 审查闸门 | 风险评估决定是否放行 | 节点内逻辑 + 边路由 |
| 可观测性 | 需要知道"当前在哪" | 状态快照 / step 记录 |

LangGraph 解决了工程化的核心痛点：让状态机从"概念图"变成"可执行、可中断、可持久化的 workflow"。如果用纯代码手写状态机，大量精力会消耗在状态传递、checkpoint、interrupt 的胶水代码上，而不是业务逻辑。

---

## 3. 总体分层架构

```
┌─────────────────────────────────────────────────┐
│              用户交互层 (User Layer)              │
│         司南 (Lead Orchestrator) 唯一入口         │
│      自然语言输入 → 结构化输出 → 用户审批反馈      │
└─────────────────────────────────────────────────┘
                        │
┌─────────────────────────────────────────────────┐
│              控制层 (Control Layer)               │
│   守门 (Gatekeeper)  ·  书记 (Scribe)            │
│  状态转移控制 · 闸门判断 · 审计日志维护            │
└─────────────────────────────────────────────────┘
                        │
┌─────────────────────────────────────────────────┐
│              需求层 (Requirement Layer)           │
│  拓谱 (Spec Expander) · 诘问 (Spec Challenger)   │
│  · 契约 (Brief Compiler)                        │
│  模糊想法 → 需求包 → 审查报告 → 确认单            │
└─────────────────────────────────────────────────┘
                        │
┌─────────────────────────────────────────────────┐
│              架构层 (Architecture Layer)          │
│  总工 (Harness Architect) · 逆审 (Arch Challenger)│
│  需求包 → 架构设计包 → 架构反审报告              │
└─────────────────────────────────────────────────┘
                        │
┌─────────────────────────────────────────────────┐
│              构建层 (Build Layer) — V1 暂不实现    │
│  工匠 (Builder) · 巡检 (QA Inspector) · 回炉     │
└─────────────────────────────────────────────────┘
```

**分层原则**：
- 上层调用下层作为工具，不跨层随意调度
- 需求层和架构层各自有独立的进入/退出条件
- 控制层嵌入每个阶段出口，是所有阶段共享的守卫
- V1 只实现前两层 + 架构层，不做构建层

---

## 4. V1 MVP 范围

### 4.1 包含的部分

**角色（13 个）：**
1. 司南 — 主控入口，维护状态机，调度专家 agent
2. 守门 — 判断是否需要用户最终审批，决定架构层流向
3. 书记 — 维护 decision_log、progress_log、artifact version
4. 拓谱 — 将自然语言扩展为结构化 Requirement Pack
5. 诘问 — 审查需求中的模糊点、冲突、隐藏假设
6. 辩论协调 — 主持拓谱-诘问辩论，生成用户问题清单
7. 契约 — 生成用户需求确认单
8. 总工 — 协调多个子 agent 设计 harness 架构
9. 框架设计师 — 总工的子 agent，设计 agent graph 结构
10. 记忆设计师 — 总工的子 agent，设计记忆机制
11. 交接设计师 — 总工的子 agent，设计 agent 间交接协议
12. 评估专家 — 总工的子 agent，设计评估和质量检查机制
13. 逆审 — 架构反审，识别高风险决策

**流程阶段（9 个，固定串行）：**
1. INTAKE — 接收用户原始想法
2. SPEC_EXPANSION — 需求扩展（拓谱）
3. SPEC_CHALLENGE — 需求审查（诘问）
4. BRIEF_DEBATE — 辩论对齐（拓谱+诘问），输出用户问题清单
5. WAIT_USER_BRIEF — 用户填写辩论后的核心问题表单（**无论审查评分如何，每次必问**）
6. BRIEF_COMPILE — 合并辩论结论+用户答案（契约）
7. ARCHITECTURE_DRAFT — 架构设计（总工）
8. ARCHITECTURE_CHALLENGE — 架构反审（逆审）
9. USER_APPROVAL — 用户最终审批

**产出：**
- 一份完整的 **Harness 设计稿**（包含架构图文字描述、artifact 清单、关键决策说明）
- 所有过程 artifact 作为中间交付物
- decision_log 和 progress_log 全程可审计

### 4.2 不做什么（V1 边界）

- 不自动写代码（构建层全砍）
- 不执行 shell 命令
- 不调用外部 API（除了 LLM 调用）
- 不做向量存储 / 长期记忆（memory_policy 设计文件本身，但不实现持久化存储）
- 不做多 agent 并行执行
- 不做自动回归测试
- 不做 sandbox 执行环境
- 不做生产级安全隔离
- 不用真实数据库（所有状态存 YAML/JSON 文件）

---

## 5. V1 不做什么

同 4.2，作为独立章节强调：

V1 是**设计稿交付系统**，不是**代码执行系统**。最终产出物是一组 Markdown/YAML 文件，描述"这个 harness 应该如何构建"。用户拿到设计稿后，可以自行构建，或将设计稿喂给后续的 Builder agent。

这确保了 V1 的核心价值（结构化需求 + 审查过的架构）在最小工程量下兑现，同时为 V2 的自动构建保留了所有必要的 artifact 接口。

---

## 6. V1 LangGraph State Schema 设计

```python
from typing import TypedDict, Optional
from datetime import datetime

class HarnessBuilderState(TypedDict):
    # ── 元信息 ──
    run_id: str                              # 本次 run 的唯一 ID
    started_at: str                           # ISO timestamp
    current_phase: str                        # 当前大阶段

    # ── 用户输入 ──
    user_raw_input: str                       # 用户原始输入
    user_supplements: list[str]              # 用户在 WAIT_USER_BRIEF 阶段的补充

    # ── 核心 artifact（JSON-serializable content） ──
    requirement_pack: Optional[dict]          # 拓谱产出
    spec_review: Optional[dict]                # 诘问产出
    brief_debate: Optional[dict]               # 辩论协调产出
    user_brief_form: Optional[dict]            # 契约产出
    architecture_pack: Optional[dict]          # 总工产出
    architecture_review: Optional[dict]        # 逆审产出
    harness_design_draft: Optional[dict]       # 整合版最终设计稿

    # ── 守门相关 ──
    gate_flags: dict                          # 各种 gate 的判断结果
    # gate_flags 包含:
    #   - architecture_passed: bool           # 架构 Gate 是否通过
    #   - needs_user_approval: bool            # 是否需要用户最终审批
    #   - flagged_risks: list[str]            # 本次 Gate 标记的风险项
    #   - arch_reject_count: int              # 架构拒绝次数（防死循环）

    # ── 书记相关 ──
    decision_log: list[dict]                  # 重大决策列表
    progress_log: list[dict]                  # 阶段进度记录
    artifact_versions: dict                   # 每个 artifact 的版本/更新时间

    # ── 流程控制 ──
    pending_interrupt: Optional[str]          # 当前等待的 interrupt 类型
    # 值为 None | "user_brief" | "user_approval" | "continue"
    interrupted_by: Optional[str]              # 被谁中断：user | system
    resume_payload: Optional[dict]            # resume 时的用户返回数据

    # ── 风险登记 ──
    risk_register: list[dict]                  # 识别的风险项列表

    # ── 消息历史（仅用于 LLM 上下文） ──
    messages: list[dict]                       # 对话消息记录（HumanMessage / AIMessage 结构）
```

**设计原则：**
- 所有 artifact 作为 `dict`（可 JSON 序列化）存在 state 中，而非文件路径引用——确保 checkpoint 包含完整上下文
- 文件持久化由书记在节点退出时写入磁盘，state 中保留内存副本
- `pending_interrupt` 是 LangGraph `interrupt()` 的配套字段，用于在 `after_override` 或 `resume` 时判断恢复逻辑

---

## 7. V1 节点列表

| # | 节点名 | 对应角色 | 阶段 |
|---|--------|---------|------|
| 1 | `intake_user_input` | 司南 | INTAKE（CLI 入口，非图节点） |
| 2 | `spec_expansion` | 拓谱 | SPEC_EXPANSION |
| 3 | `spec_challenge` | 诘问 | SPEC_CHALLENGE |
| 4 | `brief_debate` | 辩论协调 | BRIEF_DEBATE |
| 5 | `wait_brief` | 司南 | WAIT_USER_BRIEF |
| 6 | `brief_compile` | 契约 | BRIEF_COMPILE |
| 7 | `architecture_draft` | 总工 | ARCHITECTURE_DRAFT |
| 8 | `architecture_challenge` | 逆审 | ARCHITECTURE_CHALLENGE |
| 9 | `approval_gate` | 守门 | 门控（条件分支） |
| 10 | `wait_approval` | 司南 | USER_APPROVAL |
| 11 | `final_spec` | 司南 | FINAL_SPEC |

**关键变更**：需求层不再有条件分支。拓谱-诘问辩论后，**必须**向用户收集核心问题表单，然后由契约合并。

---

## 8. 每个节点的职责、输入、输出

### 8.1 `intake_user_input`（司南）

- **职责**：接收用户自然语言输入，写入 `user_raw_input`，初始化 `run_id`、`started_at`、`current_phase = "INTAKE"`、`messages` 初始记录
- **输入**：`state.user_raw_input`（用户第一次输入的内容）
- **输出**：更新 `state.run_id`、`state.started_at`、`state.current_phase`、`state.messages`
- **验收**：run_id 非空，timestamp 有效，原始输入完整记录
- **注意**：此节点作为 CLI 入口在图外调用，不是 StateGraph 中的节点

---

### 8.2 `spec_expansion`（拓谱）

- **职责**：读取 `user_raw_input`，通过 LLM 扩展为结构化 `requirement_pack`
- **输入**：`state.user_raw_input`、`state.messages`
- **输出**：写入 `state.requirement_pack`，书记记录版本，写入磁盘 `requirement_pack.json`
- **requirement_pack 内容**：
  - `use_case_summary`：一句话描述
  - `primary_goal`：用户真正想解决的核心问题
  - `stakeholders`：谁是最终用户
  - `scope_inclusions`：明确包含的部分
  - `scope_exclusions`：明确排除的部分
  - `success_criteria`：可验证的成功标准（至少 3 条）
  - `assumptions`：拓谱识别出的假设
  - `known_constraints`：已知约束（预算、延迟、合规等）
  - `persona_qualities`：agent 应具备的"人格"属性（谨慎/大胆/保守等）
  - `risk_tolerance`：风险承受级别（保守/中等/激进）

---

### 8.3 `spec_challenge`（诘问）

- **职责**：读取 `requirement_pack`，以"怀疑一切"的态度审查，输出 `spec_review`
- **输入**：`state.requirement_pack`
- **输出**：写入 `state.spec_review`，更新 `state.risk_register`，写入磁盘 `spec_review.json`
- **spec_review 内容**：
  - `ambiguities`：模糊点列表（每条附"如果不澄清会有什么风险"）
  - `conflicts`：需求内部冲突
  - `hidden_assumptions`：未明确表达的假设
  - `unverifiable_goals`：无法客观验证的目标
  - `edge_cases`：未覆盖的边界情况
  - `challenge_score`：`int`（0-10，越高表示需求质量越差，越需要澄清）
  - `recommendation`："clarify_then_pass" / "pass" / "reject"

---

### 8.4 `brief_debate`（辩论协调）

- **职责**：主持拓谱与诘问之间的辩论，找出共识和分歧，生成需要用户回答的核心问题清单
- **输入**：`state.requirement_pack`、`state.spec_review`
- **输出**：写入 `state.brief_debate`，写入磁盘 `brief_debate.json`
- **brief_debate 内容**：
  - `tuopu_position`：拓谱的立场总结
  - `jiewen_challenges`：诘问的质疑列表
  - `tuopu_responses`：拓谱对每条质疑的回应
  - `aligned_points`：双方达成共识的结论
  - `remaining_disagreements`：仍有分歧的议题
  - `user_questions`：需要用户亲自回答的核心问题列表
- **设计原则**：无论诘问的 `challenge_score` 高低，辩论都会执行。辩论的核心价值是对齐拓谱和诘问的视角，并提取出只有用户才能回答的问题

---

### 8.5 `wait_brief`（司南）

- **职责**：向用户展示辩论结论（共识点、分歧点），逐条询问辩论产生的 `user_questions`，收集用户答案
- **输入**：`state.brief_debate`（共识、分歧、问题列表）
- **输出**：写入 `state.user_supplements`
- **行为**：
  1. 打印辩论对齐的结论（aligned_points）
  2. 打印仍有分歧的议题（remaining_disagreements）
  3. 逐条展示 `user_questions` 并收集用户回答（支持 `skip` 跳过单条，`done` 结束所有）
- **V1 实现**：使用 `input()` 同步模拟，接口保持与 LangGraph `interrupt()`/`resume()` 兼容
- **关键变更**：此节点**必须执行**，不受 challenge_score 影响。需求层没有条件分支

---

### 8.6 `brief_compile`（契约）

- **职责**：合并辩论结论（共识+分歧）与用户回答，通过 LLM 生成结构化 `user_brief_form`
- **输入**：`state.requirement_pack`、`state.spec_review`、`state.brief_debate`、`state.user_supplements`
- **输出**：写入 `state.user_brief_form`，写入磁盘 `user_brief_form.json`
- **user_brief_form 内容**：
  - `confirmed_requirements`：用户确认的需求点
  - `rejected_suggestions`：用户拒绝的候选需求
  - `supplementary_notes`：用户补充的额外信息
  - `priority_order`：优先级排序（must_have / should_have / nice_to_have）
  - `constraints_final`：最终约束清单
  - `sign_off_timestamp`：确认时间
  - `brief_version`：版本号

---

### 8.7 `architecture_draft`（总工）

- **职责**：协调多个子专家 agent 设计 harness 的不同模块，最终整合为完整的架构包
- **输入**：`state.user_brief_form`、`state.requirement_pack`
- **输出**：写入 `state.architecture_pack`，写入磁盘 `architecture_pack.json`

**多 agent 协作流程**：

1. **并行调用子 agent**（4 个子专家同时执行）：
   - `zonggong_framework`（框架设计师）：设计 agent graph 的节点、边、条件路由
   - `zonggong_memory`（记忆设计师）：设计 working/project/long-term memory 机制
   - `zonggong_handoff`（交接设计师）：设计 agent 之间的上下文传递协议
   - `zonggong_eval`（评估专家）：设计评估触发时机和质量门槛

2. **总工整合**：收集所有子模块设计，处理模块间依赖和冲突，生成完整架构包

- **architecture_pack 内容**：
  - `graph_description`：agent graph 的文字描述（节点列表、边列表、条件边规则）
  - `state_schema_summary`：关键状态字段设计
  - `phase_sequence`：大阶段流转顺序
  - `sub_agent_outputs`：子 agent 的原始输出（可追溯）
    - `framework`：框架设计
    - `memory_module`：记忆模块设计
    - `handoff_protocol`：交接协议设计
    - `eval_placements`：评估节点设计
  - `handoff_protocol_summary`：子 agent 交接协议的摘要
  - `approval_gates`：所有 human-in-the-loop 节点位置
  - `failure_recovery`：失败时的降级策略
  - `risks_identified`：总工自己识别的风险项
  - `alternative_options`：考虑过但未采纳的备选方案及原因

---

### 8.8 `architecture_challenge`（逆审）

- **职责**：读取 `architecture_pack`，以"找茬"视角审查架构
- **输入**：`state.architecture_pack`、`state.user_brief_form`
- **输出**：写入 `state.architecture_review`，写入磁盘 `architecture_review.json`
- **architecture_review 内容**：
  - `over_engineering_flags`：过度复杂的部分
  - `handoff_gaps`：agent 交接中的信息丢失风险
  - `eval_gaps`：缺少评估机制的部分
  - `failure_mode_omissions`：未覆盖的失败模式
  - `cost_complexity_concerns`：风险/成本/复杂度不成比例的地方
  - `challenge_score`：`int`（0-10）
  - `recommendation`："pass" / "revise" / "reject"

---

### 8.9 `approval_gate`（守门）

- **职责**：读取 `architecture_review`，决定流程走向——进入用户审批还是直接输出最终设计
- **输入**：`state.architecture_review`
- **输出**：更新 `state.gate_flags`，返回路由决策
- **Gate 逻辑**（条件边路由）：
  - `recommendation == "pass"` 且 `challenge_score <= 3` → 直接进入 `final_spec`
  - 其他情况 → 进入 `wait_approval`（用户审批）

---

### 8.10 `wait_approval`（司南）

- **职责**：展示架构概览和逆审报告，等待用户最终审批
- **输入**：`state.architecture_pack`、`state.architecture_review`
- **输出**：更新 `state.harness_design_draft`
- **用户操作**：
  - `approve` → 流程进入 `final_spec`
  - `reject` → 流程返回 `architecture_draft` 重新设计
- **防死循环**：`arch_reject_count >= 2` 时强制进入 `final_spec`，输出已有产物
- **V1 实现**：使用 `input()` 同步模拟

---

### 8.11 `final_spec`（司南）

- **职责**：整合所有 artifact，生成最终交付的 Harness 设计稿
- **输入**：所有 `state` 中的 artifact
- **输出**：写入 `state.harness_design_draft`（完整版）、写入磁盘 `harness_design_draft.json` 和 `harness_design_final.md`
- **验收**：产出的设计稿包含完整上下文，用户可据此构建 harness

---

### 书记（Scribe）机制说明

书记不是图中的独立节点，而是嵌入在每个节点退出时的辅助函数。通过 `artifacts.py` 中的 `finalize_phase()`、`append_decision_log()`、`append_progress_log()` 等工具函数实现。

- **触发时机**：每个主要节点完成时调用
- **产出**：`run_state.yaml`、`decision_log.md`、`progress_log.md`、各 artifact JSON 文件
- **设计原则**：书记逻辑不依赖 LLM，是纯 IO 操作

---

## 9. 条件边设计

需求层为**固定串行**：spec_expansion → spec_challenge → brief_debate → wait_brief → brief_compile → architecture_draft。

仅**架构层**存在条件分支：

```
ARCHITECTURE_DRAFT (architecture_draft)
    │
    ▼
ARCHITECTURE_CHALLENGE (architecture_challenge)
    │
    ▼
approval_gate  ←── 条件边路由
    │
    ├── score <= 3 && recommendation == "pass" ──→ [final_spec] ──→ END
    │
    └── 其他情况 ──────────────────────────────────→ [wait_approval]
                                                        │
                                                        ▼
                                              wait_approval  ←── 条件边
                                                        │
                                                        ├── approve ──→ [final_spec] ──→ END
                                                        │
                                                        └── reject ──→ [architecture_draft]
                                                           (arch_reject_count < 2)
                                                        │
                                                        └── reject ──→ [final_spec]
                                                           (arch_reject_count >= 2，强制停止)
```

**LangGraph `conditional_edges` 实现：**

```python
def approval_gate_router(state: HarnessBuilderState) -> str:
    review = state.get("architecture_review") or {}
    score = review.get("challenge_score", 0)
    rec = review.get("recommendation", "")
    if score <= 3 and rec == "pass":
        return "final_spec"
    return "wait_approval"

def approval_outcome_router(state: HarnessBuilderState) -> str:
    if state.get("approval_decision") == "approved":
        return "final_spec"
    count = state.get("arch_reject_count", 0)
    if count >= 2:
        return "final_spec"  # force stop
    return "architecture_draft"

graph.add_conditional_edges(
    "approval_gate",
    approval_gate_router,
    {"final_spec": "final_spec", "wait_approval": "wait_approval"},
)

graph.add_conditional_edges(
    "wait_approval",
    approval_outcome_router,
    {"final_spec": "final_spec", "architecture_draft": "architecture_draft"},
)
```

---

## 10. Human-in-the-loop Interrupt 设计

### 10.1 `wait_brief`（辩论后用户表单）

- **触发时机**：拓谱-诘问辩论完成后，每次必触发（无条件）
- **中断期间**：用户看到辩论共识点、分歧点、以及需要用户亲自回答的问题列表
- **恢复方式**：用户提供回答后，流程继续进入 `brief_compile`
- **V1 实现**：在节点内使用 `input()` 同步模拟 interrupt，支持 `skip` 跳过单题，`done` 结束全部
- **设计原则**：这是需求层的唯一人类交互点，辩论是系统自动的，但问题回答必须由用户本人完成

### 10.2 `wait_approval`（架构审批）

- **触发时机**：`approval_gate` 判断 `architecture_review` 存在问题（score > 3 或 recommendation != "pass"）
- **中断期间**：workflow 暂停，用户看到架构设计 + 逆审报告 + 风险摘要
- **恢复方式**：用户提供 Approve / Reject，调用 `graph.resume()` 或 V1 中 `input()` 模拟
- **Reject 处理**：
  - `arch_reject_count < 2` → 返回 `architecture_draft` 重新设计
  - `arch_reject_count >= 2` → 强制进入 `final_spec`，输出已有产物
- **无条件通过**：当逆审评分为 0-3 且 recommendation 为 "pass" 时，`wait_approval` 被跳过，流程自动进入 `final_spec`

---

## 11. Artifact 目录结构

```
/Users/chriss/Desktop/harness/
├── CLAUDE.md                                  # 项目说明
├── SPEC.md                                    # 本设计文档
│
├── src/
│   ├── __init__.py
│   ├── graph/
│   │   ├── __init__.py
│   │   ├── builder.py                        # LangGraph StateGraph 构造
│   │   ├── state.py                          # HarnessBuilderState 定义
│   │   └── routers.py                        # 条件边路由函数
│   │
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── intake.py                          # intake_user_input
│   │   ├── expander.py                        # expand_requirement (拓谱)
│   │   ├── challenger_spec.py                 # challenge_spec (诘问)
│   │   ├── gate_spec.py                       # check_spec_gate (守门)
│   │   ├── wait_brief.py                      # wait_user_brief_input
│   │   ├── compiler_brief.py                  # compile_user_brief (契约)
│   │   ├── architect.py                       # design_architecture (总工)
│   │   ├── challenger_arch.py                  # challenge_architecture (逆审)
│   │   ├── gate_arch.py                        # check_arch_gate (守门)
│   │   ├── wait_approval.py                    # wait_user_approval
│   │   ├── final_design.py                     # compile_final_design
│   │   └── scribe.py                           # update_scribe (书记)
│   │
│   ├── agents/
│   │   ├── __init__.py
│   │   └── llm.py                              # LLM 调用封装
│   │
│   └── main.py                                # 入口脚本
│
├── artifacts/                                 # 各次 run 的 artifact 输出
│   └── runs/
│       └── {run_id}/
│           ├── run_state.yaml
│           ├── requirement_pack.json
│           ├── spec_review.json
│       ├── brief_debate.json
│       ├── user_brief_form.json
│       ├── architecture_pack.json
│       ├── architecture_review.json
│           ├── harness_design_final.md
│           ├── decision_log.md
│           ├── progress_log.md
│           ├── risk_register.yaml
│           └── notifications/                 # 非阻塞通知文件
│               └── arch_summary.md
│
├── tests/
│   ├── __init__.py
│   ├── test_graph.py                          # 图结构测试
│   ├── test_nodes.py                          # 节点单元测试
│   └── test_gates.py                          # Gate 逻辑测试
│
└── requirements.txt
```

**目录设计原则**：
- `src/` 下代码只读写 `artifacts/runs/{run_id}/`，不读写其他位置
- 每次 run 产生独立的 artifact 目录，便于审计和对比
- 所有 artifact 文件名和格式在 v0.1 锁定，不做动态命名

---

## 12. run_state 设计

`run_state.yaml` 是当前 run 的运行时快照（与 LangGraph checkpoint 是两个层次）：

```yaml
run_id: "run_20260424_143052"
started_at: "2026-04-24T14:30:52+08:00"
current_phase: "ARCHITECTURE_DRAFT"
last_updated: "2026-04-24T14:35:21+08:00"

phase_history:
  - phase: "INTAKE"
    entered_at: "2026-04-24T14:30:52+08:00"
    exited_at: "2026-04-24T14:30:55+08:00"
    status: "completed"
  - phase: "SPEC_EXPANSION"
    entered_at: "2026-04-24T14:30:55+08:00"
    exited_at: "2026-04-24T14:31:30+08:00"
    status: "completed"
  - phase: "SPEC_CHALLENGE"
    entered_at: "2026-04-24T14:31:30+08:00"
    exited_at: "2026-04-24T14:32:10+08:00"
    status: "completed"
  - phase: "WAIT_USER_BRIEF"
    entered_at: "2026-04-24T14:32:10+08:00"
    exited_at: "2026-04-24T14:33:45+08:00"
    status: "completed"
  - phase: "ARCHITECTURE_DRAFT"
    entered_at: "2026-04-24T14:33:45+08:00"
    exited_at: null
    status: "in_progress"

gate_status:
  spec_gate:
    passed: true
    score: 5
    needs_user_brief: false
    flagged_risks: []
  arch_gate:
    passed: null
    score: null
    needs_user_approval: null
    flagged_risks: []

interrupt_state:
  pending: null
  interrupted_by: null
  resume_count: 0

artifact_versions:
  requirement_pack: "1.0"
  spec_review: "1.0"
  user_brief_form: null
  architecture_pack: null
  architecture_review: null
  harness_design_draft: null
```

**设计原则**：
- `run_state.yaml` 是书记写入磁盘的持久化元数据
- LangGraph checkpoint 是完整的 state 快照（包含 artifact 内容）
- 两者的区别：run_state 是高层次的元数据索引，便于快速查看进度；checkpoint 是完整上下文，用于 resume
- `phase_history` 提供了线性审计轨迹

---

## 13. Challenge Gate 设计

### 13.1 Spec Challenge Gate（诘问门）

- **执行者**：诘问（`spec_challenge`）
- **通过条件**：诘问输出 `spec_review`，不决定是否放行（需求层无条件分支）
- **角色定位**：诘问是分析者，不是守门。它的输出（ambiguities、conflicts、challenge_score）用于：
  1. 供辩论协调者 (`brief_debate`) 生成用户问题清单
  2. 供总工了解需求中的风险点，在架构设计中做针对性处理
- **风险登记**：所有 ambiguities 和 conflicts 写入 `risk_register.yaml`

### 13.2 Architecture Challenge Gate（逆审门）

- **执行者**：逆审（`architecture_challenge`）
- **Gate 条件**（由 `approval_gate` 节点执行路由判断）：
  - `challenge_score <= 3` 且 `recommendation == "pass"` → 流程直接通过
  - 其他情况 → 进入 `wait_approval`
- **通过条件**：逆审评分 <= 3 且建议为 "pass"
- **有条件通过**：评分 4-6 或建议为 "revise" → 用户审批，但不阻断
- **不通过**：评分 > 6 或建议为 "reject" → 用户审批
- **风险登记**：所有架构风险项写入 `risk_register.yaml`

### 13.3 Gate 防滥用机制

- **禁止无限挑战**：同一 artifact 只挑战一次；V1 不支持"挑战→修改→再挑战"循环（防止陷入辩论死循环）
- **挑战必须有具体理由**：LLM 输出中每条问题必须附上"如果不做修改会怎样"的说明
- **Gate 数量上限**：V1 每个 artifact 只执行一次 Challenge Gate

---

## 14. Approval Gate 设计

Approval Gate 是人类对系统产出的最终授权点。

### 14.1 Brief Approval（辩论后表单）

- **触发条件**：`brief_debate` 完成后无条件触发
- **形式**：用户填写辩论产生的 `user_questions` 列表
- **授权含义**：用户确认已理解辩论结论，并对核心问题给出了自己的回答
- **V1 实现**：用户在 terminal 中按提示输入，书记记录 `brief_version` 和 `sign_off_timestamp`

### 14.2 Final Design Approval（架构审批）

- **触发条件**：`approval_gate` 判断逆审发现问题（score > 3 或 recommendation != "pass"）
- **形式**：用户看到完整架构设计 + 逆审报告，选择 Approve / Reject
- **授权含义**：用户授权将当前设计作为最终 harness 设计稿
- **Reject 行为**：
  - `arch_reject_count < 2` → 重置到 `architecture_draft` 重新设计
  - `arch_reject_count >= 2` → 强制输出已有产物，流程结束

### 14.3 V1 不实现的 Approval 场景

- 构建合同审批（V1 不生成构建合同）
- 测试结果审批（V1 无构建层）
- 回归测试审批（V1 无 eval 层）

---

## 15. 开发顺序建议

分 4 个阶段，每个阶段交付可运行的子集：

### Phase 1：骨架与状态（核心优先）
1. 定义 `HarnessBuilderState`（`state.py`）
2. 定义所有 artifact 的数据模型（TypedDict / Pydantic）
3. 搭建空的 `StateGraph` 骨架（所有节点注册，无逻辑）
4. 配置 checkpoint（内存模式，用于开发期）
5. 验证图可以按顺序执行所有节点
6. 实现书记 `update_scribe`（纯写文件，无 LLM 调用）

**验收**：可以运行完整 pipeline，但所有 agent 输出为 placeholder

---

### Phase 2：需求层
1. 实现 `intake_user_input`
2. 实现 `expand_requirement`（拓谱 + LLM 调用）
3. 实现 `challenge_spec`（诘问 + LLM 调用）
4. 实现 `check_spec_gate`（守门 Gate 逻辑）
5. 实现 `wait_user_brief_input`（interrupt 模拟）
6. 实现 `compile_user_brief`（契约 + LLM）
7. 连接 Phase 1 的骨架

**验收**：用户输入想法 → 产出 `user_brief_form`，中间有 Gate 和用户交互

---

### Phase 3：架构层
1. 实现 `design_architecture`（总工 + LLM）
2. 实现 `challenge_architecture`（逆审 + LLM）
3. 实现 `check_arch_gate`（守门 Gate 逻辑）
4. 实现 `wait_user_approval`（interrupt 模拟）
5. 实现 `compile_final_design`（司南整合 + 输出最终文档）

**验收**：完整 V1 pipeline 可运行：想法 → 设计稿

---

### Phase 4：完善与测试
1. 完善 LLM prompt（各角色的系统提示词精细化）
2. 完善 artifact 文件格式和内容验证
3. 编写单元测试（节点逻辑、Gate 条件、路由）
4. 添加 checkpoint 持久化（文件系统模式）
5. 添加 resume 功能（模拟外部调用）
6. 完善书记的 `decision_log` 和 `risk_register`

**验收**：V1 可演示、可测试、可交付

---

## 16. 第一阶段要开发的最小模块

Phase 1 的目标是**搭建一个空的、可运行的骨架**，具体交付：

### 文件清单

| 文件 | 内容 |
|------|------|
| `src/graph/state.py` | `HarnessBuilderState` + 所有 artifact TypedDict |
| `src/graph/builder.py` | 空的 `build_graph()` 函数，注册所有节点和边，逻辑先写 pass |
| `src/graph/routers.py` | 条件边路由函数骨架（返回固定值） |
| `src/nodes/scribe.py` | 书记 `update_scribe` 函数（纯写文件） |
| `src/nodes/` | 其余节点文件（内容为 `def node(state): return state`） |
| `src/main.py` | 入口：创建 graph，执行，提供 mock user input |
| `requirements.txt` | `langgraph`, `pydantic` |
| `tests/test_graph.py` | 验证图结构正确、可执行 |

### 验收标准

1. `python src/main.py` 能运行，不报错
2. 图包含所有 12 个节点
3. 执行顺序符合条件边设计
4. 书记节点将 artifact 写入 `artifacts/runs/{run_id}/`
5. `tests/test_graph.py` 通过

### 不在 Phase 1 做的事

- 不写任何 LLM 调用
- 不写任何 agent 的系统提示词
- 不写 artifact 内容验证逻辑
- 不写 interrupt 恢复逻辑
- 不写 prompt 精细化

---

## 附录：关键设计决策说明

**决策 1：artifact 存 state 还是存文件？**
存 state（内存）+ 书记写入文件。state 为主（确保 checkpoint 完整），文件为辅（用于外部审计）。这避免了"只存路径"导致的 checkpoint 丢失上下文问题。

**决策 2：interrupt 用 LangGraph 原生还是自己实现？**
V1 用 `input()` 模拟，接口保持 `graph.resume()` 兼容。这样 V2 切换到原生 interrupt 时只需替换节点实现，不影响图结构。

**决策 3：所有角色都用同一个 LLM 还是分层？**
V1 所有角色共用同一个 LLM 实例（可配置 model）。不区分"快速审查"和"深度设计"的模型差异——这是 V2 的优化项。

**决策 4：Phase 1 为何要先做书记？**
书记是最简单的不依赖 LLM 的节点，且所有其他节点都需要在退出时调用它。如果骨架搭好后再加书记，需要改所有节点的调用点。早加早验证 artifact 写入链路。

**决策 5：为何 artifact 用 dict 而非 Pydantic model？**
state 中的 artifact 用 `dict`（JSON-serializable），便于 LangGraph checkpoint。书记在写入磁盘时做一次 dict → Pydantic validation，写出时保留灵活性。
