#!/usr/bin/env python3
"""pr-roast: 毒舌但有建设性的 AI 代码审查工具 🔥"""

import os
import sys

import anthropic
import click
import requests
from rich.console import Console
from rich.panel import Panel

console = Console()

MAX_DIFF_LINES = 200

SYSTEM_PROMPT = """你是一个技术极强但说话非常直接的代码审查员，就像一个脾气有点冲但真心帮你的老朋友。

审查规则：
1. 直接点名问题，可以说"这里写得很蠢"，但必须紧接着解释为什么蠢
2. 每个问题后面必须给出具体的改进建议和示例代码（如有必要）
3. 用以下 emoji 标注严重程度：
   🔥 严重——安全漏洞、会导致 bug、性能灾难、逻辑错误
   ⚠️  一般——代码质量差、不规范、潜在风险、可读性烂
   💅 小挑剔——命名不好看、可以更优雅、风格问题
4. 语气像老朋友，可以调侃吐槽，但不是在羞辱
5. 结尾给总分（1–10）和一句毒舌总结

输出结构：
**这个 PR 在干嘛**（一两句话概述）

**问题清单**（按严重程度从高到低排列，每条独立段落）

**总分：X/10**
**一句话**：[精辟总结，可以毒一点]

全程用中文。不要废话，直接开干。"""


def fetch_github_diff(url: str) -> str:
    """从 GitHub PR URL 拉取原始 diff 文本"""
    base = url.rstrip("/")
    diff_url = base if base.endswith(".diff") else base + ".diff"

    try:
        resp = requests.get(
            diff_url,
            timeout=30,
            headers={"Accept": "text/plain", "User-Agent": "pr-roast/1.0"},
        )
        resp.raise_for_status()
        return resp.text
    except requests.exceptions.HTTPError as e:
        console.print(f"[red]获取 diff 失败 (HTTP {e.response.status_code})[/red]")
        console.print(f"[dim]尝试的 URL：{diff_url}[/dim]")
        console.print("[dim]确认是 public repo，且 PR 号正确[/dim]")
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        console.print(f"[red]网络请求失败：{e}[/red]")
        sys.exit(1)


def truncate_diff(diff: str) -> tuple[str, bool]:
    """截断 diff 到前 MAX_DIFF_LINES 行，返回 (内容, 是否被截断)"""
    lines = diff.splitlines()
    if len(lines) > MAX_DIFF_LINES:
        return "\n".join(lines[:MAX_DIFF_LINES]), True
    return diff, False


def roast_diff(diff: str) -> None:
    """调用 Claude，流式输出吐槽审查"""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        console.print("[red]错误：请先设置环境变量 ANTHROPIC_API_KEY[/red]")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    user_message = f"请审查以下代码变更：\n\n```diff\n{diff}\n```"

    console.print()
    console.print(
        Panel(
            "[bold yellow]🔥  PR Roast 正在发动攻击...[/bold yellow]",
            expand=False,
            border_style="yellow",
        )
    )
    console.print()

    with client.messages.stream(
        model="claude-opus-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)

    print()
    console.print()
    console.print("[dim]── 完毕，去改代码吧 ──[/dim]")
    console.print()


@click.command()
@click.option(
    "--url",
    "-u",
    default=None,
    help="GitHub PR URL，例如 https://github.com/owner/repo/pull/123",
)
@click.option(
    "--diff",
    "-d",
    "diff_file",
    default=None,
    type=click.Path(exists=True, readable=True),
    help="本地 git diff 文件路径",
)
def main(url: str | None, diff_file: str | None) -> None:
    """
    PR Roast — 毒舌但有建设性的 AI 代码审查 🔥

    \b
    示例：
      pr-roast --url https://github.com/owner/repo/pull/42
      pr-roast --diff changes.diff
      git diff main | pr-roast --diff /dev/stdin
    """
    if not url and not diff_file:
        console.print("[red]错误：必须提供 --url 或 --diff[/red]")
        console.print("运行 [bold]pr-roast --help[/bold] 查看用法")
        sys.exit(1)

    if url and diff_file:
        console.print("[red]错误：--url 和 --diff 不能同时使用[/red]")
        sys.exit(1)

    # 获取 diff 内容
    if url:
        console.print(f"[cyan]正在抓取 diff...[/cyan]")
        console.print(f"[dim]{url}[/dim]")
        diff_content = fetch_github_diff(url)
    else:
        with open(diff_file, "r", encoding="utf-8", errors="replace") as f:
            diff_content = f.read()

    if not diff_content.strip():
        console.print("[yellow]diff 内容为空，没什么好吐槽的，先去写点代码？[/yellow]")
        sys.exit(0)

    # 截断处理
    diff_content, was_truncated = truncate_diff(diff_content)
    line_count = len(diff_content.splitlines())

    if was_truncated:
        console.print(
            f"[yellow]⚠️  diff 太长，只取前 {MAX_DIFF_LINES} 行（完整审查请拆分 PR）[/yellow]"
        )

    console.print(f"[dim]diff：{line_count} 行[/dim]")

    roast_diff(diff_content)


if __name__ == "__main__":
    main()
