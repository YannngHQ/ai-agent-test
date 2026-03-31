"""
6-3 高德地图 MCP Server 接入原理
===================================

承接 02_mcp_principles：02 讲了 MCP 协议原理和生态。
本文件以高德地图 MCP Server 为真实案例，讲透第三方 MCP 服务的接入原理。


一、高德 MCP 整体架构
═══════════════════════════════════════════════════════════════════════
  用户提问: "从北京到上海怎么走？"
       │
       ▼
  ┌──────────────────┐
  │ AI Host (Cursor)  │  ← 你的 AI 应用
  │   ├─ LLM 模型     │  ← 分析问题，决定调哪个工具
  │   └─ MCP Client   │  ← Host 内部的通信模块
  └────────┬─────────┘
           │ JSON-RPC（Streamable HTTP / stdio）
           ▼
  ┌──────────────────┐
  │ 高德 MCP Server   │  ← 高德提供的服务进程
  │   ├─ maps_geo      │  ← 地理编码
  │   ├─ maps_weather  │  ← 天气查询
  │   ├─ maps_direction│  ← 路径规划
  │   └─ maps_search   │  ← POI搜索
  └────────┬─────────┘
           │ HTTP API
           ▼
  ┌──────────────────┐
  │ 高德地图 REST API  │  ← 真实的地图数据服务
  └──────────────────┘
═══════════════════════════════════════════════════════════════════════


二、两种接入方式对比
═══════════════════════════════════════════════════════════════════════
  方式              传输层              原理
  ────────────────────────────────────────────────────────────────
  Streamable HTTP   HTTP 流式响应       Cursor 直连高德云端 Server
  Node.js stdio     标准输入/输出管道   npx 启动本地 Node 进程做中间层
  ────────────────────────────────────────────────────────────────

  Streamable HTTP（推荐）:
    Cursor → HTTPS → https://mcp.amap.com/mcp?key=xxx
    类比：浏览器直接请求 REST API

  Node.js stdio:
    Cursor → stdin/stdout → 本地 Node 进程 → HTTPS → 高德 API
    类比：本地代理/中间件
═══════════════════════════════════════════════════════════════════════


三、高德 MCP 提供的 12 个工具
═══════════════════════════════════════════════════════════════════════
  类别        工具名                          功能
  ────────────────────────────────────────────────────────────────
  地理编码    maps_geo                        地址 → 经纬度
              maps_regeocode                  经纬度 → 地址
  位置服务    maps_ip_location                IP 定位
              maps_weather                    天气查询
  路径规划    maps_direction_walking           步行路线
              maps_direction_driving           驾车路线
              maps_direction_transit_integrated 公交/地铁
              maps_bicycling                   骑行路线
  POI搜索    maps_text_search                关键词搜索
              maps_around_search              周边搜索
              maps_search_detail              POI 详情
  距离测量    maps_distance                   两点间距离
  ────────────────────────────────────────────────────────────────
  每个工具都有标准的 JSON Schema 描述，LLM 据此决定调哪个。
═══════════════════════════════════════════════════════════════════════


四、AI 调用高德 MCP 的 7 步流程
═══════════════════════════════════════════════════════════════════════
  Step 1  Client 连接 → MCP Server（握手 + 能力协商）
  Step 2  Client 发 tools/list → 获取 12 个工具的 Schema
  Step 3  用户提问 → Client 把"工具描述 + 用户问题"发给 LLM
  Step 4  LLM 分析 → 决定用 maps_direction_driving(origin, destination)
  Step 5  Client 发 tools/call → MCP Server 执行
  Step 6  MCP Server → 调高德 REST API → 返回结果
  Step 7  LLM 结合结果 → 生成自然语言回答
═══════════════════════════════════════════════════════════════════════


五、Cursor 接入配置
═══════════════════════════════════════════════════════════════════════
  方式一：Streamable HTTP（推荐，零依赖）
  {
    "mcpServers": {
      "amap-maps": {
        "url": "https://mcp.amap.com/mcp?key=你的API_KEY"
      }
    }
  }

  方式二：Node.js stdio（需要 Node.js >= v22.14.0）
  {
    "mcpServers": {
      "amap-maps": {
        "command": "npx",
        "args": ["-y", "@amap/amap-maps-mcp-server"],
        "env": {
          "AMAP_MAPS_API_KEY": "你的API_KEY"
        }
      }
    }
  }
═══════════════════════════════════════════════════════════════════════


六、用 langchain_mcp_adapters 在 Python 代码中接入高德 MCP
═══════════════════════════════════════════════════════════════════════
  Cursor 接入 = JSON 配置文件，Cursor 自动处理一切。
  Python 代码接入 = 自己用 langchain_mcp_adapters 创建 Client。

  核心类：MultiServerMCPClient
  安装：pip install langchain-mcp-adapters langgraph

  三种 transport 类型：
    "stdio"   → 启动本地子进程（command + args）
    "sse"     → 连 SSE 端点（url 指向 /sse）
    "http"    → 连 Streamable HTTP 端点（url 指向 /mcp）← 推荐

  Python 代码接入高德 MCP 的流程：
    ┌──────────────────────────────────────────────────────────────┐
    │  MultiServerMCPClient({"amap": {                            │
    │      "url": "https://mcp.amap.com/sse?key=xxx",             │
    │      "transport": "sse"                                     │
    │  }})                                                        │
    │       │                                                      │
    │       ▼ await client.get_tools()                             │
    │  [LangChain Tool, LangChain Tool, ...]                      │
    │       │                                                      │
    │       ▼ create_react_agent(llm, tools)                      │
    │  Agent（能自动调高德 MCP 工具）                                │
    │       │                                                      │
    │       ▼ agent.ainvoke("北京天气？")                           │
    │  最终回答                                                     │
    └──────────────────────────────────────────────────────────────┘
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/03_amap_mcp_test.py
"""

import json
from config import get_gateway_llm
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

llm = get_gateway_llm()


# ============================================================
# 1. 高德 MCP 工具注册表（模拟 tools/list 返回）
#
#    展示高德 MCP Server 注册的工具 Schema，
#    这就是 LLM "看到"的工具描述信息。
# ============================================================

def demo_amap_tool_schemas():
    """
    模拟高德 MCP Server 的 tools/list 响应。
    LLM 根据这些 Schema 判断该调哪个工具。

    核心要点：
    - name: 工具名称（LLM 引用它来发起调用）
    - description: 功能描述（LLM 据此理解工具能力）
    - inputSchema: JSON Schema（LLM 据此构造参数）
    """
    print("=== 1. 高德 MCP 工具 Schema（tools/list 响应）===\n")

    amap_tools = [
        {
            "name": "maps_geo",
            "description": "将详细的结构化地址转换为经纬度坐标。"
                           "支持对地标性名胜景区、建筑物名称解析为经纬度坐标。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "address": {
                        "type": "string",
                        "description": "结构化地址信息，如：北京市朝阳区阜通东大街6号",
                    },
                    "city": {
                        "type": "string",
                        "description": "指定查询的城市（可选，提高精度）",
                    },
                },
                "required": ["address"],
            },
        },
        {
            "name": "maps_weather",
            "description": "查询目标城市/区域的天气情况，包括温度、湿度、风力等。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称或 adcode，如：北京、110000",
                    },
                },
                "required": ["city"],
            },
        },
        {
            "name": "maps_direction_driving",
            "description": "驾车路径规划。根据起终点坐标，返回驾车路线方案，"
                           "包含距离、预计时间、途经道路。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "origin": {
                        "type": "string",
                        "description": "起点经纬度，格式：经度,纬度",
                    },
                    "destination": {
                        "type": "string",
                        "description": "终点经纬度，格式：经度,纬度",
                    },
                },
                "required": ["origin", "destination"],
            },
        },
        {
            "name": "maps_around_search",
            "description": "搜索某个位置附近的 POI（兴趣点），如餐厅、酒店、加油站等。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "中心点经纬度，格式：经度,纬度",
                    },
                    "keywords": {
                        "type": "string",
                        "description": "搜索关键词，如：餐厅、加油站",
                    },
                    "radius": {
                        "type": "integer",
                        "description": "搜索半径（米），默认 1000",
                    },
                },
                "required": ["location", "keywords"],
            },
        },
    ]

    print(f"高德 MCP Server 注册了 {len(amap_tools)} 个工具（此处展示 4 个）:\n")
    for tool in amap_tools:
        print(f"  [{tool['name']}]")
        print(f"    描述: {tool['description'][:40]}...")
        required = tool["inputSchema"].get("required", [])
        print(f"    必填参数: {required}")
        print()
    # 预期输出 ↓
    # 高德 MCP Server 注册了 4 个工具（此处展示 4 个）:
    #
    #   [maps_geo]
    #     描述: 将详细的结构化地址转换为经纬度坐标。支持对地标性名胜景区、建筑物名称解析为...
    #     必填参数: ['address']
    #
    #   [maps_weather]
    #     描述: 查询目标城市/区域的天气情况，包括温度、湿度、风力等。...
    #     必填参数: ['city']
    #
    #   [maps_direction_driving]
    #     描述: 驾车路径规划。根据起终点坐标，返回驾车路线方案，包含距离、预计时...
    #     必填参数: ['origin', 'destination']
    #
    #   [maps_around_search]
    #     描述: 搜索某个位置附近的 POI（兴趣点），如餐厅、酒店、加油站等。...
    #     必填参数: ['location', 'keywords']

    print("完整 JSON-RPC 响应（tools/list）:")
    jsonrpc_response = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"tools": amap_tools},
    }
    print(json.dumps(jsonrpc_response, indent=2, ensure_ascii=False)[:500] + "\n  ...")
    # 预期输出 ↓
    # { "jsonrpc": "2.0", "id": 1, "result": { "tools": [...] } }


# ============================================================
# 2. 模拟高德 MCP 7 步调用流程
#
#    完整模拟：用户问路 → LLM 决策 → 调工具 → 生成回答
#    不调真实 API，纯内存模拟理解流程。
# ============================================================

def demo_amap_call_flow():
    """
    模拟用户问"从天安门到故宫怎么走"的完整 MCP 调用流程。
    7 步流程全部可视化输出。
    """
    print("=== 2. 高德 MCP 7 步调用流程模拟 ===\n")

    # --- 模拟高德 MCP Server ---
    class AmapMCPServer:
        """模拟高德 MCP Server（内置模拟数据）"""

        def __init__(self):
            self.tools = {
                "maps_geo": {
                    "name": "maps_geo",
                    "description": "地址 → 经纬度",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "address": {"type": "string"},
                        },
                        "required": ["address"],
                    },
                },
                "maps_direction_walking": {
                    "name": "maps_direction_walking",
                    "description": "步行路径规划",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "origin": {"type": "string"},
                            "destination": {"type": "string"},
                        },
                        "required": ["origin", "destination"],
                    },
                },
                "maps_weather": {
                    "name": "maps_weather",
                    "description": "天气查询",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "city": {"type": "string"},
                        },
                        "required": ["city"],
                    },
                },
            }
            self.mock_data = {
                "maps_geo": {
                    "天安门": {"location": "116.397428,39.90923", "formatted_address": "北京市东城区天安门"},
                    "故宫": {"location": "116.403414,39.924091", "formatted_address": "北京市东城区景山前街4号"},
                },
                "maps_direction_walking": {
                    "default": {
                        "distance": "920",
                        "duration": "780",
                        "steps": [
                            {"instruction": "沿天安门广场向北步行200米", "distance": "200"},
                            {"instruction": "穿过金水桥继续向北420米", "distance": "420"},
                            {"instruction": "到达故宫午门（南门入口）", "distance": "300"},
                        ],
                    },
                },
                "maps_weather": {
                    "北京": {"temperature": "26", "weather": "晴", "humidity": "45%", "wind": "南风3级"},
                },
            }

        def handle(self, method: str, params: dict = None) -> dict:
            if method == "initialize":
                return {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "amap-maps", "version": "1.0.0"},
                    "capabilities": {"tools": {"listChanged": True}},
                }
            elif method == "tools/list":
                return {"tools": list(self.tools.values())}
            elif method == "tools/call":
                return self._call_tool(params["name"], params.get("arguments", {}))
            return {"error": f"Unknown method: {method}"}

        def _call_tool(self, name: str, args: dict) -> dict:
            if name == "maps_geo":
                addr = args["address"]
                data = self.mock_data["maps_geo"].get(addr, {"location": "未找到", "formatted_address": addr})
                return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
            elif name == "maps_direction_walking":
                data = self.mock_data["maps_direction_walking"]["default"]
                return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
            elif name == "maps_weather":
                city = args["city"]
                data = self.mock_data["maps_weather"].get(city, {"weather": "未知"})
                return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
            return {"content": [{"type": "text", "text": f"未知工具: {name}"}]}

    server = AmapMCPServer()

    # ---- Step 1: 连接 + 初始化 ----
    print("[Step 1] Client 连接 MCP Server（握手）")
    init = server.handle("initialize", {
        "protocolVersion": "2024-11-05",
        "clientInfo": {"name": "cursor", "version": "1.0"},
    })
    print(f"  Server: {init['serverInfo']['name']} v{init['serverInfo']['version']}")
    print(f"  协议: {init['protocolVersion']}")
    # 预期输出 ↓
    # [Step 1] Client 连接 MCP Server（握手）
    #   Server: amap-maps v1.0.0
    #   协议: 2024-11-05

    # ---- Step 2: 获取工具列表 ----
    print("\n[Step 2] Client 获取工具列表（tools/list）")
    tools_result = server.handle("tools/list")
    tool_descriptions = []
    for t in tools_result["tools"]:
        desc = f"  - {t['name']}: {t['description']}"
        print(desc)
        tool_descriptions.append(f"{t['name']}: {t['description']}")
    # 预期输出 ↓
    # [Step 2] Client 获取工具列表（tools/list）
    #   - maps_geo: 地址 → 经纬度
    #   - maps_direction_walking: 步行路径规划
    #   - maps_weather: 天气查询

    # ---- Step 3: 用户提问，组装 Prompt ----
    user_question = "从天安门到故宫怎么走？顺便看看北京天气。"
    print(f"\n[Step 3] 用户提问: \"{user_question}\"")
    system_prompt = (
        "你有以下工具可用:\n"
        + "\n".join(tool_descriptions)
        + "\n\n请分析用户问题，返回需要调用的工具和参数。"
        "格式: {\"tool_calls\": [{\"name\": \"工具名\", \"arguments\": {参数}}]}"
    )
    print(f"  System Prompt 包含 {len(tool_descriptions)} 个工具描述")
    print(f"  → 发送给 LLM 判断要调哪些工具")
    # 预期输出 ↓
    # [Step 3] 用户提问: "从天安门到故宫怎么走？顺便看看北京天气。"
    #   System Prompt 包含 3 个工具描述
    #   → 发送给 LLM 判断要调哪些工具

    # ---- Step 4: LLM 决策（模拟） ----
    print("\n[Step 4] LLM 分析决策（模拟）")
    llm_decision = {
        "tool_calls": [
            {"name": "maps_geo", "arguments": {"address": "天安门"}},
            {"name": "maps_geo", "arguments": {"address": "故宫"}},
            {"name": "maps_direction_walking", "arguments": {
                "origin": "116.397428,39.90923",
                "destination": "116.403414,39.924091",
            }},
            {"name": "maps_weather", "arguments": {"city": "北京"}},
        ],
    }
    print(f"  LLM 决定调用 {len(llm_decision['tool_calls'])} 次工具:")
    for tc in llm_decision["tool_calls"]:
        print(f"    → {tc['name']}({tc['arguments']})")
    # 预期输出 ↓
    # [Step 4] LLM 分析决策（模拟）
    #   LLM 决定调用 4 次工具:
    #     → maps_geo({'address': '天安门'})
    #     → maps_geo({'address': '故宫'})
    #     → maps_direction_walking({'origin': '116.397428,39.90923', ...})
    #     → maps_weather({'city': '北京'})

    # ---- Step 5 & 6: 执行工具调用 + 获取结果 ----
    print("\n[Step 5-6] 执行工具调用（Client → MCP Server → 高德 API）")
    tool_results = []
    for tc in llm_decision["tool_calls"]:
        result = server.handle("tools/call", {
            "name": tc["name"],
            "arguments": tc["arguments"],
        })
        result_text = result["content"][0]["text"]
        tool_results.append({"tool": tc["name"], "result": result_text})
        print(f"  [{tc['name']}] → {result_text[:60]}...")
    # 预期输出 ↓
    # [Step 5-6] 执行工具调用（Client → MCP Server → 高德 API）
    #   [maps_geo] → {"location": "116.397428,39.90923", "formatted_address"...
    #   [maps_geo] → {"location": "116.403414,39.924091", "formatted_addres...
    #   [maps_direction_walking] → {"distance": "920", "duration": "780", "steps"...
    #   [maps_weather] → {"temperature": "26", "weather": "晴", "humidity": "45%...

    # ---- Step 7: LLM 生成最终回答（模拟） ----
    print("\n[Step 7] LLM 结合工具结果生成回答")
    final_answer = (
        "从天安门到故宫步行约920米，预计13分钟：\n"
        "  1. 沿天安门广场向北步行200米\n"
        "  2. 穿过金水桥继续向北420米\n"
        "  3. 到达故宫午门（南门入口）\n\n"
        "北京今天天气：晴，26°C，湿度45%，南风3级，适合出行！"
    )
    print(f"  最终回答:\n{final_answer}")
    # 预期输出 ↓
    # [Step 7] LLM 结合工具结果生成回答
    #   最终回答:
    # 从天安门到故宫步行约920米，预计13分钟：
    #   1. 沿天安门广场向北步行200米
    #   2. 穿过金水桥继续向北420米
    #   3. 到达故宫午门（南门入口）
    #
    # 北京今天天气：晴，26°C，湿度45%，南风3级，适合出行！


# ============================================================
# 3. 两种接入方式底层原理对比
#
#    Streamable HTTP vs Node.js stdio 到底发生了什么
# ============================================================

def demo_integration_methods():
    """
    对比两种接入方式的底层通信过程。
    不调真实 API，纯展示原理。
    """
    print("=== 3. 两种接入方式底层原理 ===\n")

    print("=" * 65)
    print("方式一：Streamable HTTP（推荐）")
    print("=" * 65)
    print("""
  配置：
  {
    "mcpServers": {
      "amap-maps": {
        "url": "https://mcp.amap.com/mcp?key=YOUR_KEY"
      }
    }
  }

  通信流程：
  ┌────────┐   HTTPS POST    ┌───────────────────┐   HTTP    ┌──────────┐
  │ Cursor │ ──────────────→ │ mcp.amap.com/mcp  │ ───────→ │ 高德 API  │
  │(Client)│ ←────────────── │ (高德 MCP Server)   │ ←─────── │ (数据源)  │
  └────────┘   流式 JSON-RPC  └───────────────────┘  JSON    └──────────┘

  特点：
  ✅ 零依赖，不需装 Node.js
  ✅ 高德托管 Server，免运维
  ✅ 低延迟（直连）
  ⚠️  依赖网络（需要能访问 mcp.amap.com）
""")

    print("=" * 65)
    print("方式二：Node.js stdio")
    print("=" * 65)
    print("""
  配置：
  {
    "mcpServers": {
      "amap-maps": {
        "command": "npx",
        "args": ["-y", "@amap/amap-maps-mcp-server"],
        "env": { "AMAP_MAPS_API_KEY": "YOUR_KEY" }
      }
    }
  }

  通信流程：
  ┌────────┐  stdin/stdout  ┌─────────────────────┐   HTTP   ┌──────────┐
  │ Cursor │ ────────────→ │ 本地 Node.js 进程     │ ───────→ │ 高德 API  │
  │(Client)│ ←──────────── │(@amap/amap-maps-mcp) │ ←─────── │ (数据源)  │
  └────────┘   JSON-RPC     └─────────────────────┘  JSON    └──────────┘
                                    ▲
                                    │
                            npx 自动下载并启动

  特点：
  ✅ 本地可调试（抓 stdin/stdout 看数据）
  ✅ 可定制化、可离线缓存
  ⚠️  需要 Node.js >= v22.14.0
  ⚠️  npx 首次启动慢（需下载包）
  ⚠️  Server 随 Cursor 启停
""")

    # --- 模拟两种方式的 JSON-RPC 请求包 ---
    print("两种方式的 JSON-RPC 请求格式完全相同：")
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "maps_weather",
            "arguments": {"city": "北京"},
        },
    }
    print(json.dumps(request, indent=2, ensure_ascii=False))
    print("\n→ 区别只在传输层：HTTP 还是 stdin/stdout")
    print("→ 上层 JSON-RPC 协议完全一样，所以换接入方式对 LLM 零影响")
    # 预期输出 ↓
    # 两种方式的 JSON-RPC 请求格式完全相同：
    # {
    #   "jsonrpc": "2.0",
    #   "id": 1,
    #   "method": "tools/call",
    #   "params": {
    #     "name": "maps_weather",
    #     "arguments": {"city": "北京"}
    #   }
    # }
    # → 区别只在传输层：HTTP 还是 stdin/stdout
    # → 上层 JSON-RPC 协议完全一样，所以换接入方式对 LLM 零影响


# ============================================================
# 4. 模拟 Cursor 接入高德 MCP 的完整 JSON-RPC 会话
#
#    从初始化到工具调用的每一条消息
# ============================================================

def demo_jsonrpc_session():
    """
    模拟 Cursor 连接高德 MCP Server 的完整 JSON-RPC 消息交换。
    逐条展示请求和响应，理解协议级别发生了什么。
    """
    print("=== 4. 完整 JSON-RPC 会话跟踪 ===\n")

    session = [
        {
            "step": "1. 初始化握手",
            "request": {
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"roots": {"listChanged": True}},
                    "clientInfo": {"name": "cursor", "version": "0.48"},
                },
            },
            "response": {
                "jsonrpc": "2.0", "id": 1,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "amap-maps-mcp-server", "version": "1.0.0"},
                    "capabilities": {"tools": {"listChanged": True}},
                },
            },
        },
        {
            "step": "2. 工具发现",
            "request": {
                "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {},
            },
            "response": {
                "jsonrpc": "2.0", "id": 2,
                "result": {
                    "tools": [
                        {"name": "maps_geo", "description": "地址→经纬度", "inputSchema": {"type": "object", "properties": {"address": {"type": "string"}}, "required": ["address"]}},
                        {"name": "maps_weather", "description": "天气查询", "inputSchema": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}},
                        {"name": "maps_direction_driving", "description": "驾车路线", "inputSchema": {"type": "object", "properties": {"origin": {"type": "string"}, "destination": {"type": "string"}}, "required": ["origin", "destination"]}},
                    ],
                },
            },
        },
        {
            "step": "3. 工具调用（天气）",
            "request": {
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "maps_weather", "arguments": {"city": "杭州"}},
            },
            "response": {
                "jsonrpc": "2.0", "id": 3,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({
                        "city": "杭州",
                        "weather": "多云",
                        "temperature": "23",
                        "humidity": "62%",
                        "wind": "东南风2级",
                    }, ensure_ascii=False)}],
                },
            },
        },
    ]

    for item in session:
        print(f"[{item['step']}]")
        print(f"  → 请求: {json.dumps(item['request'], ensure_ascii=False)[:80]}...")
        print(f"  ← 响应: {json.dumps(item['response'], ensure_ascii=False)[:80]}...")
        print()
    # 预期输出 ↓
    # [1. 初始化握手]
    #   → 请求: {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"prot...
    #   ← 响应: {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2024-11-05...
    #
    # [2. 工具发现]
    #   → 请求: {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}...
    #   ← 响应: {"jsonrpc": "2.0", "id": 2, "result": {"tools": [{"name": "maps_geo"...
    #
    # [3. 工具调用（天气）]
    #   → 请求: {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name"...
    #   ← 响应: {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "...

    print("关键洞察：")
    print("  ① 所有通信都是标准 JSON-RPC 2.0，与 02 文件学的完全一样")
    print("  ② 高德只是按 MCP 协议 '包装' 了自己的 REST API")
    print("  ③ Cursor 不需要知道后面是高德 API，只需要知道 MCP 协议")
    print("  ④ 这就是 MCP 的价值：标准化的工具接入协议")


# ============================================================
# 5. 用 LLM 模拟工具选择决策
#
#    给 LLM 高德工具描述，让它自己决定调哪个工具
# ============================================================

def demo_llm_tool_selection():
    """
    真实调用 LLM，给它高德工具描述，让它分析用户问题并选择工具。
    展示 MCP 中 LLM 的"大脑"是如何工作的。
    """
    print("=== 5. LLM 工具选择决策 ===\n")

    tool_descriptions = """
可用工具：
1. maps_geo(address: str, city?: str) — 地址转经纬度
2. maps_regeocode(location: str) — 经纬度转地址
3. maps_weather(city: str) — 天气查询
4. maps_direction_driving(origin: str, destination: str) — 驾车路线
5. maps_direction_walking(origin: str, destination: str) — 步行路线
6. maps_direction_transit_integrated(origin: str, destination: str, city: str) — 公交路线
7. maps_text_search(keywords: str, city?: str) — 关键词搜索 POI
8. maps_around_search(location: str, keywords: str, radius?: int) — 周边搜索
9. maps_distance(origins: str, destination: str) — 距离测量
""".strip()

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "你是 MCP 工具调度器。根据用户问题，从可用工具中选择需要调用的工具。\n"
         "返回格式：每行一个调用，格式为 工具名(参数=值)\n"
         "如果需要多步骤，按执行顺序列出（先地址编码再路线规划）。\n\n"
         f"{tool_descriptions}"),
        ("human", "{question}"),
    ])

    chain = prompt | llm | StrOutputParser()

    test_cases = [
        "杭州今天天气怎么样？",
        "从公司（北京市海淀区中关村大街1号）开车到首都机场要多久？",
        "我在西湖附近，帮我找个评价好的餐厅",
    ]

    for q in test_cases:
        print(f"用户: {q}")
        result = chain.invoke({"question": q})
        print(f"LLM 决策:\n{result}\n")
    # 预期输出（大模型生成，每次不同）↓
    # 用户: 杭州今天天气怎么样？
    # LLM 决策:
    # maps_weather(city=杭州)
    #
    # 用户: 从公司（北京市海淀区中关村大街1号）开车到首都机场要多久？
    # LLM 决策:
    # maps_geo(address=北京市海淀区中关村大街1号)
    # maps_geo(address=首都机场)
    # maps_direction_driving(origin=..., destination=...)
    #
    # 用户: 我在西湖附近，帮我找个评价好的餐厅
    # LLM 决策:
    # maps_geo(address=西湖, city=杭州)
    # maps_around_search(location=..., keywords=餐厅)


# ============================================================
# 6. 高德 MCP 接入原理总结
#
#    对比 "没有 MCP" vs "有 MCP"，理解 MCP 的价值
# ============================================================

def demo_value_comparison():
    """
    对比传统方式和 MCP 方式接入高德地图，理解为什么要用 MCP。
    """
    print("=== 6. 高德 MCP 的价值 ===\n")

    print("没有 MCP 时，AI 应用接入高德地图：")
    print("-" * 60)
    print("""
  开发者需要：
  ① 阅读高德 REST API 文档（几十个接口）
  ② 手写 HTTP 请求代码（requests.get + 参数拼接）
  ③ 手写工具描述（@tool 装饰器 + 参数 Schema）
  ④ 手写结果解析（JSON → 自然语言）
  ⑤ 手写错误处理（网络超时、参数错误...）
  ⑥ 每个 AI 应用都要重复写一遍

  代码示例（伪代码）：
    @tool
    def get_driving_route(origin: str, dest: str) -> str:
        resp = requests.get("https://restapi.amap.com/v3/direction/driving",
                            params={"key": API_KEY, "origin": origin, ...})
        data = resp.json()
        # 手动解析 data["route"]["paths"][0]["steps"]...
        return formatted_result
""")

    print("有 MCP 后，AI 应用接入高德地图：")
    print("-" * 60)
    print("""
  开发者只需要：
  ① 配置一行 URL（Streamable HTTP）或一条 npx 命令（stdio）
  ② 没了。高德封装好了一切。

  Cursor 配置：
    {"mcpServers": {"amap": {"url": "https://mcp.amap.com/mcp?key=xxx"}}}

  发生了什么：
    高德 MCP Server 内部做了：
      ✅ 工具注册（12 个工具 + JSON Schema 描述）
      ✅ 参数验证 + 类型转换
      ✅ HTTP 请求 + 鉴权（API Key）
      ✅ 结果格式化（原始 JSON → 自然语言友好格式）
      ✅ 错误处理 + 降级
""")

    print("核心洞察：")
    print("=" * 60)
    insights = [
        "MCP 是 '工具提供方' 和 'AI 应用方' 之间的标准接口",
        "高德实现一次 MCP Server → 所有 MCP Host 都能用",
        "Cursor/Claude/ChatGPT 只需要懂 MCP 协议，不需要懂高德 API",
        "这就像 USB 接口：设备厂商实现 USB 协议 → 所有电脑都能识别",
        "未来趋势：每个有 API 的服务都会提供 MCP Server",
    ]
    for i, insight in enumerate(insights, 1):
        print(f"  {i}. {insight}")
    # 预期输出 ↓
    # 核心洞察：
    # ════════════════════════════════════════════════════════════════
    #   1. MCP 是 '工具提供方' 和 'AI 应用方' 之间的标准接口
    #   2. 高德实现一次 MCP Server → 所有 MCP Host 都能用
    #   3. Cursor/Claude/ChatGPT 只需要懂 MCP 协议，不需要懂高德 API
    #   4. 这就像 USB 接口：设备厂商实现 USB 协议 → 所有电脑都能识别
    #   5. 未来趋势：每个有 API 的服务都会提供 MCP Server


# ============================================================
# 7. langchain_mcp_adapters 接入高德 MCP（代码级详解）
#
#    展示 Python 代码中如何用 MultiServerMCPClient 创建
#    真实的 MCP 客户端，并把 MCP 工具转为 LangChain Tool
# ============================================================

def demo_langchain_mcp_client():
    """
    详解 langchain_mcp_adapters 的三种连接高德 MCP 的写法。
    因为实际连接需要高德 API Key 和网络访问，
    这里分两部分：① 代码结构讲解（纯展示）② 实际可运行的模拟。

    langchain_mcp_adapters 核心 API：
    ┌─────────────────────────────────────────────────────────┐
    │ MultiServerMCPClient    连接多个 MCP Server 的客户端     │
    │   .get_tools()          获取所有 Server 的 LangChain 工具│
    │   .session("name")      获取指定 Server 的 ClientSession│
    │                                                         │
    │ load_mcp_tools(session) 从单个 Session 加载工具          │
    └─────────────────────────────────────────────────────────┘
    """
    print("=== 7. langchain_mcp_adapters 接入高德 MCP ===\n")

    # ---- 写法一：SSE 连接（直连高德云端）----
    print("写法一：SSE 连接")
    print("-" * 50)
    sse_code = '''
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

# 1. 创建 MCP 客户端（SSE 传输）— v0.1.0+ 不再用 async with
client = MultiServerMCPClient({
    "amap": {
        "url": "https://mcp.amap.com/sse?key=你的API_KEY",
        "transport": "sse",
    }
})
# 2. 获取 LangChain 工具（自动从 MCP Server 发现）
tools = await client.get_tools()
# tools 就是标准的 LangChain Tool 列表！

# 3. 创建 Agent
agent = create_react_agent(llm, tools)

# 4. 使用
result = await agent.ainvoke({
    "messages": [{"role": "user", "content": "北京天气怎么样？"}]
})
'''
    print(sse_code)
    print("  要点：url 以 /sse 结尾，transport='sse'\n")
    # 预期输出 ↓
    # （展示上面的代码块）

    # ---- 写法二：Streamable HTTP 连接 ----
    print("写法二：Streamable HTTP 连接（推荐）")
    print("-" * 50)
    http_code = '''
client = MultiServerMCPClient({
    "amap": {
        "url": "https://mcp.amap.com/mcp?key=你的API_KEY",
        "transport": "http",       # 注意：是 "http" 不是 "streamable_http"
    }
})
tools = await client.get_tools()   # 同样拿到 LangChain 工具
agent = create_react_agent(llm, tools)
result = await agent.ainvoke(...)
'''
    print(http_code)
    print("  要点：url 以 /mcp 结尾，transport='http'\n")

    # ---- 写法三：Node.js stdio 连接 ----
    print("写法三：Node.js stdio 连接")
    print("-" * 50)
    stdio_code = '''
client = MultiServerMCPClient({
    "amap": {
        "command": "npx",
        "args": ["-y", "@amap/amap-maps-mcp-server"],
        "env": {"AMAP_MAPS_API_KEY": "你的API_KEY"},
        "transport": "stdio",
    }
})
tools = await client.get_tools()   # npx 启动本地 Node 进程后获取工具
agent = create_react_agent(llm, tools)
result = await agent.ainvoke(...)
'''
    print(stdio_code)
    print("  要点：需要 Node.js >= v22.14.0，command='npx'\n")

    # ---- 三种写法对比表 ----
    print("三种写法对比：")
    print("=" * 65)
    comparisons = [
        ("参数", "SSE", "Streamable HTTP", "stdio"),
        ("transport", '"sse"', '"http"', '"stdio"'),
        ("url/command", "/sse?key=xxx", "/mcp?key=xxx", 'npx + args'),
        ("需要 Node.js", "否", "否", "是 (>=v22.14.0)"),
        ("网络要求", "需要", "需要", "首次需要(npx下载)"),
        ("推荐场景", "兼容旧版", "推荐新项目", "需要本地调试"),
    ]
    for row in comparisons:
        print(f"  {row[0]:<14} {row[1]:<18} {row[2]:<18} {row[3]}")
    print()
    # 预期输出 ↓
    # 三种写法对比：
    # ═════════════════════════════════════════════════════════════════
    #   参数             SSE                Streamable HTTP    stdio
    #   transport        "sse"              "http"             "stdio"
    #   url/command      /sse?key=xxx       /mcp?key=xxx       npx + args
    #   ...


# ============================================================
# 8. 完整可运行示例：模拟 langchain_mcp_adapters 工作流
#
#    用 Mock Server 模拟高德 MCP，展示 tools → Agent 全流程
# ============================================================

def demo_mcp_adapter_workflow():
    """
    用本地 Mock MCP Server + langchain_mcp_adapters 的 load_mcp_tools
    展示"MCP 工具 → LangChain 工具 → Agent 调用"的完整链路。

    由于连接真实高德 MCP 需要 API Key + 网络，这里用 FastMCP
    在本地启动一个模拟 Server，流程和真实接入完全一致。
    """
    import asyncio
    from mcp.server.fastmcp import FastMCP
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client, StdioServerParameters
    from langchain_mcp_adapters.tools import load_mcp_tools

    print("=== 8. MCP Adapter 完整工作流（本地模拟）===\n")

    # ---- 模拟的"高德 MCP Server"源码 ----
    # 实际场景中这是高德提供的远程服务，这里本地模拟
    mock_server_code = '''
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("amap-mock")

@mcp.tool()
def maps_weather(city: str) -> str:
    """查询城市天气（模拟数据）"""
    weather_data = {
        "北京": "晴，26°C，湿度45%，南风3级",
        "上海": "多云，22°C，湿度68%，东风2级",
        "杭州": "阴，20°C，湿度75%，北风1级",
    }
    return weather_data.get(city, f"{city}: 暂无数据")

@mcp.tool()
def maps_geo(address: str) -> str:
    """地址转经纬度（模拟数据）"""
    geo_data = {
        "天安门": "116.397428,39.90923",
        "西湖": "120.148732,30.242488",
        "故宫": "116.403414,39.924091",
    }
    coord = geo_data.get(address, "未找到")
    return f"{address} -> {coord}"

@mcp.tool()
def maps_direction_walking(origin: str, destination: str) -> str:
    """步行路径规划（模拟数据）"""
    return f"从 {origin} 步行到 {destination}：约920米，预计13分钟"

if __name__ == "__main__":
    mcp.run(transport="stdio")
'''

    import tempfile, os
    server_file = os.path.join(tempfile.gettempdir(), "_amap_mock_server.py")
    with open(server_file, "w") as f:
        f.write(mock_server_code)

    async def run_demo():
        print("[Step 1] 启动本地模拟 MCP Server（stdio 传输）")
        print(f"  Server 文件: {server_file}")

        import sys
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[server_file],
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                # Step 2: 初始化连接
                print("\n[Step 2] 初始化 MCP 连接")
                await session.initialize()
                print("  ✅ 连接成功")

                # Step 3: 加载工具（MCP Tool → LangChain Tool）
                print("\n[Step 3] load_mcp_tools() — MCP 工具转 LangChain 工具")
                tools = await load_mcp_tools(session)
                print(f"  发现 {len(tools)} 个工具:")
                for tool in tools:
                    print(f"    - {tool.name}: {tool.description[:50]}")
                # 预期输出 ↓
                # [Step 3] load_mcp_tools() — MCP 工具转 LangChain 工具
                #   发现 3 个工具:
                #     - maps_weather: 查询城市天气（模拟数据）
                #     - maps_geo: 地址转经纬度（模拟数据）
                #     - maps_direction_walking: 步行路径规划（模拟数据）

                # Step 4: 直接调用工具（验证可用）
                print("\n[Step 4] 直接调用 LangChain 工具（tool.ainvoke）")
                weather_result = await tools[0].ainvoke({"city": "北京"})
                print(f"  maps_weather('北京') → {weather_result}")
                # 预期输出 ↓
                #   maps_weather('北京') → 晴，26°C，湿度45%，南风3级

                geo_result = await tools[1].ainvoke({"address": "天安门"})
                print(f"  maps_geo('天安门') → {geo_result}")
                # 预期输出 ↓
                #   maps_geo('天安门') → 天安门 -> 116.397428,39.90923

                # Step 5: 绑定工具到 LLM（展示 Agent 集成方式）
                # bind_tools 需要 LLM 支持 tool_calling（如 ChatOpenAI）
                # Gateway LLM 不支持 bind_tools，这里用 deepseek/bailian
                print("\n[Step 5] 绑定工具到 LLM（bind_tools）")
                try:
                    from config import get_bailian_llm
                    tool_llm = get_bailian_llm()
                    llm_with_tools = tool_llm.bind_tools(tools)
                    print(f"  ✅ LLM 已绑定 {len(tools)} 个 MCP 工具")

                    # Step 6: 让 LLM 分析问题并选择工具
                    print("\n[Step 6] LLM 分析问题，选择工具")
                    from langchain_core.messages import HumanMessage
                    response = await llm_with_tools.ainvoke([
                        HumanMessage(content="北京今天天气怎么样？")
                    ])

                    if response.tool_calls:
                        for tc in response.tool_calls:
                            print(f"  LLM 选择: {tc['name']}({tc['args']})")
                            for tool in tools:
                                if tool.name == tc["name"]:
                                    result = await tool.ainvoke(tc["args"])
                                    print(f"  工具返回: {result}")
                    else:
                        print(f"  LLM 直接回答: {response.content[:100]}")
                except Exception as e:
                    err_msg = str(e)[:80]
                    print(f"  ⚠️ LLM 调用失败: {err_msg}")
                    print("  原因：需要可用的 ChatOpenAI（DeepSeek/百炼）且余额充足")
                    print("  核心已演示完毕：MCP Tool → LangChain Tool → ainvoke 调用 ✅")
                # 预期输出（大模型生成，每次不同）↓
                # [Step 5] 绑定工具到 LLM（bind_tools）
                #   ✅ LLM 已绑定 3 个 MCP 工具
                # [Step 6] LLM 分析问题，选择工具
                #   LLM 选择: maps_weather({'city': '北京'})
                #   工具返回: 晴，26°C，湿度45%，南风3级

    asyncio.run(run_demo())

    print("\n" + "=" * 60)
    print("关键总结：")
    print("  ① load_mcp_tools() 把 MCP 工具自动转为 LangChain Tool")
    print("  ② 转换后的 Tool 可以 .ainvoke() 直接调用")
    print("  ③ 也可以 llm.bind_tools(tools) 让 LLM 自动决策调用")
    print("  ④ 还可以 create_react_agent(llm, tools) 创建完整 Agent")
    print("  ⑤ 换成真实高德 MCP？只需改 transport 和 url，代码不变！")


# ============================================================
# 9. MultiServerMCPClient 多 Server 接入演示
#
#    展示同时接入多个 MCP Server 的配置和用法
# ============================================================

def demo_multi_server_client():
    """
    展示 MultiServerMCPClient 同时接入多个 MCP Server。
    实际场景：一个 Agent 同时用高德（地图）+ 天气 + 数据库等多个 MCP 服务。
    """
    print("=== 9. MultiServerMCPClient 多 Server 接入 ===\n")

    print("场景：AI 助手同时接入 高德地图 + 数据库 + 搜索 三个 MCP Server\n")

    multi_config = {
        "amap": {
            "url": "https://mcp.amap.com/sse?key=AMAP_KEY",
            "transport": "sse",
        },
        "database": {
            "command": "python",
            "args": ["db_mcp_server.py"],
            "transport": "stdio",
        },
        "search": {
            "url": "http://search-mcp.company.com/mcp",
            "transport": "http",
        },
    }

    print("配置:")
    print(json.dumps(multi_config, indent=2, ensure_ascii=False))

    print("""
使用代码（v0.1.0+ 新 API，不再用 async with）:

  client = MultiServerMCPClient(config)
  tools = await client.get_tools()
  # tools 包含了三个 Server 的所有工具！
  # 例如: [maps_weather, maps_geo, ..., db_query, ..., web_search, ...]

  agent = create_react_agent(llm, tools)

  # Agent 自动从所有工具中选择
  result = await agent.ainvoke({
      "messages": [{"role": "user",
                    "content": "查一下北京天气，然后搜索附近的火锅店，"
                               "并从数据库查询优惠券"}]
  })
  # Agent 会自动:
  #   1. 调用 amap 的 maps_weather → 查北京天气
  #   2. 调用 amap 的 maps_around_search → 搜火锅店
  #   3. 调用 database 的 db_query → 查优惠券
  #   4. 综合结果生成回答
""")

    print("关键洞察：")
    print("  ① 一个 Agent 可以同时使用多个 MCP Server 的工具")
    print("  ② 每个 Server 用不同的 transport（混搭）")
    print("  ③ LLM 看到的是扁平的工具列表，不关心工具来自哪个 Server")
    print("  ④ 这就是 MCP 生态的威力：像插 USB 一样插入新能力")
    # 预期输出 ↓
    # （展示上面的配置和代码块）


# ============================================================
# 10. 完整 Agent 实战：MCP 工具 + LLM = 出行助手
#
#     用 FastMCP 模拟高德 MCP Server，
#     用 LangChain Agent 自动调用工具，
#     实现一个具备位置感知能力的智能出行助手。
# ============================================================

def demo_amap_agent():
    """
    完整实战：创建一个具备高德地图能力的 AI 出行助手。

    架构：
      用户提问 → Agent（LLM + MCP 工具）→ 自动调高德 MCP → 返回结果

    本 demo 用 FastMCP 在本地模拟高德 MCP Server（数据为模拟数据），
    展示 Agent 如何自动：
      ① 理解用户意图
      ② 选择合适的地图工具
      ③ 多次工具调用（地理编码→路线规划→天气查询）
      ④ 综合结果生成自然语言回答
    """
    import asyncio
    import sys
    import tempfile
    import os
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client, StdioServerParameters
    from langchain_mcp_adapters.tools import load_mcp_tools
    from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

    print("=== 10. Agent 实战：MCP 驱动的出行助手 ===\n")

    # ---- 模拟高德 MCP Server（含丰富的模拟数据）----
    server_code = '''
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("amap-travel-assistant")

MOCK_GEO = {
    "天安门": {"location": "116.397428,39.90923", "city": "北京市", "district": "东城区"},
    "故宫": {"location": "116.403414,39.924091", "city": "北京市", "district": "东城区"},
    "西湖": {"location": "120.148732,30.242488", "city": "杭州市", "district": "西湖区"},
    "外滩": {"location": "121.490317,31.236305", "city": "上海市", "district": "黄浦区"},
    "中关村": {"location": "116.310905,39.992806", "city": "北京市", "district": "海淀区"},
    "首都机场": {"location": "116.602544,40.080111", "city": "北京市", "district": "顺义区"},
    "杭州东站": {"location": "120.213116,30.290998", "city": "杭州市", "district": "上城区"},
    "南京路步行街": {"location": "121.474182,31.233462", "city": "上海市", "district": "黄浦区"},
}

@mcp.tool()
def maps_geo(address: str, city: str = "") -> str:
    """将地址转换为经纬度坐标。输入详细地址或地标名称，返回经纬度、城市、区县信息。"""
    for name, data in MOCK_GEO.items():
        if name in address:
            return json.dumps(data, ensure_ascii=False)
    return json.dumps({"error": f"未找到地址: {address}", "location": "0,0"}, ensure_ascii=False)

@mcp.tool()
def maps_weather(city: str) -> str:
    """查询城市实时天气。输入城市名称，返回天气、温度、湿度、风力等信息。"""
    weather_db = {
        "北京": {"city": "北京", "weather": "晴", "temperature": "26°C", "humidity": "45%", "wind": "南风3级", "tip": "适合出行"},
        "上海": {"city": "上海", "weather": "多云", "temperature": "22°C", "humidity": "68%", "wind": "东风2级", "tip": "适合出行"},
        "杭州": {"city": "杭州", "weather": "小雨", "temperature": "18°C", "humidity": "82%", "wind": "北风1级", "tip": "建议带伞"},
    }
    for key, data in weather_db.items():
        if key in city:
            return json.dumps(data, ensure_ascii=False)
    return json.dumps({"city": city, "weather": "暂无数据"}, ensure_ascii=False)

@mcp.tool()
def maps_direction_driving(origin: str, destination: str) -> str:
    """驾车路径规划。输入起点和终点的经纬度坐标(格式:经度,纬度)，返回驾车路线、距离、预计时间。"""
    routes = {
        ("116.310905,39.992806", "116.602544,40.080111"): {
            "distance": "35.2km", "duration": "约45分钟",
            "route": "中关村 → 北五环 → 京承高速 → 机场高速 → 首都机场",
            "tolls": "约15元",
        },
        ("116.397428,39.90923", "116.403414,39.924091"): {
            "distance": "1.8km", "duration": "约8分钟",
            "route": "天安门 → 南池子大街 → 东华门大街 → 故宫",
            "tolls": "无",
        },
    }
    key = (origin.strip(), destination.strip())
    if key in routes:
        return json.dumps(routes[key], ensure_ascii=False)
    return json.dumps({
        "distance": "未知", "duration": "未知",
        "route": f"从 {origin} 到 {destination}",
        "note": "模拟数据中未找到此路线"
    }, ensure_ascii=False)

@mcp.tool()
def maps_around_search(location: str, keywords: str, radius: int = 1000) -> str:
    """周边搜索。输入中心点经纬度和关键词，搜索附近的餐厅、酒店、景点等。"""
    poi_db = {
        "餐厅": [
            {"name": "全聚德烤鸭店", "distance": "350m", "rating": "4.6", "price": "人均¥180"},
            {"name": "老北京炸酱面", "distance": "520m", "rating": "4.3", "price": "人均¥45"},
            {"name": "海底捞火锅", "distance": "800m", "rating": "4.5", "price": "人均¥120"},
        ],
        "酒店": [
            {"name": "北京饭店", "distance": "200m", "rating": "4.8", "price": "¥680/晚"},
            {"name": "如家快捷酒店", "distance": "450m", "rating": "4.1", "price": "¥258/晚"},
        ],
        "咖啡": [
            {"name": "星巴克(天安门店)", "distance": "300m", "rating": "4.2", "price": "人均¥40"},
            {"name": "瑞幸咖啡", "distance": "150m", "rating": "4.0", "price": "人均¥20"},
        ],
    }
    for key, pois in poi_db.items():
        if key in keywords:
            return json.dumps({"keyword": keywords, "count": len(pois), "pois": pois}, ensure_ascii=False)
    return json.dumps({"keyword": keywords, "count": 0, "pois": []}, ensure_ascii=False)

if __name__ == "__main__":
    mcp.run(transport="stdio")
'''

    server_file = os.path.join(tempfile.gettempdir(), "_amap_agent_server.py")
    with open(server_file, "w") as f:
        f.write(server_code)

    async def run_agent_demo():
        server_params = StdioServerParameters(command=sys.executable, args=[server_file])

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)

                print(f"Agent 已装备 {len(tools)} 个高德 MCP 工具:")
                for t in tools:
                    print(f"  🔧 {t.name}: {t.description[:40]}...")
                print()

                # Agent 手动循环：LLM 决策 → 工具执行 → LLM 总结
                # （不依赖 bind_tools，兼容所有 LLM）
                tool_map = {t.name: t for t in tools}
                tool_descriptions = "\n".join(
                    f"- {t.name}({', '.join(t.args.keys())}): {t.description}"
                    for t in tools
                )

                test_queries = [
                    "查一下天安门和故宫的坐标，然后规划从天安门开车去故宫的路线，再看看北京天气",
                    "天安门附近有什么好吃的餐厅？推荐几个",
                ]

                for query in test_queries:
                    print("=" * 60)
                    print(f"用户: {query}")
                    print("-" * 60)

                    # ① LLM 决策：选择工具
                    decision_prompt = ChatPromptTemplate.from_messages([
                        ("system",
                         "你是出行助手，有以下地图工具可用:\n"
                         f"{tool_descriptions}\n\n"
                         "分析用户需求，列出需要按顺序调用的工具。\n"
                         "严格按以下 JSON 格式返回（不要有其他内容）:\n"
                         '[{{"tool": "工具名", "args": {{参数}}}}]'),
                        ("human", "{query}"),
                    ])
                    chain = decision_prompt | llm | StrOutputParser()
                    raw_decision = chain.invoke({"query": query})

                    # 解析 LLM 的工具选择
                    try:
                        clean = raw_decision.strip()
                        if clean.startswith("```"):
                            clean = clean.split("\n", 1)[1].rsplit("```", 1)[0]
                        calls = json.loads(clean)
                    except (json.JSONDecodeError, IndexError):
                        print(f"  LLM 决策（原始）: {raw_decision[:200]}")
                        calls = []

                    if calls:
                        print(f"  Agent 决策: 需要调用 {len(calls)} 个工具")
                        for c in calls:
                            print(f"    → {c['tool']}({c.get('args', {})})")

                    # ② 执行工具调用
                    all_results = []
                    print()
                    for c in calls:
                        tool_name = c.get("tool", "")
                        args = c.get("args", {})
                        if tool_name in tool_map:
                            result = await tool_map[tool_name].ainvoke(args)
                            result_text = result[0]["text"] if isinstance(result, list) else str(result)
                            all_results.append(f"[{tool_name}] {result_text}")
                            print(f"  工具 {tool_name} → {result_text[:80]}")

                    # ③ LLM 综合结果生成回答
                    if all_results:
                        summary_prompt = ChatPromptTemplate.from_messages([
                            ("system",
                             "你是出行助手，根据工具返回的数据，用友好的自然语言回答用户。"
                             "突出关键信息（距离、时间、天气、推荐）。"),
                            ("human",
                             "用户问: {query}\n\n工具返回:\n{results}\n\n请综合回答:"),
                        ])
                        summary_chain = summary_prompt | llm | StrOutputParser()
                        final_answer = summary_chain.invoke({
                            "query": query,
                            "results": "\n".join(all_results),
                        })
                        print(f"\n  Agent 回答:\n  {final_answer}")
                    print()
                    # 预期输出（大模型生成，每次不同）↓
                    # ════════════════════════════════════════════════════════════
                    # 用户: 我在中关村，要开车去首都机场，帮我规划路线，顺便看看北京天气
                    # ────────────────────────────────────────────────────────────
                    #   Agent 决策: 需要调用 3 个工具
                    #     → maps_geo({'address': '中关村'})
                    #     → maps_geo({'address': '首都机场'})
                    #     → maps_direction_driving({'origin': '...', 'destination': '...'})
                    #     → maps_weather({'city': '北京'})
                    #
                    #   工具 maps_geo → {"location": "116.310905,39.992806", ...}
                    #   工具 maps_direction_driving → {"distance": "35.2km", "duration": "约45分钟", ...}
                    #   工具 maps_weather → {"weather": "晴", "temperature": "26°C", ...}
                    #
                    #   Agent 回答:
                    #   从中关村开车到首都机场约35.2公里，预计45分钟。
                    #   路线: 中关村→北五环→京承高速→机场高速，过路费约15元。
                    #   北京今天晴天，26°C，南风3级，适合出行！

    asyncio.run(run_agent_demo())


# ============================================================
# 11. 连接真实高德 MCP Server（需要 API Key）
#
#     使用 langchain_mcp_adapters 通过 SSE 连接高德云端 MCP，
#     获取真实工具列表并执行真实查询。
# ============================================================

def demo_real_amap_mcp():
    """
    连接真实的高德 MCP Server。
    需要在 .env 中配置 AMAP_API_KEY。

    申请地址: https://lbs.amap.com/api/mcp-server/create-project-and-key

    关于异步：
      MCP 协议本身是异步的（JSON-RPC over SSE/HTTP）。
      langchain_mcp_adapters 的所有核心 API 都是 async：
        - client = MultiServerMCPClient(...)       → 创建客户端（v0.1.0+ 不再用 async with）
        - tools = await client.get_tools()         → 异步获取工具
        - result = await tool.ainvoke(...)          → 异步调用工具
        - agent.ainvoke(...) / agent.astream(...)   → 异步执行 Agent

      所以必须在 async 函数中使用，用 asyncio.run() 启动。
    """
    import asyncio
    from config import AMAP_API_KEY
    from langchain_mcp_adapters.client import MultiServerMCPClient

    print("=== 11. 连接真实高德 MCP Server ===\n")

    if not AMAP_API_KEY or AMAP_API_KEY == "your_amap_key_here":
        print("⚠️  未配置 AMAP_API_KEY，无法连接真实高德 MCP")
        print("请在 .env 中添加:")
        print("  AMAP_API_KEY=你在高德开放平台申请的Key")
        print()
        print("申请步骤:")
        print("  1. 访问 https://lbs.amap.com/api/mcp-server/create-project-and-key")
        print("  2. 注册/登录高德开放平台")
        print("  3. 创建应用 → 获取 Key")
        print("  4. 将 Key 写入 .env 文件")
        print()
        print("配置后取消注释 demo_real_amap_mcp() 即可运行")
        return

    async def run():
        amap_url = f"https://mcp.amap.com/sse?key={AMAP_API_KEY}"
        print(f"连接: {amap_url[:50]}...\n")

        # ---- 方式一：SSE 连接（v0.1.0+ 不再用 async with）----
        client = MultiServerMCPClient({
            "amap": {
                "url": amap_url,
                "transport": "sse",
            }
        })
        # ① 获取工具列表（tools/list）
        tools = await client.get_tools()
        print(f"✅ 成功连接高德 MCP，发现 {len(tools)} 个工具:\n")
        for t in tools:
            print(f"  [{t.name}]")
            print(f"    描述: {t.description[:60]}...")
            print(f"    参数: {list(t.args.keys())}")
            print()
        # 预期输出 ↓
        # ✅ 成功连接高德 MCP，发现 12+ 个工具:
        #   [maps_geo]
        #     描述: 将详细的结构化地址转换为经纬度坐标...
        #     参数: ['address', 'city']
        #   [maps_weather]
        #     描述: 查询目标城市/区域的天气情况...
        #     参数: ['city']
        #   ...

        # ② 直接调用工具（tools/call）
        print("=" * 50)
        print("直接调用高德 MCP 工具:\n")

        tool_map = {t.name: t for t in tools}

        # 天气查询
        if "maps_weather" in tool_map:
            weather = await tool_map["maps_weather"].ainvoke({"city": "北京"})
            print(f"  maps_weather('北京'):")
            print(f"  → {weather}\n")
        # 预期输出 ↓
        # maps_weather('北京'):
        # → {"city": "北京", "weather": "晴", "temperature": "26", ...}

        # 地理编码
        if "maps_geo" in tool_map:
            geo = await tool_map["maps_geo"].ainvoke({"address": "杭州西湖"})
            print(f"  maps_geo('杭州西湖'):")
            print(f"  → {geo}\n")
        # 预期输出 ↓
        # maps_geo('杭州西湖'):
        # → {"location": "120.148732,30.242488", ...}

        # ③ 用 LLM + 工具构建 Agent
        print("=" * 50)
        print("创建 Agent（LLM + 高德 MCP 工具）:\n")

        tool_descriptions = "\n".join(
            f"- {t.name}({', '.join(t.args.keys())}): {t.description[:50]}"
            for t in tools
        )

        query = "杭州今天天气怎么样？适合去西湖玩吗？"
        print(f"  用户: {query}")

        decision_prompt = ChatPromptTemplate.from_messages([
            ("system",
             f"你是出行助手，有以下工具:\n{tool_descriptions}\n\n"
             "分析需求，返回 JSON 数组: "
             '[{{"tool": "工具名", "args": {{参数}}}}]'),
            ("human", "{query}"),
        ])
        chain = decision_prompt | llm | StrOutputParser()
        raw = chain.invoke({"query": query})

        try:
            clean = raw.strip()
            if clean.startswith("```"):
                clean = clean.split("\n", 1)[1].rsplit("```", 1)[0]
            calls = json.loads(clean)
        except Exception:
            print(f"  LLM 原始输出: {raw[:200]}")
            calls = []

        results = []
        for c in calls:
            name = c.get("tool", "")
            args = c.get("args", {})
            if name in tool_map:
                r = await tool_map[name].ainvoke(args)
                r_text = r[0]["text"] if isinstance(r, list) else str(r)
                results.append(f"[{name}] {r_text}")
                print(f"  调用 {name} → {r_text[:80]}")

        if results:
            summary_chain = (
                ChatPromptTemplate.from_messages([
                    ("system", "根据工具返回的数据，用友好的自然语言回答用户。"),
                    ("human", "问: {q}\n数据:\n{r}\n回答:"),
                ]) | llm | StrOutputParser()
            )
            answer = summary_chain.invoke({"q": query, "r": "\n".join(results)})
            print(f"\n  Agent: {answer}")
        # 预期输出（大模型生成，每次不同）↓
        # 用户: 杭州今天天气怎么样？适合去西湖玩吗？
        #   调用 maps_weather → {"city": "杭州", "weather": "晴", ...}
        #   Agent: 杭州今天天气晴朗，气温25°C，非常适合去西湖游玩...

    asyncio.run(run())


if __name__ == "__main__":
    demo_amap_tool_schemas()
    # demo_amap_call_flow()
    # demo_integration_methods()
    # demo_jsonrpc_session()
    # demo_llm_tool_selection()
    # demo_value_comparison()
    # demo_langchain_mcp_client()
    # demo_mcp_adapter_workflow()
    # demo_multi_server_client()
    # demo_amap_agent()
    # demo_real_amap_mcp()       # 需要 AMAP_API_KEY
