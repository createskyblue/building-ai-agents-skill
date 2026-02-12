# Troubleshooting

Common issues when building AI agents and how to fix them.

## Tools Not Being Called

### Symptoms

- Agent responds with text only, never uses tools
- Agent says "I can't help with that"
- No tool_use blocks in API response

### Diagnosis

**Check 1: Schema is valid JSON**

```python
import json
schema = make_schema()
json.dumps(schema)  # Will raise if invalid
```

**Check 2: Tool names match**

```python
# Definition
TOOLS = {"read_file": (...), "write_file": (...), ...}

# Schema must use same names
# ❌ Wrong: {"name": "read", ...}
# ✅ Correct: {"name": "read_file", ...}
```

**Check 3: Description is clear**

```python
# ❌ Too vague
"description": "Do stuff"

# ✅ Clear and specific
"description": "Read file content with line numbers displayed"
```

### Fixes

1. Validate schema before sending
2. Use consistent naming
3. Improve descriptions with examples

## Infinite Loops

### Symptoms

- Agent never terminates
- Same tool called repeatedly
- Never reaches "no tool calls" condition

### Common Causes

**Cause 1: Tool result triggers same action**

```python
# grep returns matching lines
# Agent sees "TODO" in result
# Agent calls grep again looking for TODO
```

**Fix**: Make results self-contained
```python
# Instead of returning raw matches
return "\n".join(hits)

# Return summary that doesn't contain pattern
return f"Found {len(hits)} matches"
```

**Cause 2: No clear completion signal**

```python
# Tool always returns data
def process_file(args):
    return "Processed"  # Always same result
```

**Fix**: Return state changes
```python
def process_file(args):
    # Indicate if work remains
    remaining = count_unprocessed()
    if remaining > 0:
        return f"Processed, {remaining} files remain"
    return "All files processed"
```

**Fix**: Add iteration limit
```python
MAX_ITERATIONS = 10
for i in range(MAX_ITERATIONS):
    # ... process tools
    if not tool_results:
        break
if i == MAX_ITERATIONS - 1:
    return "Max iterations reached"
```

## Context Overflow

### Symptoms

- API returns 400 or 529 error
- "Too many tokens" error
- Response gets cut off mid-stream

### Diagnosis

**Check message history size**

```python
import json
total_tokens = sum(
    len(json.dumps(m))  # Rough estimate
    for m in messages
)
print(f"Total messages: {len(messages)}")
print(f"Estimate tokens: {total_tokens // 4}")
```

### Fixes

**Fix 1: Summarize old messages**

```python
if len(messages) > 20:
    # Ask AI to summarize first 10 messages
    summary = call_api(
        messages[:10],
        "Summarize this conversation in 3 sentences"
    )
    # Replace with summary
    messages = [
        {"role": "system", "content": f"Previous: {summary}"},
        *messages[10:]
    ]
```

**Fix 2: Limit tool result size**

```python
def bash(args):
    output = execute_command(args["cmd"])
    # Truncate long output
    if len(output) > 5000:
        output = output[:5000] + "\n... (truncated)"
    return output
```

**Fix 3: Remove old user messages**

```python
# Keep only last N turns
messages = messages[-10:]
```

## Errors Not Propagating

### Symptoms

- Tool fails but agent doesn't know
- Agent acts like everything worked
- Silent failures

### Diagnosis

**Check tool error handling**

```python
def run_tool(name, args):
    try:
        return TOOLS[name][2](args)
    except Exception as err:
        return f"error: {err}"  # ✅ Returns error as string
        # ❌ Don't: return None
        # ❌ Don't: raise exception
```

### Best Practice

```python
def run_tool(name, args):
    try:
        result = TOOLS[name][2](args)

        # Validate result type
        if not isinstance(result, str):
            result = str(result)

        # Check for empty results
        if not result:
            result = "(no output)"

        return result

    except FileNotFoundError as e:
        return f"error: file not found: {e.filename}"
    except PermissionError as e:
        return f"error: permission denied: {e}"
    except Exception as e:
        # Log for debugging
        print(f"Tool {name} failed: {e}", file=sys.stderr)
        return f"error: {type(e).__name__}: {e}"
```

## Parameter Type Mismatches

### Symptoms

- API returns validation error
- Tool receives wrong types
- "Expected string, got number"

### Diagnosis

**Check schema vs implementation**

```python
# Schema says
{"path": "string", "count": "number"}

# But tool function does
def my_tool(args):
    path = args["path"]      # ✅ string, correct
    count = args["count"]    # ✅ number, correct
    # ❌ Don't: count = int(args["count"])
```

### Fix

Let schema do validation, trust types:

```python
def my_tool(args):
    # API already validated types
    path = args["path"]  # Use directly
    count = args["count"]

    # Only convert if needed for logic
    result_count = count * 2
```

## Authentication Failures

### Symptoms

- 401 Unauthorized errors
- API keys rejected
- OpenRouter vs Anthropic confusion

### Fixes

**Fix 1: Check environment variables**

```python
import os

anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
if not anthropic_key:
    raise ValueError("ANTHROPIC_API_KEY not set")

openrouter_key = os.environ.get("OPENROUTER_API_KEY")
if openrouter_key:
    API_URL = "https://openrouter.ai/api/v1/messages"
else:
    API_URL = "https://api.anthropic.com/v1/messages"
```

**Fix 2: Use correct headers**

```python
headers = {
    "Content-Type": "application/json",
    "anthropic-version": "2023-06-01",
}

if OPENROUTER_KEY:
    headers["Authorization"] = f"Bearer {OPENROUTER_KEY}"
else:
    headers["x-api-key"] = ANTHROPIC_API_KEY
```

**Fix 3: Verify key format**

```python
# Anthropic keys start with sk-ant-
if ANTHROPIC_API_KEY and not ANTHROPIC_API_KEY.startswith("sk-ant-"):
    print("Warning: Invalid Anthropic key format")

# OpenRouter keys start with sk-or-
if OPENROUTER_KEY and not OPENROUTER_KEY.startswith("sk-or-"):
    print("Warning: Invalid OpenRouter key format")
```

## Tools Return Empty Results

### Symptoms

- Tool executes but returns nothing
- Agent gets empty string
- Agent assumes command succeeded

### Fixes

**Fix 1: Always return something**

```python
def grep(args):
    hits = search_files(args["pat"])
    if not hits:
        return "no matches found"  # ✅ Explicit
        # ❌ Don't: return ""
        # ❌ Don't: return None
    return "\n".join(hits)
```

**Fix 2: Use informative empty messages**

```python
def glob(args):
    files = find_files(args["pat"])
    if not files:
        return f"no files found matching pattern: {args['pat']}"
    return "\n".join(files)
```

## Race Conditions in Streaming

### Symptoms

- Output intermixed
- Print statements appear out of order
- Tool results incomplete

### Fixes

**Fix 1: Flush output**

```python
print(f"Executing {tool_name}...", flush=True)  # ✅ Flush
# ❌ Don't: print(f"Executing {tool_name}...")
```

**Fix 2: Use locks for shared state**

```python
import threading

output_lock = threading.Lock()

def run_tool(name, args):
    result = TOOLS[name][2](args)
    with output_lock:
        print(result)
    return result
```

## Debug Checklist

When something goes wrong, check in order:

### 1. API Communication

```python
# Can you reach the API?
response = call_api([], "test")
print(response)  # Should return text response

# Is the key valid?
# Try with curl:
# curl https://api.anthropic.com/v1/messages \
#   -H "x-api-key: $ANTHROPIC_API_KEY" \
#   -d '{"model":"claude-3-5-sonnet-20241022","max_tokens":10,"messages":[{"role":"user","content":"hi"}]}'
```

### 2. Schema Validation

```python
# Is the schema valid JSON?
import json
try:
    schema = make_schema()
    json.dumps(schema)
except json.JSONEncodeError as e:
    print(f"Invalid schema: {e}")

# Does it match API format?
# Use API validator or example from docs
```

### 3. Tool Execution

```python
# Does the tool work in isolation?
print(read({"path": "test.txt"}))

# Does it handle errors?
print(read({"path": "nonexistent.txt"}))
# Should return: "error: file not found"
```

### 4. Loop Logic

```python
# Does it terminate?
iteration_count = 0
while True:
    iteration_count += 1
    # ... process
    if iteration_count > 20:
        print("Infinite loop detected!")
        break
```

### 5. Message History

```python
# Are messages growing too fast?
print(f"Messages: {len(messages)}")
print(f"Total chars: {sum(len(str(m)) for m in messages)}")
```

## Getting Help

### Log Everything

```python
import logging

logging.basicConfig(
    filename="agent.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def run_tool(name, args):
    logging.info(f"Calling tool: {name} with args: {args}")
    try:
        result = TOOLS[name][2](args)
        logging.info(f"Tool {name} returned: {result[:100]}")
        return result
    except Exception as e:
        logging.error(f"Tool {name} failed: {e}")
        raise
```

### Minimal Reproduction

```bash
# Strip down to simplest case
python -c "
TOOLS = {'test': ('desc', {}, lambda a: 'ok')}
print(make_schema())
"
```

### Compare with Working Example

```bash
# Run nanocode
python nanocode.py

# Try same input
# Does it work?
# If yes, compare your code step by step
```

## Common Error Messages

| Error | Meaning | Fix |
|--------|----------|-----|
| `400: invalid request error` | Schema or messages malformed | Validate JSON, check API version |
| `401: unauthorized` | Wrong API key | Check environment variables |
| `429: rate limit error` | Too many requests | Add delay between calls |
| `500: internal server error` | API issue | Retry with backoff |
| `error: old_string not found` | edit tool can't find text | Check file content, verify exact match |
| `error: timeout` | Request took too long | Add timeout, reduce output size |
