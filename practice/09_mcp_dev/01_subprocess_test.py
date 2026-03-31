"""
第 10 章 终端控制（10-1~10-2）：subprocess 子进程

本练习演示 Python 标准库 subprocess：同步 run、异步 Popen、管道链与安全注意点。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  API              适用场景                    要点
  ───────────────────────────────────────────────────────────────────
  subprocess.run   简单「跑完即走」            capture_output、timeout、check
  subprocess.Popen 长任务、边跑边读 stdout      poll/wait/communicate/kill
  shell=True       一条字符串当 shell 脚本       注入风险高，勿拼接用户输入
  参数列表          不经 shell 解析              更安全，推荐默认可执行文件+argv
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/09_mcp_dev/01_subprocess_test.py
"""

from __future__ import annotations

import shlex
import subprocess
import sys
import time
from pathlib import Path


def demo_subprocess_run() -> None:
    """subprocess.run 基础：捕获输出、返回码、timeout、shell 与 argv 对比。"""
    print("=== demo_subprocess_run：run() 基础 ===\n")

    r1 = subprocess.run(
        [sys.executable, "-c", "print('hello')"],
        capture_output=True,
        text=True,
    )
    print("argv 列表（无 shell）：")
    print("  returncode =", r1.returncode)
    print("  stdout =", repr(r1.stdout.strip()))
    # 预期输出 ↓
    # argv 列表（无 shell）：
    #   returncode = 0
    #   stdout = 'hello'

    r2 = subprocess.run(
        "echo subprocess-run-demo",
        shell=True,
        capture_output=True,
        text=True,
    )
    print("\nshell=True（整串交给 shell）：")
    print("  returncode =", r2.returncode)
    print("  stdout =", repr(r2.stdout.strip()))
    # 预期输出 ↓
    # shell=True（整串交给 shell）：
    #   returncode = 0
    #   stdout = 'subprocess-run-demo'

    r3 = subprocess.run(
        ["ls", str(Path("/tmp"))],
        capture_output=True,
        text=True,
    )
    line_count = len([ln for ln in r3.stdout.splitlines() if ln.strip()])
    print("\nls /tmp（仅打印行数，避免刷屏）：")
    print("  returncode =", r3.returncode)
    print("  非空行数 ≈", line_count, "（环境不同会变化）")
    # 预期输出 ↓
    # ls /tmp（仅打印行数，避免刷屏）：
    #   returncode = 0
    #   非空行数 ≈ N （环境不同会变化）

    try:
        subprocess.run(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            timeout=1,
            capture_output=True,
        )
    except subprocess.TimeoutExpired as e:
        print("\ntimeout=1 触发 TimeoutExpired：")
        print("  type =", type(e).__name__)
    # 预期输出 ↓
    # timeout=1 触发 TimeoutExpired：
    #   type = TimeoutExpired

    r_bad = subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(2)"],
        capture_output=True,
    )
    print("\n非零退出码（不抛异常，除非 check=True）：")
    print("  returncode =", r_bad.returncode)
    # 预期输出 ↓
    # 非零退出码（不抛异常，除非 check=True）：
    #   returncode = 2

    try:
        subprocess.run(
            [sys.executable, "-c", "import sys; sys.exit(1)"],
            check=True,
            capture_output=True,
        )
    except subprocess.CalledProcessError as e:
        print("check=True 时非零退出 → CalledProcessError，returncode =", e.returncode)
    # 预期输出 ↓
    # check=True 时非零退出 → CalledProcessError，returncode = 1


def demo_subprocess_popen() -> None:
    """Popen：异步启动、实时读 stdout、wait/poll/kill。"""
    print("\n=== demo_subprocess_popen：Popen 与实时输出 ===\n")

    proc = subprocess.Popen(
        [sys.executable, "-u", "-c", "import time; print('a'); time.sleep(0.05); print('b')"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    print("poll() 运行中：", proc.poll())
    # 预期输出 ↓
    # poll() 运行中： None

    line1 = proc.stdout.readline()
    print("第一行：", repr(line1.strip()))
    # 预期输出 ↓
    # 第一行： 'a'

    line2 = proc.stdout.readline()
    print("第二行：", repr(line2.strip()))
    rc = proc.wait()
    print("wait() 后 returncode =", rc)
    # 预期输出 ↓
    # 第二行： 'b'
    # wait() 后 returncode = 0

    slow = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.05)
    slow.kill()
    slow.wait()
    print("\nkill() 后 returncode（POSIX 常为负信号）：", slow.returncode)
    # 预期输出 ↓
    # kill() 后 returncode（POSIX 常为负信号）： -9


def demo_pipe_chain() -> None:
    """管道：ls /tmp | grep 字母 | wc -l 的两种写法。"""
    print("\n=== demo_pipe_chain：管道链 ===\n")

    shell_cmd = "ls /tmp | grep -E '[a-zA-Z]' | wc -l"
    r_shell = subprocess.run(
        shell_cmd,
        shell=True,
        capture_output=True,
        text=True,
    )
    print("方式 A：shell=True 一条命令串")
    print("  returncode =", r_shell.returncode)
    print("  stdout =", repr(r_shell.stdout.strip()))
    # 预期输出 ↓
    # 方式 A：shell=True 一条命令串
    #   returncode = 0
    #   stdout = '42'  （数字随 /tmp 内容变化）

    p1 = subprocess.Popen(
        ["ls", str(Path("/tmp"))],
        stdout=subprocess.PIPE,
        text=True,
    )
    p2 = subprocess.Popen(
        ["grep", "-E", "[a-zA-Z]"],
        stdin=p1.stdout,
        stdout=subprocess.PIPE,
        text=True,
    )
    p1.stdout.close()
    p3 = subprocess.Popen(
        ["wc", "-l"],
        stdin=p2.stdout,
        stdout=subprocess.PIPE,
        text=True,
    )
    p2.stdout.close()
    out, _ = p3.communicate()
    p1.wait()
    p2.wait()
    p3.wait()
    print("\n方式 B：多级 Popen，手动接 stdin/stdout")
    print("  wc -l 输出 =", repr(out.strip()))
    # 预期输出 ↓
    # 方式 B：多级 Popen，手动接 stdin/stdout
    #   wc -l 输出 = '42'  （应与方式 A 一致，随环境变化）


def demo_safety_tips() -> None:
    """安全：避免 shell=True + 用户输入、超时与资源意识。"""
    print("\n=== demo_safety_tips：安全实践 ===\n")

    user_input = "hello; rm -rf /"  # 模拟恶意输入
    safe_argv = ["echo", user_input]
    r = subprocess.run(safe_argv, capture_output=True, text=True)
    print("使用 argv 列表：echo 只把第二参数当字面量（不经过 shell 解析）")
    print("  stdout =", repr(r.stdout.rstrip("\n")))
    # 预期输出 ↓
    # 使用 argv 列表：echo 只把第二参数当字面量（不经过 shell 解析）
    #   stdout = 'hello; rm -rf /'

    dangerous = f"echo {user_input}"
    print("\n若错误地使用 shell=True 拼接用户字符串：")
    print("  命令串 =", repr(dangerous))
    print("  → shell 会解析分号，造成命令注入；演示中不要真正执行 rm。")
    # 预期输出 ↓
    # 若错误地使用 shell=True 拼接用户字符串：
    #   命令串 = 'echo hello; rm -rf /'
    #   → shell 会解析分号，造成命令注入；演示中不要真正执行 rm。

    print("\n建议：")
    print("  - 用户可控内容 → shlex.split + 白名单可执行文件，或专用 API，避免 shell=True")
    print("  - 所有外部命令加 timeout，防止挂死")
    print("  - 限制工作目录（cwd=）与输出长度，防止刷爆内存磁盘")

    # 用 shlex 演示「若必须拼 shell」应先由库拆分（仍不推荐把用户字符串当 shell 脚本）
    parts = shlex.split("echo 'single arg'")
    print("\nshlex.split 示例：", parts)
    # 预期输出 ↓
    # shlex.split 示例： ['echo', 'single arg']


def main() -> None:
    demo_subprocess_run()
    demo_subprocess_popen()
    demo_pipe_chain()
    demo_safety_tips()


if __name__ == "__main__":
    main()
