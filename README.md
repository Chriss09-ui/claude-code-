# 司南 Harness Builder

A state-machine-driven meta-harness for designing agentic systems from natural language requirements.

## Quick Start

```bash
# 1. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the CLI
python -m sinan.cli
```

## Architecture

- **V1**: Design-only vertical slice — no code generation, no sandbox execution
- **V2**: Auto code generation with human-in-the-loop approval gates
- **V3**: Execution, testing, and continuous refinement

## Project Structure

```
src/sinan/
  state.py      # HarnessBuilderState schema
  llm.py        # LLM client adapter (mock + openai)
  artifacts.py  # Run directory & artifact persistence
  prompts.py    # Role-specific system prompts
  graph.py      # LangGraph workflow assembly
  cli.py        # CLI entrypoint
  nodes/
    intake.py              # 用户输入初始化
    spec_expansion.py      # 拓谱：需求扩展
    spec_challenge.py      # 诘问：需求审查
    brief_gate.py          # 守门：Spec Gate
    architecture_draft.py   # 总工：架构设计
    architecture_challenge.py  # 逆审：架构反审
    approval_gate.py       # 守门：Approval Gate
    final_spec.py          # 司南：最终设计稿整合
```

## Configuration

Copy `.env.example` to `.env` and set your API key:

```bash
cp .env.example .env
```

Set `OPENAI_API_KEY` (or `ANTHROPIC_API_KEY`) to use real models. Leave empty to use the built-in MockLLM.
