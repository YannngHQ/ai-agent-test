"""
第 13 章（13-1～13-6）：浏览器自动化基础 — Playwright 与现代替代 Selenium

本练习对比 Selenium 与 Playwright、说明 headless/headed 与浏览器生命周期，并用 Playwright API
演示导航/点击/输入/截图。未安装 Playwright 时自动降级为「打印示例代码」的教育输出，保证脚本可运行。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
  主题              要点
  ───────────────────────────────────────────────────────────────────
  Selenium          生态老、各浏览器需对应 Driver；API 偏命令式
  Playwright        微软维护、自动管理浏览器二进制；API 现代、默认自动等待
  Headless          无界面，适合 CI/爬虫；headed 便于调试
  生命周期          launch → context（可隔离存储）→ page → close
  多标签            browser_context 上 new_page()；pages 列表管理
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/10_browser/01_browser_basics_test.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# 练习脚本直接 uv run 时，确保能 import 项目根目录的 config（本文件未调用 LLM，仅保留路径规范）
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from config import get_bailian_llm


def demo_llm_one_liner() -> None:
    """可选：百炼用一句话对比 Playwright 与 Selenium（失败则跳过，不阻断主流程）。"""
    print("=== demo_llm_one_liner：百炼简评（可选）===\n")
    try:
        llm = get_bailian_llm()
        msg = llm.invoke("用不超过 40 字中文对比 Playwright 与 Selenium。")
        out = getattr(msg, "content", str(msg))
        print("LLM 简评:", out)
        # 预期输出（大模型生成，每次不同）↓
        # LLM 简评: Playwright 自动管理浏览器二进制...
    except Exception as e:
        print("跳过 LLM 调用：", e)
        # 预期输出 ↓
        # 跳过 LLM 调用： ...（无 Key 或网络错误时）


def demo_browser_concepts() -> None:
    """对比 Selenium / Playwright，并说明 headless、headed 与浏览器生命周期。"""
    print("=== demo_browser_concepts：概念对比 ===\n")
    print(
        "Selenium：历史悠久，WebDriver 协议；需为 Chrome/Firefox 等单独配置驱动版本。\n"
        "Playwright：统一 API，自动下载 Chromium/WebKit/Firefox；内置自动等待（元素可操作再动作）。\n"
    )
    print(
        "Headless：后台运行无窗口，适合服务器与批量任务。\n"
        "Headed：弹出真实窗口，适合本地调试与录屏。\n"
    )
    print(
        "典型生命周期：sync_playwright() → chromium.launch() → browser.new_context() → "
        "context.new_page() → page.goto/click/fill → context.close() → browser.close()\n"
        "（异步 API 则为 async with async_playwright() ...）\n"
    )
    # 预期输出 ↓
    # === demo_browser_concepts：概念对比 ===
    #
    # Selenium：历史悠久...
    # Playwright：统一 API...
    # Headless：...
    # Headed：...
    # 典型生命周期：...


def demo_playwright_basics() -> None:
    """Playwright：启动、导航、点击、输入、截图；未安装则打印安装命令与示例代码。"""
    print("=== demo_playwright_basics：Playwright API ===\n")
    try:
        from playwright.async_api import async_playwright  # noqa: F401
    except ImportError:
        print("未检测到 playwright 包。安装命令：")
        print("  uv add playwright && uv run playwright install chromium")
        print("\n以下为等价的异步示例代码（仅打印，不执行）：\n")
        print(
            """
async with async_playwright() as p:
    browser = await p.chromium.launch(headless=True)
    context = await browser.new_context()
    page = await context.new_page()
    await page.goto("https://example.com")
    await page.click("text=More information")
    await page.fill('input[name="q"]', "hello")
    await page.screenshot(path="shot.png")
    await context.close()
    await browser.close()
"""
        )
        # 预期输出 ↓
        # === demo_playwright_basics：Playwright API ===
        #
        # 未检测到 playwright 包。安装命令：
        #   uv add playwright && uv run playwright install chromium
        #
        # 以下为等价的异步示例代码（仅打印，不执行）：
        # async with async_playwright() as p:
        # ...
        return

    async def _run() -> None:
        from playwright.async_api import async_playwright

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context()
                page = await context.new_page()
                await page.goto("https://example.com", wait_until="domcontentloaded")
                title = await page.title()
                print("页面标题:", title)
                # 预期输出 ↓
                # 页面标题: Example Domain
                link = page.locator("a", has_text="More information")
                await link.click()
                await page.wait_for_load_state("domcontentloaded")
                print("点击后 URL:", page.url)
                # 预期输出 ↓
                # 点击后 URL: https://www.iana.org/help/example-domains
                out = Path(_ROOT) / "_practice_browser_shot.png"
                await page.screenshot(path=str(out), full_page=False)
                print("截图已保存:", out)
                # 预期输出 ↓
                # 截图已保存: /opt/project/ai-agent-test/_practice_browser_shot.png
                await context.close()
                await browser.close()
        except Exception as e:
            print("Playwright 已安装但运行失败（常见原因：未执行 playwright install）：", e)
            print("可执行: uv run playwright install chromium")
            # 预期输出 ↓
            # Playwright 已安装但运行失败...

    asyncio.run(_run())


def demo_selenium_comparison() -> None:
    """打印与上文等价的 Selenium 代码片段（不执行，仅对照学习）。"""
    print("=== demo_selenium_comparison：Selenium 对照（print only）===\n")
    print(
        """
# pip install selenium
# 需本机有 chromedriver 或与浏览器主版本匹配

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

opts = Options()
opts.add_argument("--headless=new")
driver = webdriver.Chrome(options=opts)
driver.get("https://example.com")
print(driver.title)
driver.find_element(By.PARTIAL_LINK_TEXT, "More information").click()
driver.find_element(By.CSS_SELECTOR, 'input[name="q"]').send_keys("hello")
driver.save_screenshot("shot_selenium.png")
driver.quit()
"""
    )
    # 预期输出 ↓
    # === demo_selenium_comparison：Selenium 对照（print only）===
    #
    # # pip install selenium
    # ...


def demo_multi_tab() -> None:
    """多标签概念：同一 context 下多个 Page，独立导航与前后台切换。"""
    print("=== demo_multi_tab：多标签控制概念 ===\n")
    print(
        "Playwright：在同一 BrowserContext 上调用 page2 = await context.new_page() 打开第二标签；\n"
        "使用 page.bring_to_front() 切换活动页；context.pages 可枚举当前所有页。\n"
    )
    print(
        "Selenium：driver.switch_to.window(handle) 在窗口句柄间切换；\n"
        "window_handles 列出所有句柄，与 Playwright 的 pages 类似。\n"
    )
    print("注意：多开标签会占用更多内存，爬虫/自动化里常复用单页或有限个数标签。\n")
    # 预期输出 ↓
    # === demo_multi_tab：多标签控制概念 ===
    #
    # Playwright：在同一 BrowserContext...
    # Selenium：driver.switch_to.window...
    # 注意：多开标签...


def main() -> None:
    demo_browser_concepts()
    demo_playwright_basics()
    demo_selenium_comparison()
    demo_multi_tab()
    demo_llm_one_liner()


if __name__ == "__main__":
    main()
