# State Management

Handling memory and context in AI agents.

## Types of State

### 1. Conversation State

```python
messages = [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."},
]
```

**Purpose**: Track dialog history
**Scope**: Session lifetime
**Limits**: Token budget (~100K-200K tokens)

### 2. Application State

```python
files_changed = []
last_commit = None
current_branch = "main"
```

**Purpose**: Track application-specific data
**Scope**: Agent lifetime
**Limits**: Memory constraints

### 3. Tool State

```python
def counter(args):
    if not hasattr(counter, "count"):
        counter.count = 0
    counter.count += 1
    return counter.count
```

**Purpose**: Persistent data across calls
**Scope**: Function lifetime
**Limits**: None (but risky)

## Stateless Design (Recommended)

### Principle: No Hidden State

```python
# ✅ Good: Explicit state
def count_files(args):
    files = glob({"pat": args["pattern"]})
    return len(files)

# ❌ Bad: Implicit state
cached_count = None
def count_files(args):
    global cached_count
    if cached_count is None:
        cached_count = len(glob({"pat": args["pattern"]}))
    return cached_count
```

### Benefits

✅ **Reproducible**: Same input → same output
✅ **Testable**: Easy to verify
✅ **Parallelizable**: No shared state
✅ **Debuggable**: Clear data flow

## When You Need State

### Use Case 1: File Watching

```python
# State needed: Last seen file list
last_seen = set()

def check_new_files(args):
    global last_seen
    current = set(glob({"pat": args["pattern"]}))
    new_files = current - last_seen
    last_seen = current
    return list(new_files)
```

### Use Case 2: Rate Limiting

```python
# State needed: Request timestamps
request_times = []

def rate_limited_api(args):
    global request_times
    now = time.time()

    # Remove old requests (older than 1 minute)
    request_times = [t for t in request_times if now - t < 60]

    if len(request_times) >= 60:
        return "error: rate limit exceeded"

    request_times.append(now)
    return make_api_call(args)
```

### Use Case 3: Conversation Context

```python
# State needed: Message history
messages = []

def chat(args):
    global messages
    messages.append({"role": "user", "content": args["input"]})

    response = call_api(messages)
    messages.append({"role": "assistant", "content": response})

    return response
```

## State Patterns

### Pattern 1: State in Messages

Keep state in conversation, not variables:

```python
# ✅ Good: State in messages
def ask_about_project(args):
    # Agent sees previous messages
    # "What files are in this project?"
    # "main.py, utils.py"
    # "What does main.py do?"
    # Agent remembers previous glob result
    return read({"path": "main.py"})

# ❌ Bad: State in variables
project_files = None
def ask_about_project(args):
    global project_files
    if project_files is None:
        project_files = glob({"pat": "*.py"})
    # Agent doesn't see this state
```

### Pattern 2: Ephemeral State

Reset between tool calls:

```python
def with_temp_dir(args):
    import tempfile
    import shutil

    temp_dir = tempfile.mkdtemp()
    try:
        # Use temp directory
        return process_in_dir(temp_dir, args)
    finally:
        shutil.rmtree(temp_dir)  # Cleanup
```

### Pattern 3: Persistent Store

Save state to disk:

```python
import json
from pathlib import Path

STATE_FILE = Path.home() / ".agent" / "state.json"

def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}

def save_state(state):
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state))

def remember(args):
    state = load_state()
    state[args["key"]] = args["value"]
    save_state(state)
    return f"Saved {args['key']}"
```

## Token Budget Management

### Problem: Context Grows Unbounded

```python
# Each iteration adds messages
messages.append({"role": "assistant", "content": content})
messages.append({"role": "user", "content": tool_results})

# Eventually exceeds token limit
```

### Solution 1: Sliding Window

```python
MAX_MESSAGES = 20

def add_message(msg):
    messages.append(msg)
    if len(messages) > MAX_MESSAGES:
        messages.pop(0)  # Remove oldest
```

### Solution 2: Summarization

```python
SUMMARY_THRESHOLD = 30

def summarize_if_needed():
    if len(messages) > SUMMARY_THRESHOLD:
        # Summarize first half
        summary = call_api(
            messages[:15],
            "Summarize this conversation in 5 sentences"
        )
        # Replace with summary
        messages[:15] = [{
            "role": "system",
            "content": f"Previous conversation summary: {summary}"
        }]
```

### Solution 3: Selective Retention

```python
def add_message(msg):
    messages.append(msg)

    # Keep important messages
    # Remove redundant tool results
    if msg["role"] == "user":
        # Filter to only errors and significant results
        msg["content"] = [
            r for r in msg["content"]
            if r.get("content", "").startswith("error")
            or len(r.get("content", "")) < 100
        ]
```

## Distributed State

### Multi-Process Agents

```python
# Use file system or database
import sqlite3

db = sqlite3.connect("agent_state.db")
db.execute("""
    CREATE TABLE IF NOT EXISTS state (
        key TEXT PRIMARY KEY,
        value TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
""")

def save_state(key, value):
    db.execute(
        "INSERT OR REPLACE INTO state (key, value) VALUES (?, ?)",
        (key, json.dumps(value))
    )
    db.commit()

def load_state(key):
    cursor = db.execute("SELECT value FROM state WHERE key = ?", (key,))
    row = cursor.fetchone()
    return json.loads(row[0]) if row else None
```

### Shared Memory

```python
import multiprocessing

state = multiprocessing.Manager().dict()

def worker(agent_id):
    state["last_seen_" + agent_id] = time.time()
    # Shared across processes
```

## Debugging State Issues

### Visualize State Flow

```python
def debug_run_tool(name, args):
    print(f"\n{'='*60}")
    print(f"Tool: {name}")
    print(f"Input: {json.dumps(args, indent=2)}")
    result = run_tool(name, args)
    print(f"Output: {result[:200]}...")
    print(f"{'='*60}")
    return result

# Insert in loop
result = debug_run_tool(tool_name, tool_args)
```

### State Snapshots

```python
def save_snapshot(messages, state):
    snapshot = {
        "timestamp": time.time(),
        "message_count": len(messages),
        "state": state,
        "sample_messages": messages[-3:]
    }
    Path(f"snapshots/{int(time.time())}.json").write_text(
        json.dumps(snapshot, indent=2)
    )
```

### Leak Detection

```python
import tracemalloc

tracemalloc.start()

# ... run agent ...

snapshot = tracemalloc.take_snapshot()
top_stats = snapshot.statistics('lineno')
for stat in top_stats[:10]:
    print(stat)
```

## Best Practices

### ✅ Do

```python
# Keep state in messages
messages.append({"role": "user", "content": "context: ..."})

# Use persistent storage for long-term memory
save_to_file("conversation.json", messages)

# Clean up ephemeral state
with tempfile.TemporaryDirectory() as tmpdir:
    process(tmpdir)

# Document state requirements
"""
Global state:
- messages: Conversation history
- current_dir: Working directory
Limit: messages grows unbounded, needs summarization at 50 msgs
"""
```

### ❌ Don't

```python
# Don't use globals for frequently changing data
counter = 0  # Multiple threads will corrupt

# Don't assume state persists
def tool(args):
    if not hasattr(tool, "initialized"):
        initialize()  # May fail unexpectedly

# Don't mix state types
def tool(args):
    global messages, config, cache  # Confusing
```

## State Architecture Patterns

### Pattern 1: Event Sourcing

```python
events = []

def apply_event(event):
    events.append(event)
    return derive_current_state(events)

def derive_current_state(events):
    state = {}
    for e in events:
        if e["type"] == "file_created":
            state[e["path"]] = e["content"]
        elif e["type"] == "file_deleted":
            state.pop(e["path"], None)
    return state
```

### Pattern 2: CQRS

```python
# Command: Mutate state
commands = []

def execute_command(cmd):
    commands.append(cmd)
    return apply_command(cmd)

# Query: Read state (no mutation)
def query_state(q):
    current_state = derive_state(commands)
    return execute_query(current_state, q)
```

### Pattern 3: Redux Pattern

```python
def reducer(state, action):
    if action["type"] == "ADD_MESSAGE":
        return {"messages": state["messages"] + [action["message"]]}
    elif action["type"] == "CLEAR_MESSAGES":
        return {"messages": []}
    return state

state = {"messages": []}
state = reducer(state, {"type": "ADD_MESSAGE", "message": "..."})
```

## Monitoring State Health

### Metrics to Track

```python
state_health = {
    "message_count": len(messages),
    "state_size_kb": sys.getsizeof(messages) / 1024,
    "summarizations": count_summaries(),
    "last_activity": time.time(),
    "memory_leak_score": check_leaks(),
}

def report_health():
    return json.dumps(state_health, indent=2)
```

### Alerts

```python
def check_state_health():
    if len(messages) > 100:
        print("WARNING: Message history too large")

    if sys.getsizeof(messages) > 10_000_000:  # 10MB
        print("ERROR: State exceeds memory budget")

    if time.time() - last_activity > 3600:  # 1 hour
        print("INFO: Agent idle, consider cleanup")
```

## Summary

**Prefer stateless design**
- More predictable
- Easier to debug
- Naturally parallelizable

**When state is necessary**:
- Keep in conversation (messages)
- Use persistent storage for long-term
- Clean up regularly
- Monitor size

**Document state decisions**:
- What state exists
- Why it's needed
- How to reset it
- When to clean up
