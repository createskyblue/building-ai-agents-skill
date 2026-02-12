#!/usr/bin/env python3
"""nanocode - minimal claude code alternative"""

import glob as globlib, json, os, re, subprocess, urllib.request

# ==================== 配置层 ====================
# 从环境变量获取 API Key，支持 OpenRouter 或 Anthropic
OPENROUTER_KEY = os.environ.get("OPENROUTER_API_KEY")
# 根据 API Key 类型自动选择对应的 API 端点
API_URL = "https://openrouter.ai/api/v1/messages" if OPENROUTER_KEY else "https://api.anthropic.com/v1/messages"
# 支持通过环境变量 MODEL 自定义模型名称
MODEL = os.environ.get("MODEL", "anthropic/claude-opus-4.5" if OPENROUTER_KEY else "claude-opus-4-5")

# ANSI 颜色代码，用于终端输出美化
RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
BLUE, CYAN, GREEN, YELLOW, RED = (
    "\033[34m",
    "\033[36m",
    "\033[32m",
    "\033[33m",
    "\033[31m",
)


# ==================== 工具实现层 ====================
# 每个工具函数接收 args 字典，返回字符串结果


def read(args):
    """读取文件内容并显示行号"""
    lines = open(args["path"]).readlines()
    offset = args.get("offset", 0)  # 起始行偏移量（可选）
    limit = args.get("limit", len(lines))  # 读取行数限制（可选）
    selected = lines[offset : offset + limit]
    return "".join(f"{offset + idx + 1:4}| {line}" for idx, line in enumerate(selected))


def write(args):
    """写入内容到文件（覆盖模式）"""
    with open(args["path"], "w") as f:
        f.write(args["content"])
    return "ok"


def edit(args):
    """编辑文件：将 old_string 替换为 new_string"""
    text = open(args["path"]).read()
    old, new = args["old"], args["new"]
    if old not in text:
        return "error: old_string not found"
    count = text.count(old)
    # 如果没有 all 标志且出现多次，要求用户确保唯一性
    if not args.get("all") and count > 1:
        return f"error: old_string appears {count} times, must be unique (use all=true)"
    replacement = (
        text.replace(old, new) if args.get("all") else text.replace(old, new, 1)
    )
    with open(args["path"], "w") as f:
        f.write(replacement)
    return "ok"


def glob(args):
    """按通配符模式查找文件，按修改时间倒序排序"""
    pattern = (args.get("path", ".") + "/" + args["pat"]).replace("//", "/")
    files = globlib.glob(pattern, recursive=True)
    # 按文件修改时间排序（最近的在前）
    files = sorted(
        files,
        key=lambda f: os.path.getmtime(f) if os.path.isfile(f) else 0,
        reverse=True,
    )
    return "\n".join(files) or "none"


def grep(args):
    """在文件中搜索正则表达式模式"""
    pattern = re.compile(args["pat"])
    hits = []
    for filepath in globlib.glob(args.get("path", ".") + "/**", recursive=True):
        try:
            for line_num, line in enumerate(open(filepath), 1):
                if pattern.search(line):
                    hits.append(f"{filepath}:{line_num}:{line.rstrip()}")
        except Exception:
            pass  # 忽略无法读取的文件（如二进制文件、目录等）
    return "\n".join(hits[:50]) or "none"


def bash(args):
    """执行 shell 命令，实时流式输出"""
    proc = subprocess.Popen(
        args["cmd"], shell=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,  # 合并 stderr 到 stdout
        text=True
    )
    output_lines = []
    try:
        # 逐行实时读取输出
        while True:
            line = proc.stdout.readline()
            if not line and proc.poll() is not None:
                break
            if line:
                print(f"  {DIM}│ {line.rstrip()}{RESET}", flush=True)  # 实时打印
                output_lines.append(line)
        proc.wait(timeout=30)  # 最多等待 30 秒
    except subprocess.TimeoutExpired:
        proc.kill()
        output_lines.append("\n(timed out after 30s)")
    return "".join(output_lines).strip() or "(empty)"


# ==================== 工具定义层 ====================
# 格式: (描述, 参数schema, 函数)
# 参数schema格式: "参数名": "类型?"  （?表示可选参数）

TOOLS = {
    "read": (
        "Read file with line numbers (file path, not directory)",
        {"path": "string", "offset": "number?", "limit": "number?"},
        read,
    ),
    "write": (
        "Write content to file",
        {"path": "string", "content": "string"},
        write,
    ),
    "edit": (
        "Replace old with new in file (old must be unique unless all=true)",
        {"path": "string", "old": "string", "new": "string", "all": "boolean?"},
        edit,
    ),
    "glob": (
        "Find files by pattern, sorted by mtime",
        {"pat": "string", "path": "string?"},
        glob,
    ),
    "grep": (
        "Search files for regex pattern",
        {"pat": "string", "path": "string?"},
        grep,
    ),
    "bash": (
        "Run shell command",
        {"cmd": "string"},
        bash,
    ),
}


# ==================== 工具执行层 ====================

def run_tool(name, args):
    """执行指定的工具，捕获异常并返回错误信息"""
    try:
        return TOOLS[name][2](args)
    except Exception as err:
        return f"error: {err}"


# ==================== Schema 生成层 ====================
# 将工具定义转换为符合 Claude API 格式的 JSON Schema

def make_schema():
    """生成工具的 JSON Schema 供 API 使用"""
    result = []
    for name, (description, params, _fn) in TOOLS.items():
        properties = {}
        required = []
        for param_name, param_type in params.items():
            is_optional = param_type.endswith("?")  # ? 表示可选
            base_type = param_type.rstrip("?")
            properties[param_name] = {
                "type": "integer" if base_type == "number" else base_type
            }
            if not is_optional:
                required.append(param_name)
        result.append(
            {
                "name": name,
                "description": description,
                "input_schema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            }
        )
    return result


# ==================== API 调用层 ====================

def call_api(messages, system_prompt):
    """调用 Claude/OpenRouter API 发送消息和工具 schema"""
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(
            {
                "model": MODEL,
                "max_tokens": 8192,
                "system": system_prompt,
                "messages": messages,
                "tools": make_schema(),  # 注入工具定义，让 AI 知道可以调用哪些工具
            }
        ).encode(),
        headers={
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
            **({"Authorization": f"Bearer {OPENROUTER_KEY}"} if OPENROUTER_KEY else {"x-api-key": os.environ.get("ANTHROPIC_API_KEY", "")}),
        },
    )
    response = urllib.request.urlopen(request)
    return json.loads(response.read())


def separator():
    """生成分隔线用于美化输出"""
    return f"{DIM}{'─' * min(os.get_terminal_size().columns, 80)}{RESET}"


def render_markdown(text):
    """简单的 Markdown 渲染：将 **粗体** 转换为 ANSI 粗体代码"""
    return re.sub(r"\*\*(.+?)\*\*", f"{BOLD}\\1{RESET}", text)


# ==================== 主程序入口 ====================

def main():
    # 打印启动信息
    print(f"{BOLD}nanocode{RESET} | {DIM}{MODEL} ({'OpenRouter' if OPENROUTER_KEY else 'Anthropic'}) | {os.getcwd()}{RESET}\n")
    messages = []  # 对话历史
    system_prompt = f"Concise coding assistant. cwd: {os.getcwd()}"  # 系统提示词

    while True:
        try:
            print(separator())
            user_input = input(f"{BOLD}{BLUE}❯{RESET} ").strip()
            print(separator())
            if not user_input:
                continue
            if user_input in ("/q", "exit"):  # 退出命令
                break
            if user_input == "/c":  # 清空对话历史
                messages = []
                print(f"{GREEN}⏺ Cleared conversation{RESET}")
                continue

            messages.append({"role": "user", "content": user_input})

            # ==================== Agent 核心循环 ====================
            # 持续调用 API，直到 AI 不再需要使用工具为止
            while True:
                response = call_api(messages, system_prompt)
                content_blocks = response.get("content", [])
                tool_results = []

                # 遍历 AI 返回的内容块（可能是文本或工具调用）
                for block in content_blocks:
                    if block["type"] == "text":
                        # 文本块：直接显示 AI 的回复
                        print(f"\n{CYAN}⏺{RESET} {render_markdown(block['text'])}")

                    if block["type"] == "tool_use":
                        # 工具调用块：执行工具并收集结果
                        tool_name = block["name"]
                        tool_args = block["input"]
                        arg_preview = str(list(tool_args.values())[0])[:50]
                        print(
                            f"\n{GREEN}⏺ {tool_name.capitalize()}{RESET}({DIM}{arg_preview}{RESET})"
                        )

                        result = run_tool(tool_name, tool_args)  # 执行工具
                        result_lines = result.split("\n")
                        preview = result_lines[0][:60]
                        if len(result_lines) > 1:
                            preview += f" ... +{len(result_lines) - 1} lines"
                        elif len(result_lines[0]) > 60:
                            preview += "..."
                        print(f"  {DIM}⎿  {preview}{RESET}")

                        # 将工具结果保存，下次 API 调用时发送给 AI
                        tool_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block["id"],
                                "content": result,
                            }
                        )

                # 将 AI 的回复添加到对话历史
                messages.append({"role": "assistant", "content": content_blocks})

                # 如果没有工具调用，退出循环
                if not tool_results:
                    break
                # 将工具结果作为用户消息发送，让 AI 继续处理
                messages.append({"role": "user", "content": tool_results})

            print()

        except (KeyboardInterrupt, EOFError):
            break
        except Exception as err:
            print(f"{RED}⏺ Error: {err}{RESET}")


if __name__ == "__main__":
    main()
