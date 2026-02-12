# Building AI Agents Skills

Complete guide for building AI agents from scratch with tool use capabilities.

## About

This skill is based on **[nanocode](https://github.com/1rgs/nanocode)** - a minimal Claude Code alternative demonstrating how to build a fully functional AI agent in just 270 lines with zero dependencies.

## Quick Start

This skill activates when you:

- Build new AI agents or coding assistants
- Implement agentic loops with tool calling
- Create Claude API integrations
- Learn minimal agent framework patterns

## Core Architecture

```
Tool Definition → Tool Implementation → Schema Generation → Agentic Loop
     ↓                ↓                     ↓                  ↓
  Declare tools    Write functions      Convert to JSON      Execute until done
```

## Key Patterns

### 1. Dictionary-Based Parameters

```python
args = block["input"]  # API returns JSON object
result = tool(args)     # Pass directly
```

### 2. Schema as Source of Truth

```python
TOOLS = {"tool": (desc, params, fn)}  # Single definition
# Schema auto-generates from TOOLS
```

### 3. Agentic Loop

```python
while True:
    response = call_api(messages)
    if not tool_results:  # Exit condition
        break
    messages.append(tool_results)  # Feed back
```

## Complete Example

**nanocode** - 270 lines, zero dependencies, working Claude Code alternative

See: [examples/nanocode.md](examples/nanocode.md)

## Advanced Topics

- **Multi-step reasoning**: [references/multi-step-reasoning.md](references/multi-step-reasoning.md)
- **Tool composition**: [references/tool-composition.md](references/tool-composition.md)
- **State management**: [references/state-management.md](references/state-management.md)
- **Troubleshooting**: [references/troubleshooting.md](references/troubleshooting.md)

## File Structure

```
building-ai-agents/
├── SKILL.md                    # This file
├── examples/
│   ├── nanocode.py             # Full working example
│   └── nanocode.md            # Detailed walkthrough
└── references/
    ├── multi-step-reasoning.md
    ├── tool-composition.md
    ├── state-management.md
    └── troubleshooting.md
```
