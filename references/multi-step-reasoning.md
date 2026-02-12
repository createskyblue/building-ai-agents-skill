# Multi-Step Reasoning

How AI agents chain tool calls to solve complex problems.

## The Pattern

Single tool call = One action
Multi-step reasoning = Chain of actions

**Example**: "Find all Python files and search for TODO comments"

```
Step 1: glob({"pat": "**/*.py"})
  ↓ Returns: ["main.py", "utils.py", "app.py"]

Step 2: grep({"pat": "TODO", "path": "."})
  ↓ Returns: ["main.py:42:# TODO: fix bug", "app.py:15:# TODO: add feature"]

Step 3: Agent synthesizes results
  ↓ "Found 2 TODOs: one in main.py line 42, one in app.py line 15"
```

## Implementation

### No Special Code Needed

The agentic loop handles this automatically:

```python
while True:
    response = call_api(messages, system_prompt)
    tool_results = []

    for block in response["content"]:
        if block["type"] == "tool_use":
            result = run_tool(block["name"], block["input"])
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block["id"],
                "content": result,
            })

    if not tool_results:
        break  # Only stop when AI is done
    messages.append({"role": "user", "content": tool_results})
```

Each iteration = One reasoning step.

### Message History Builds Context

```python
messages = [
    {"role": "user", "content": "Find Python files with TODOs"},

    # Iteration 1
    {"role": "assistant", "content": [tool_use: glob]},
    {"role": "user", "content": [tool_result: ["main.py", "app.py"]]},

    # Iteration 2
    {"role": "assistant", "content": [tool_use: grep]},
    {"role": "user", "content": [tool_result: ["main.py:42:TODO..."]]},

    # Iteration 3
    {"role": "assistant", "content": [text: "Found 1 TODO in main.py line 42..."]},
]
```

AI sees all previous steps → Can reason about next action.

## Common Patterns

### Pattern 1: Map-Reduce

```
Map: Execute tool on multiple items
  → glob: ["file1.py", "file2.py", "file3.py"]
  → read(file1.py), read(file2.py), read(file3.py)

Reduce: Aggregate results
  → Agent summarizes all files
```

### Pattern 2: Filter-Transform

```
Filter: Find matching items
  → grep({"pat": "TODO"})

Transform: Process matches
  → edit({"old": "TODO", "new": "DONE"})
```

### Pattern 3: Conditional Execution

```
Check: Test condition
  → read({"path": "config.json"})

Branch: Different actions based on result
  → if "production" in content:
       bash({"cmd": "deploy-prod.sh"})
     else:
       bash({"cmd": "deploy-test.sh"})
```

## Depth vs Breadth

### Depth-First Reasoning

```
Step 1 → Step 2 → Step 3 → Step 4
  ↓        ↓        ↓        ↓
  result   result   result   final answer
```

**Best for**: Sequential dependencies, chains of reasoning

### Breadth-First Reasoning

```
Step 1a → result
Step 1b → result
Step 1c → result
  ↓
  Agent synthesizes all results
```

**Best for**: Parallel exploration, gathering information

## Limiting Depth

Add max iterations to prevent infinite loops:

```python
MAX_ITERATIONS = 10
iterations = 0

while iterations < MAX_ITERATIONS:
    # ... process tools
    if not tool_results:
        break
    iterations += 1

if iterations >= MAX_ITERATIONS:
    print("Warning: Max iterations reached")
```

## Visualizing Reasoning Chains

### Add Logging

```python
iteration = 0
while True:
    print(f"\n{'='*60}")
    print(f"Iteration {iteration + 1}")
    print(f"{'='*60}")

    response = call_api(messages, system_prompt)

    for block in response["content"]:
        if block["type"] == "tool_use":
            print(f"🔧 Tool: {block['name']}")
            print(f"   Args: {block['input']}")

            result = run_tool(block['name'], block['input'])
            print(f"   Result: {result[:100]}...")

    iteration += 1
```

### Draw Reasoning Tree

```
User: "Find and fix all TODOs"
  │
  ├─→ glob({"pat": "**/*.py"}) ─────────────┐
  │     Result: ["main.py", "utils.py"]    │
  │                                       │
  ├─→ grep({"pat": "TODO"}) ───────────────┤
  │     Result: ["main.py:42:TODO..."]     │
  │                                       │
  └─→ edit({"path": "main.py",            │
            "old": "TODO: fix bug",         │
            "new": "DONE: fixed bug"}) ──────┘
        Result: "ok"
```

## Debugging Multi-Step Failures

### Problem: Wrong Tool Called

**Cause**: Schema unclear or description vague

**Fix**: Improve tool description
```python
# ❌ Vague
"read": ("Read file", {...})

# ✅ Specific
"read": ("Read file with line numbers (file path, not directory)", {...})
```

### Problem: Early Termination

**Cause**: AI thinks task complete, results missing

**Fix**: Add explicit verification
```python
def verify_todo_count(args):
    count = int(args["expected"])
    actual = len(grep({"pat": "TODO"}).split("\n"))
    return f"Expected {count}, found {actual}"
```

### Problem: Circular Reasoning

**Cause**: Tools have side effects causing re-execution

**Fix**: Make tools pure functions
```python
# ❌ Has side effect
files_checked = []
def check_file(args):
    if args["path"] not in files_checked:
        files_checked.append(args["path"])
    # Can cause repeated checks

# ✅ Pure function
def check_file(args):
    with open(args["path"]) as f:
        return f.read()
```

## Advanced: Parallel Tool Calls

Some APIs support multiple tool_use in one response:

```python
# API returns
[
    {"type": "tool_use", "name": "read", "input": {"path": "file1.py"}},
    {"type": "tool_use", "name": "read", "input": {"path": "file2.py"}},
    {"type": "tool_use", "name": "read", "input": {"path": "file3.py"}},
]
```

Execute in parallel (if independent):

```python
import concurrent.futures

tool_calls = [b for b in response["content"] if b["type"] == "tool_use"]

with concurrent.futures.ThreadPoolExecutor() as executor:
    futures = {
        executor.submit(run_tool, t["name"], t["input"]): t
        for t in tool_calls
    }
    results = {
        fut.result(): futures[fut]["id"]
        for fut in concurrent.futures.as_completed(futures)
    }
```

## Measuring Reasoning Quality

### Metrics

| Metric | How to Measure | Target |
|--------|---------------|--------|
| Average depth | Count iterations per task | 2-5 steps |
| Success rate | Tasks completed without error | >90% |
| Tool relevance | % of tools that contributed | >80% |
| Time to solution | Seconds from input to final answer | <30s |

### Test Cases

```python
test_cases = [
    ("Read file.txt", 1),  # Expected: 1 tool call
    ("Find all Python files", 1),
    ("Find Python files, count TODOs", 2),
    ("Find files, read each, summarize", 3-10),
    ("Find files, search for pattern, replace in all", 3),
]

for task, expected_depth in test_cases:
    actual_depth = run_agent(task)
    assert actual_depth == expected_depth, f"{task}: {actual_depth} != {expected_depth}"
```

## Real-World Examples

### Code Refactoring Assistant

```
1. glob({"pat": "**/*.py"})           # Find all Python files
2. grep({"pat": "print("})           # Find print statements
3. read({"path": each file})          # Read files with prints
4. edit(...)                         # Replace with logger
5. bash({"cmd": "pytest"})           # Verify tests pass
```

### Deployment Automation

```
1. read({"path": "version.json"})      # Get current version
2. bash({"cmd": "git tag"})          # Check existing tags
3. write({"path": "changelog.md",   # Write changelog
           "content": "..."})
4. bash({"cmd": "git push --tags"})  # Push to remote
5. bash({"cmd": "npm publish"})      # Publish package
```

## Summary

Multi-step reasoning emerges from:
1. Agentic loop that continues until done
2. Message history preserving context
3. AI deciding next action based on results

No special "multi-step" code needed. The pattern emerges naturally.
