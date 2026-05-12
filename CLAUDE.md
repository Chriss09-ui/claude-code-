# 司南 Harness Builder — Claude Code 上下文

## 项目定位
司南是一个用于构建 agentic harness 的 meta-harness。用户通过多阶段、状态机驱动的 workflow，从自然语言需求出发，逐步产出经过审查的 Harness 设计稿。

## 技术栈
- Python 3.11+
- LangGraph >= 0.2.0（状态机、节点编排、checkpoint）
- Pydantic >= 2.0（状态 schema）
- python-dotenv（配置管理）
- openai / anthropic（LLM 集成，可选）

## 目录结构
```
src/sinan/
  state.py       # HarnessBuilderState 定义
  llm.py         # LLMClient 接口 + MockLLMClient
  artifacts.py   # run 目录创建 + JSON/YAML/MD 写入
  prompts.py     # 各角色系统提示词
  graph.py       # LangGraph StateGraph 组装 + 条件边路由
  cli.py         # CLI 入口
  nodes/
    intake.py
    spec_expansion.py     # 拓谱
    spec_challenge.py     # 诘问
    brief_debate.py      # 辩论协调（拓谱+诘问对齐）
    wait_brief.py         # 用户需求表单收集
    brief_compile.py      # 契约
    architecture_draft.py  # 总工
    architecture_challenge.py  # 逆审
    approval_gate.py      # 守门 Approval Gate
    wait_approval.py      # 用户最终审批
    final_spec.py         # 最终设计稿

runs/{run_id}/           # 每次运行产出
  run_state.yaml
  requirement_pack.json
  spec_review.json
  brief_debate.json       # 拓谱-诘问辩论结果
  user_brief_form.json
  architecture_pack.json
  architecture_review.json
  harness_design_draft.json
  harness_design_final.md
  decision_log.md
  progress_log.md
  risk_register.yaml
```

## 关键设计原则
1. **司南是唯一用户入口** — 所有用户交互通过司南节点（wait_brief / wait_approval）
2. **状态机驱动** — LangGraph StateGraph 管理所有阶段流转
3. **Artifact 交接** — 每个节点输出写入 state + 磁盘
4. **Gate 审查** — 诘问门（需求）和逆审门（架构）决定流程走向
5. **无无限循环** — arch_reject_count >= 2 时强制停止
6. **LLM 可替换** — llm.py 中的 LLMClient 接口，任何实现替换 MockLLMClient 即可

## V1 范围
需求层（拓谱 → 诘问 → 辩论 → 用户表单 → 契约）+ 架构层（总工 → 逆审 → 审批 → 最终稿），不包含构建层（V2）。
辩论阶段是固定的：拓谱和诘问对齐后，必须向用户收集核心问题答案，无论审查评分如何。

## 当前开发阶段
Phase 1: 骨架 + 核心模块已实现。

## 下一步
- 验证测试通过
- 如有 API key，配置 .env 切换到真实 LLM
