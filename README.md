# ARLI Academy

**Harness for training AI agent harnesses.**

A 12-level progressive curriculum where each level teaches a specific
Hermes-agent capability. The meta-harness itself is an agent: it
evaluates implementations, produces scores, and generates coaching feedback.

## Architecture

```
arli-academy/
├── academy/
│   ├── harness.py          # Meta-harness — evaluates & grades
│   ├── grader.py           # LLM-powered feedback enrichment
│   ├── runner.py           # Execution environment & benchmarks
│   ├── cli.py              # CLI interface
│   └── levels/
│       ├── base.py         # BaseLevel abstract class
│       ├── level_01_basic_chat/       #  ✅ Built
│       │   ├── __init__.py  # Spec + evaluator
│       │   └── reference.py # Gold-standard implementation
│       ├── level_02_tool_calling/     #  ✅ Built
│       │   ├── __init__.py
│       │   └── reference.py
│       └── level_03..12/             #  📝 Scaffolded
├── tests/
│   └── trainee_level_01.py  # Demo: buggy student (80/100)
└── pyproject.toml
```

## Quick Start

```bash
cd arli-academy
pip install -e .

# List all levels
arli-academy list

# Show Level 1 specification
arli-academy spec 1

# Evaluate a trainee implementation
arli-academy test 1 tests/trainee_level_01.py

# Evaluate all levels
arli-academy test-all my_trainee_implementations/
```

## The 12 Levels

| Lvl | Name | Status |
|-----|------|--------|
| 1 | Basic Chat Interface | ✅ Built |
| 2 | Tool-Calling Implementation | ✅ Built |
| 3 | Memory Module | 📝 Scaffolded |
| 4 | ReAct Planning Loop | 📝 Scaffolded |
| 5 | Multi-Step Workflow | 📝 Scaffolded |
| 6 | Multi-Agent Swarm | 📝 Scaffolded |
| 7 | Hermes + RAG Grounding | 📝 Scaffolded |
| 8 | Evaluation Harness | 📝 Scaffolded |
| 9 | Human-in-the-Loop | 📝 Scaffolded |
| 10 | Cost + Latency Optimization | 📝 Scaffolded |
| 11 | Security + Guardrails | 📝 Scaffolded |
| 12 | Production Deployment | 📝 Scaffolded |

## How It Works

1. **Each level** has a spec (what to build), a reference implementation (gold standard), and an evaluator (automated tests).
2. **Trainee** writes their implementation in `trainee_level_NN.py`.
3. **Harness** runs the evaluator → produces score + feedback.
4. **Grader** (LLM-powered) enriches feedback with coaching tips.
5. **Score ≥ 80%** → certification ready. **Score = 100%** → mastery.
