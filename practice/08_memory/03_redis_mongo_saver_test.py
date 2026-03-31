"""
第 9 章 · Redis / MongoDB 检查点持久化概念（9-2～9-4，9-9～9-11）
======================================================

以说明为主：RedisSaver、MongoDBSaver 的用途、Docker 启动方式与连接示例代码；
可选探测本机是否已启动服务（失败则跳过，不影响脚本退出）。

═══════════════════════════════════════════════════════════════════════
知识点速览
═══════════════════════════════════════════════════════════════════════
| 主题 | 要点 |
|------|------|
| RedisSaver | 低延迟、多实例共享检查点；适合会话密集、横向扩展 |
| MongoDBSaver | 文档存储、查询灵活；适合与现有 Mongo 生态统一运维 |
| 依赖包 | uv add langgraph-checkpoint-redis langgraph-checkpoint-mongodb |
| 与本章 JSON FileSaver | FileSaver 教学用；生产优先官方 Redis/Mongo/Postgres 实现 |
═══════════════════════════════════════════════════════════════════════

运行：uv run python practice/08_memory/03_redis_mongo_saver_test.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT_PROJ = Path(__file__).resolve().parents[2]
if str(_ROOT_PROJ) not in sys.path:
    sys.path.insert(0, str(_ROOT_PROJ))

_ROOT = Path(__file__).resolve().parent


def demo_redis_concept() -> None:
    """RedisSaver 概念、Docker 启动命令、连接代码（注释示例，默认不执行）。"""
    print("=== demo_redis_concept：Redis 与 RedisSaver ===\n")
    # 预期输出 ↓
    # === demo_redis_concept：Redis 与 RedisSaver ===
    # （空行）

    print("Docker 启动单机 Redis（与课程一致）：")
    print("  docker run -d -p 6379:6379 redis:latest")
    # 预期输出 ↓
    # Docker 启动单机 Redis（与课程一致）：
    #   docker run -d -p 6379:6379 redis:latest

    print("\n安装检查点包（课程命令）：")
    print("  uv add langgraph-checkpoint-redis langgraph-checkpoint-mongodb")
    # 预期输出 ↓
    # 安装检查点包（课程命令）：
    #   uv add langgraph-checkpoint-redis langgraph-checkpoint-mongodb

    print("\n连接示例（需安装包且 Redis 已启动后再取消注释运行）：")
    print(
        """
  # from langgraph.checkpoint.redis import RedisSaver
  # with RedisSaver.from_conn_string("redis://localhost:6379") as s:
  #     s.setup()
  #     agent = create_react_agent(llm, tools, checkpointer=s)
  #     agent.invoke(..., {"configurable": {"thread_id": "u1"}})
"""
    )
    # 预期输出 ↓
    # 连接示例（需安装包且 Redis 已启动后再取消注释运行）：
    #   # from langgraph.checkpoint.redis import RedisSaver
    #   ...

    # 可选：探测 redis 是否可连（未安装库则跳过）
    try:
        import redis  # type: ignore[import-not-found]

        r = redis.Redis(host="localhost", port=6379, socket_connect_timeout=0.5)
        r.ping()
        print("探测：本机 localhost:6379 Redis 响应 PING — 可用。")
        # 预期输出（本机有 Redis 时）↓
        # 探测：本机 localhost:6379 Redis 响应 PING — 可用。
    except Exception as e:
        print(f"探测：跳过或未连接 Redis（{type(e).__name__}）。")
        # 预期输出（无 Redis 或无 redis 包时）↓
        # 探测：跳过或未连接 Redis（...）。
    print()


def demo_mongo_concept() -> None:
    """MongoDBSaver 概念、Docker 启动、连接示例（注释）。"""
    print("=== demo_mongo_concept：MongoDB 与 MongoDBSaver ===\n")
    # 预期输出 ↓
    # === demo_mongo_concept：MongoDB 与 MongoDBSaver ===
    # （空行）

    print("Docker 启动单机 MongoDB：")
    print("  docker run -d -p 27017:27017 mongo:latest")
    # 预期输出 ↓
    # Docker 启动单机 MongoDB：
    #   docker run -d -p 27017:27017 mongo:latest

    print("\n连接示例（需安装包且 Mongo 已启动后再查阅官方文档细化）：")
    print(
        """
  # from langgraph.checkpoint.mongodb import MongoDBSaver
  # from pymongo import MongoClient
  # client = MongoClient("mongodb://localhost:27017")
  # checkpointer = MongoDBSaver(client, db_name="checkpointing_db")
  # agent = create_react_agent(llm, tools, checkpointer=checkpointer)
"""
    )
    # 预期输出 ↓
    # 连接示例（需安装包且 Mongo 已启动后再查阅官方文档细化）：
    #   # from langgraph.checkpoint.mongodb import MongoDBSaver
    #   ...

    try:
        from pymongo import MongoClient  # type: ignore[import-not-found]

        client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=500)
        client.admin.command("ping")
        print("探测：本机 MongoDB admin.ping 成功 — 可用。")
        # 预期输出（本机有 Mongo 时）↓
        # 探测：本机 MongoDB admin.ping 成功 — 可用。
        client.close()
    except Exception as e:
        print(f"探测：跳过或未连接 MongoDB（{type(e).__name__}）。")
        # 预期输出（无 Mongo 或无 pymongo 时）↓
        # 探测：跳过或未连接 MongoDB（...）。
    print()


def demo_persistence_comparison() -> None:
    """Memory / File(JSON) / Redis / Mongo 四类持久化方式对比表。"""
    print("=== demo_persistence_comparison：持久化选型 ===\n")
    # 预期输出 ↓
    # === demo_persistence_comparison：持久化选型 ===
    # （空行）

    print(
        "| 方式 | 进程重启 | 多实例共享 | 典型场景 |\n"
        "|------|----------|------------|----------|\n"
        "| MemorySaver | 丢失 | 否 | 开发调试、单测 |\n"
        "| FileSaver（本章 JSON 演示） | 保留（单文件） | 需共享文件系统 | 单机实验、理解结构 |\n"
        "| RedisSaver | 保留 | 是（Redis 集群） | 低延迟、会话密集 |\n"
        "| MongoDBSaver | 保留 | 是 | 与业务同栈、文档查询 |\n"
    )
    # 预期输出 ↓
    # | 方式 | 进程重启 | 多实例共享 | 典型场景 |
    # |------|----------|------------|----------|
    # （表体若干行）
    print()


def demo_docker_compose() -> None:
    """说明 practice/08_memory/docker-compose.yml 的用途与启动命令。"""
    print("=== demo_docker_compose：Redis + Mongo 一键起 ===\n")
    # 预期输出 ↓
    # === demo_docker_compose：Redis + Mongo 一键起 ===
    # （空行）

    yml = _ROOT / "docker-compose.yml"
    print("compose 文件路径:", yml)
    # 预期输出 ↓
    # compose 文件路径: .../practice/08_memory/docker-compose.yml
    print("文件存在:", yml.is_file())
    # 预期输出 ↓
    # 文件存在: True

    print("\n推荐命令（在项目根目录执行）：")
    print("  docker compose -f practice/08_memory/docker-compose.yml up -d")
    print("  docker compose -f practice/08_memory/docker-compose.yml down")
    # 预期输出 ↓
    # 推荐命令（在项目根目录执行）：
    #   docker compose -f practice/08_memory/docker-compose.yml up -d
    #   docker compose -f practice/08_memory/docker-compose.yml down

    if yml.is_file():
        text = yml.read_text(encoding="utf-8")
        print("\n--- docker-compose.yml 开头片段 ---")
        print("\n".join(text.splitlines()[:12]))
        # 预期输出 ↓
        # --- docker-compose.yml 开头片段 ---
        # # 第 9 章练习配套：...
        # services:
        #   redis:
        #   ...
    print()


if __name__ == "__main__":
    demo_redis_concept()
    demo_mongo_concept()
    demo_persistence_comparison()
    demo_docker_compose()
