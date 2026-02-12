# Tool Composition

How to combine simple tools into powerful capabilities.

## The Power of Composition

```
Simple tools → Composed → Complex behaviors

read + write = copy
glob + grep = search
read + parse + write = refactor
```

## Sequential Composition

### Pattern: Pipeline

```python
# Instead of one complex tool
def refactor_and_test(args):
    file = args["path"]
    # Read
    content = open(file).read()
    # Transform
    content = content.replace("old", "new")
    # Write
    open(file, "w").write(content)
    # Test
    subprocess.run(["pytest", file])

# Use composition of simple tools
TOOLS = {
    "read": (..., read),
    "edit": (..., edit),
    "bash": (..., bash),
}
# Agent decides: read → edit → bash
```

### Real Example: File Renamer

```python
# Task: Rename all .txt files to .md

# Agent reasoning:
1. glob({"pat": "*.txt"})
   → ["note1.txt", "note2.txt"]

2. For each file:
   a. read({"path": "note1.txt"})
      → "content of note"

   b. write({"path": "note1.md", "content": "..."})
      → "ok"

   c. bash({"cmd": "rm note1.txt"})
      → "ok"
```

### Benefits

✅ **Reuse**: Simple tools used many ways
✅ **Testability**: Each tool tested independently
✅ **Flexibility**: AI chooses composition order
✅ **Transparency**: See each step

## Conditional Composition

### Pattern: Branching

Tools return information → AI decides next action

```python
def check_syntax(args):
    result = subprocess.run(
        ["python", "-m", "py_compile", args["path"]],
        capture_output=True
    )
    if result.returncode == 0:
        return "syntax_ok"
    return f"syntax_error: {result.stderr.decode()}"

# Agent reasoning:
if "syntax_ok" in check_syntax_result:
    # Continue to next step
    bash({"cmd": "pytest"})
else:
    # Fix errors first
    edit({"path": file, "old": bad_code, "new": fixed_code})
```

### Real Example: Smart Deployment

```python
def check_env(args):
    env = read({"path": ".env"})
    if "PRODUCTION" in env:
        return "production"
    return "development"

# Agent reasoning:
env = check_env({})
if env == "production":
    bash({"cmd": "deploy-prod.sh --verify"})
else:
    bash({"cmd": "deploy-dev.sh --hot-reload"})
```

## Parallel Composition

### Pattern: Map

Apply same tool to multiple inputs

```python
# Agent can call multiple tools in one response

tools_to_call = [
    {"name": "read", "input": {"path": "file1.py"}},
    {"name": "read", "input": {"path": "file2.py"}},
    {"name": "read", "input": {"path": "file3.py"}},
]

# Execute in parallel (if API supports)
# Or agent calls sequentially but independently
```

### Real Example: Batch Processing

```python
# Task: Add header to all Python files

# Agent reasoning:
1. glob({"pat": "**/*.py"})
   → ["a.py", "b.py", "c.py"]

2. For each file (could be parallel):
   edit({
       "path": "a.py",
       "old": "import sys",
       "new": "# Copyright 2025\nimport sys"
   })

3. Verify:
   bash({"cmd": "python -m py_compile a.py"})
```

## Recursive Composition

### Pattern: Tree Traversal

Tool calls itself through agent

```python
def find_in_dir(args):
    files = glob({"pat": args["dir"] + "/*"})
    for f in files:
        if is_dir(f):
            # Agent decides to recurse
            find_in_dir({"dir": f})
        else:
            grep({"path": f, "pat": args["pattern"]})
```

### Real Example: Deep Search

```python
# Task: Find all TODOs in directory tree

# Agent reasoning:
1. bash({"cmd": "find . -type d"})
   → ["./src", "./tests", "./src/utils"]

2. For each dir:
   grep({"path": "./src", "pat": "TODO"})
   grep({"path": "./tests", "pat": "TODO"})
   grep({"path": "./src/utils", "pat": "TODO"})

3. Aggregate results:
   → "Found 5 TODOs across 3 directories"
```

## Higher-Order Tools

### Meta-Tools

Tools that use other tools (indirectly through agent)

```python
# Not direct function call
# Agent orchestrates the composition

def refactor_component(args):
    """
    Refactor a component:
    1. Find all files in component
    2. Read each file
    3. Apply refactoring pattern
    4. Verify tests pass
    """
    # Agent sees this as description
    # Agent decides how to compose tools to achieve it
```

### Template Pattern

```python
def create_from_template(args):
    """
    Create new file from template:
    1. Read template
    2. Replace placeholders
    3. Write to new location
    """
    # Implemented as:
    # read(template) → edit(replacements) → write(new_file)
```

## Error Recovery Composition

### Pattern: Retry with Fallback

```python
def robust_read(args):
    """
    Read file with fallback:
    1. Try primary path
    2. If fails, try backup path
    3. If fails, try default location
    """
    # Agent reasoning:
    # try: read(path)
    # catch error:
    #   try: read(backup_path)
    #   catch error:
    #     try: read(default_path)
```

### Real Example: Config Resolution

```python
def get_config(args):
    """
    Get configuration value:
    1. Check environment variable
    2. Check .env file
    3. Check config.json
    4. Use default
    """

# Agent reasoning:
env_val = bash({"cmd": f"echo ${args['key']}"})
if env_val and env_val != "":
    return env_val

env_content = read({"path": ".env"})
if args["key"] in env_content:
    return extract_value(env_content)

config = read({"path": "config.json"})
if args["key"] in config:
    return config[args["key"]]

return args.get("default", "")
```

## Anti-Patterns

### ❌ Overly Specific Tools

```python
# Too narrow: Only works for exact case
def copy_main_py_to_backup_txt():
    shutil.copy("main.py", "backup.txt")

# ✅ Better: General purpose
def copy_file(args):
    shutil.copy(args["src"], args["dest"])
```

### ❌ Tools with Hidden Dependencies

```python
# Requires global state
current_dir = None

def change_dir(args):
    global current_dir
    current_dir = args["path"]

def read_current_dir():
    return read({"path": current_dir})  # Depends on hidden state

# ✅ Better: Explicit parameters
def read_in_dir(args):
    return read({"path": args["dir"] + "/" + args["file"]})
```

### ❌ Tools That Do Too Much

```python
# One tool doing everything
def process_pipeline(args):
    files = glob(args["pattern"])
    for f in files:
        content = read(f)
        content = transform(content)
        write(f, content)
        test(f)

# ✅ Better: Separate concerns
# Agent composes: glob → read → transform → write → test
```

## Design Guidelines

### 1. Make Tools Composable

```python
# ✅ Good: Input → Output
def add_header(args):
    content = args["content"]
    return args["header"] + "\n" + content

# Can chain: add_header → add_footer → format
```

### 2. Avoid Side Effects

```python
# ❌ Bad: Modifies global state
cache = {}
def memoized_read(args):
    if args["path"] not in cache:
        cache[args["path"]] = read_file(args["path"])
    return cache[args["path"]]

# ✅ Good: Pure function
def read(args):
    return open(args["path"]).read()
```

### 3. Return Structured Data

```python
# ✅ Good: Parseable results
def list_files(args):
    files = glob(args["pattern"])
    return json.dumps({
        "count": len(files),
        "files": files,
        "pattern": args["pattern"]
    })

# Agent can extract fields:
# count = parse(result)["count"]
```

## Real-World Compositions

### 1. Code Review Assistant

```
read(file)                     → Get content
  ↓
bash({"cmd": "linter file"}) → Get issues
  ↓
edit({"old": bad, "new": good}) → Fix issues
  ↓
bash({"cmd": "test file"})       → Verify fixes
```

### 2. Documentation Generator

```
glob({"pat": "**/*.py"})          → Find all modules
  ↓
read(module)                     → Extract docstrings
  ↓
write({"path": "API.md"})       → Generate docs
  ↓
bash({"cmd": "markdown-to-pdf"}) → Convert to PDF
```

### 3. Test Runner

```
bash({"cmd": "git diff --name-only"}) → Get changed files
  ↓
grep({"pat": "test_.*\.py"})              → Find test files
  ↓
bash({"cmd": "pytest tests/"})            → Run tests
  ↓
bash({"cmd": "coverage report"})          → Generate coverage
```

## Measuring Composition

### Cyclomatic Complexity

Count tools used per task:

```
Simple task: 1-2 tools
  → read, write

Medium task: 3-5 tools
  → glob, read, edit, bash

Complex task: 5-10 tools
  → Multi-step workflow with loops
```

### Reusability Ratio

```
Unique tools in codebase: 20
Average tools used per task: 3
Reusability = 3/20 = 15%

Higher is better (tools reused more)
```

## Summary

**Composition > Complexity**

Simple tools + AI reasoning = Powerful capabilities

Design tools to be:
- **Composable**: Input/output compatible
- **Pure**: No hidden dependencies
- **Reusable**: General purpose
- **Transparent**: Clear behavior

Let AI handle composition strategy.
