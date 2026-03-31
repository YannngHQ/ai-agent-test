"""
6-4 基于高德 MCP 的复杂路径规划 + 可视化
==========================================

承接 03_amap_mcp：03 讲了接入原理和基础 Agent。
本文件实现一个完整的多站点路径规划系统，并生成可视化 HTML 地图。


场景：用户要从家出发，经过多个目的地，最后返回
═══════════════════════════════════════════════════════════════════════
  用户: "我在中关村，想先去故宫，再去天安门，最后到王府井吃饭，
         帮我规划全程路线，标注每段距离和时间"

  Agent 执行步骤:
    ① maps_geo(中关村)     → 获取起点坐标
    ② maps_geo(故宫)       → 获取途经点1坐标
    ③ maps_geo(天安门)     → 获取途经点2坐标
    ④ maps_geo(王府井)     → 获取终点坐标
    ⑤ maps_direction(中关村→故宫)     → 第一段路线
    ⑥ maps_direction(故宫→天安门)     → 第二段路线
    ⑦ maps_direction(天安门→王府井)   → 第三段路线
    ⑧ maps_weather(北京)              → 天气信息
    ⑨ maps_around_search(王府井, 餐厅) → 目的地周边搜索
    ⑩ 生成 HTML 可视化地图

  输出：
    - 控制台打印详细路线
    - 生成 route_map.html 可视化地图文件
═══════════════════════════════════════════════════════════════════════


技术要点
═══════════════════════════════════════════════════════════════════════
  1. 多站点路径规划：拆分成 N-1 段，逐段调 maps_direction
  2. 坐标串联：前一段的终点 = 后一段的起点
  3. HTML 可视化：用高德 JS API 绘制路线 + 标记点
  4. Agent 编排：LLM 决策 + 工具调用 + 结果汇总
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/04_amap_route_visualization_test.py
"""

import asyncio
import json
import os
import sys
import tempfile

from config import get_gateway_llm
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from langchain_mcp_adapters.tools import load_mcp_tools

llm = get_gateway_llm()


# ============================================================
# 模拟高德 MCP Server（含丰富路径数据）
# ============================================================

MOCK_SERVER_CODE = '''
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("amap-route-planner")

GEO_DB = {
    "中关村": {"location": "116.310905,39.992806", "city": "北京市", "district": "海淀区", "name": "中关村"},
    "故宫": {"location": "116.403414,39.924091", "city": "北京市", "district": "东城区", "name": "故宫博物院"},
    "天安门": {"location": "116.397428,39.90923", "city": "北京市", "district": "东城区", "name": "天安门广场"},
    "王府井": {"location": "116.417876,39.915559", "city": "北京市", "district": "东城区", "name": "王府井大街"},
    "颐和园": {"location": "116.275513,39.999072", "city": "北京市", "district": "海淀区", "name": "颐和园"},
    "鸟巢": {"location": "116.396575,39.993175", "city": "北京市", "district": "朝阳区", "name": "国家体育场（鸟巢）"},
    "三里屯": {"location": "116.454901,39.937348", "city": "北京市", "district": "朝阳区", "name": "三里屯"},
    "西单": {"location": "116.373234,39.913904", "city": "北京市", "district": "西城区", "name": "西单商业区"},
    "南锣鼓巷": {"location": "116.402785,39.937147", "city": "北京市", "district": "东城区", "name": "南锣鼓巷"},
}

ROUTE_DB = {
    ("116.310905,39.992806", "116.403414,39.924091"): {
        "distance": "12.8km", "duration": "32分钟", "tolls": "无",
        "route": "中关村 → 北四环 → 安定门外大街 → 地安门 → 故宫",
        "steps": [
            {"road": "中关村大街", "distance": "2.1km", "instruction": "沿中关村大街向南行驶"},
            {"road": "北四环", "distance": "5.2km", "instruction": "上北四环向东行驶"},
            {"road": "安定门外大街", "distance": "3.5km", "instruction": "沿安定门外大街向南"},
            {"road": "地安门内大街", "distance": "2.0km", "instruction": "到达故宫北门"},
        ],
    },
    ("116.403414,39.924091", "116.397428,39.90923"): {
        "distance": "1.8km", "duration": "8分钟", "tolls": "无",
        "route": "故宫 → 南池子大街 → 天安门",
        "steps": [
            {"road": "故宫午门", "distance": "0.5km", "instruction": "从故宫南门（午门）出来"},
            {"road": "南池子大街", "distance": "0.8km", "instruction": "沿南池子大街向南"},
            {"road": "长安街", "distance": "0.5km", "instruction": "到达天安门广场"},
        ],
    },
    ("116.397428,39.90923", "116.417876,39.915559"): {
        "distance": "2.3km", "duration": "10分钟", "tolls": "无",
        "route": "天安门 → 东长安街 → 王府井",
        "steps": [
            {"road": "东长安街", "distance": "1.5km", "instruction": "沿东长安街向东行驶"},
            {"road": "王府井大街", "distance": "0.8km", "instruction": "右转进入王府井大街"},
        ],
    },
    ("116.310905,39.992806", "116.275513,39.999072"): {
        "distance": "5.6km", "duration": "18分钟", "tolls": "无",
        "route": "中关村 → 颐和园路 → 颐和园",
        "steps": [
            {"road": "中关村北大街", "distance": "1.2km", "instruction": "向北行驶"},
            {"road": "颐和园路", "distance": "4.4km", "instruction": "沿颐和园路向西"},
        ],
    },
}

@mcp.tool()
def maps_geo(address: str, city: str = "") -> str:
    """将地址/地标名称转换为经纬度坐标。返回经纬度、城市、区县。"""
    for name, data in GEO_DB.items():
        if name in address:
            return json.dumps(data, ensure_ascii=False)
    return json.dumps({"error": f"未找到: {address}", "location": "0,0"}, ensure_ascii=False)

@mcp.tool()
def maps_direction_driving(origin: str, destination: str) -> str:
    """驾车路径规划。输入起终点经纬度(经度,纬度)，返回路线、距离、时间、途经道路。"""
    key = (origin.strip(), destination.strip())
    if key in ROUTE_DB:
        return json.dumps(ROUTE_DB[key], ensure_ascii=False)
    return json.dumps({
        "distance": "约5km", "duration": "约15分钟",
        "route": f"{origin} → {destination}", "tolls": "未知",
        "steps": [{"road": "规划路线", "distance": "5km", "instruction": "按导航行驶"}],
    }, ensure_ascii=False)

@mcp.tool()
def maps_weather(city: str) -> str:
    """查询城市天气。返回天气状况、温度、湿度、风力、出行建议。"""
    db = {
        "北京": {"city": "北京", "weather": "晴", "temperature": "26°C",
                 "humidity": "45%", "wind": "南风3级", "tip": "适合出行，注意防晒"},
        "上海": {"city": "上海", "weather": "多云转晴", "temperature": "24°C",
                 "humidity": "60%", "wind": "东风2级", "tip": "适合出行"},
        "杭州": {"city": "杭州", "weather": "小雨", "temperature": "18°C",
                 "humidity": "82%", "wind": "北风1级", "tip": "建议带伞"},
    }
    for k, v in db.items():
        if k in city:
            return json.dumps(v, ensure_ascii=False)
    return json.dumps({"city": city, "weather": "暂无数据"}, ensure_ascii=False)

@mcp.tool()
def maps_around_search(location: str, keywords: str, radius: int = 1000) -> str:
    """周边 POI 搜索。输入中心点经纬度和关键词，返回附近的餐厅/酒店/景点等。"""
    pois = {
        "餐厅": [
            {"name": "全聚德烤鸭店(王府井店)", "distance": "150m", "rating": "4.6", "price": "人均¥180", "type": "北京菜"},
            {"name": "东来顺饭庄", "distance": "300m", "rating": "4.5", "price": "人均¥150", "type": "涮羊肉"},
            {"name": "四季民福烤鸭店", "distance": "450m", "rating": "4.7", "price": "人均¥160", "type": "北京菜"},
            {"name": "海底捞火锅", "distance": "600m", "rating": "4.5", "price": "人均¥120", "type": "火锅"},
        ],
        "咖啡": [
            {"name": "星巴克臻选(王府井旗舰店)", "distance": "100m", "rating": "4.3", "price": "人均¥45"},
            {"name": "Manner Coffee", "distance": "250m", "rating": "4.4", "price": "人均¥20"},
        ],
    }
    for k, v in pois.items():
        if k in keywords:
            return json.dumps({"keyword": keywords, "count": len(v), "pois": v}, ensure_ascii=False)
    return json.dumps({"keyword": keywords, "count": 0, "pois": []}, ensure_ascii=False)

if __name__ == "__main__":
    mcp.run(transport="stdio")
'''


# ============================================================
# 1. 多站点路径规划 Agent
# ============================================================

def demo_multi_stop_route():
    """
    多站点路径规划：中关村 → 故宫 → 天安门 → 王府井。
    Agent 自动拆分成多段，逐段规划，汇总全程信息。
    """
    print("=== 1. 多站点路径规划 ===\n")

    server_file = os.path.join(tempfile.gettempdir(), "_amap_route_server.py")
    with open(server_file, "w") as f:
        f.write(MOCK_SERVER_CODE)

    async def run():
        server_params = StdioServerParameters(command=sys.executable, args=[server_file])

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                tool_map = {t.name: t for t in tools}

                stops = ["中关村", "故宫", "天安门", "王府井"]
                print(f"规划路线: {' → '.join(stops)}")
                print(f"共 {len(stops)} 站，{len(stops)-1} 段路程\n")

                # ① 地理编码：获取每站坐标
                print("[Step 1] 地理编码")
                coords = {}
                for stop in stops:
                    result = await tool_map["maps_geo"].ainvoke({"address": stop})
                    data = json.loads(result[0]["text"] if isinstance(result, list) else result)
                    coords[stop] = data
                    print(f"  {stop}: {data.get('location', '?')} ({data.get('district', '')})")
                # 预期输出 ↓
                # [Step 1] 地理编码
                #   中关村: 116.310905,39.992806 (海淀区)
                #   故宫: 116.403414,39.924091 (东城区)
                #   天安门: 116.397428,39.90923 (东城区)
                #   王府井: 116.417876,39.915559 (东城区)

                # ② 逐段路径规划
                print(f"\n[Step 2] 逐段路径规划")
                segments = []
                total_distance = 0
                total_duration = 0

                for i in range(len(stops) - 1):
                    origin_name = stops[i]
                    dest_name = stops[i + 1]
                    origin_loc = coords[origin_name]["location"]
                    dest_loc = coords[dest_name]["location"]

                    result = await tool_map["maps_direction_driving"].ainvoke({
                        "origin": origin_loc,
                        "destination": dest_loc,
                    })
                    route_data = json.loads(result[0]["text"] if isinstance(result, list) else result)
                    segments.append({
                        "from": origin_name,
                        "to": dest_name,
                        "origin_loc": origin_loc,
                        "dest_loc": dest_loc,
                        **route_data,
                    })

                    dist = float(route_data["distance"].replace("km", ""))
                    dur = int(route_data["duration"].replace("分钟", ""))
                    total_distance += dist
                    total_duration += dur

                    print(f"\n  第 {i+1} 段: {origin_name} → {dest_name}")
                    print(f"    距离: {route_data['distance']}  |  时间: {route_data['duration']}")
                    print(f"    路线: {route_data['route']}")
                    if "steps" in route_data:
                        for step in route_data["steps"]:
                            print(f"      → {step['instruction']} ({step['distance']})")
                # 预期输出 ↓
                # [Step 2] 逐段路径规划
                #
                #   第 1 段: 中关村 → 故宫
                #     距离: 12.8km  |  时间: 32分钟
                #     路线: 中关村 → 北四环 → 安定门外大街 → 地安门 → 故宫
                #       → 沿中关村大街向南行驶 (2.1km)
                #       → 上北四环向东行驶 (5.2km)
                #       ...
                #
                #   第 2 段: 故宫 → 天安门
                #     距离: 1.8km  |  时间: 8分钟
                #     ...
                #
                #   第 3 段: 天安门 → 王府井
                #     距离: 2.3km  |  时间: 10分钟
                #     ...

                # ③ 查天气
                print(f"\n[Step 3] 天气查询")
                weather_result = await tool_map["maps_weather"].ainvoke({"city": "北京"})
                weather = json.loads(weather_result[0]["text"] if isinstance(weather_result, list) else weather_result)
                print(f"  {weather['city']}: {weather['weather']} {weather['temperature']}，{weather.get('tip', '')}")

                # ④ 终点周边搜索
                print(f"\n[Step 4] 终点周边搜索（{stops[-1]}附近餐厅）")
                search_result = await tool_map["maps_around_search"].ainvoke({
                    "location": coords[stops[-1]]["location"],
                    "keywords": "餐厅",
                })
                search_data = json.loads(search_result[0]["text"] if isinstance(search_result, list) else search_result)
                for poi in search_data.get("pois", [])[:3]:
                    print(f"  {poi['name']} ({poi['distance']}) ⭐{poi['rating']} {poi['price']}")

                # ⑤ 汇总
                print(f"\n{'='*60}")
                print(f"全程汇总:")
                print(f"  路线: {' → '.join(stops)}")
                print(f"  总距离: {total_distance:.1f}km")
                print(f"  总时间: 约{total_duration}分钟")
                print(f"  天气: {weather['weather']} {weather['temperature']}")
                print(f"  共 {len(segments)} 段路程")
                # 预期输出 ↓
                # ════════════════════════════════════════════════════════════
                # 全程汇总:
                #   路线: 中关村 → 故宫 → 天安门 → 王府井
                #   总距离: 16.9km
                #   总时间: 约50分钟
                #   天气: 晴 26°C
                #   共 3 段路程

                return segments, coords, weather

    return asyncio.run(run())


# ============================================================
# 2. 路线可视化：生成 HTML 地图
# ============================================================

def demo_route_visualization():
    """
    在多站点路径规划的基础上，生成一个 HTML 文件展示路线地图。
    使用高德地图 JS API 绘制标记点 + 路线连线。

    生成的 HTML 用浏览器打开即可看到可视化地图。
    注意：地图加载需要高德 JS API Key（免费申请）。
    没有 Key 也能看到路线数据的文字版可视化。
    """
    print("\n=== 2. 路线可视化 ===\n")

    # 从 demo 1 获取规划数据
    result = demo_multi_stop_route()
    if not result:
        print("路径规划失败，跳过可视化")
        return
    segments, coords, weather = result

    print(f"\n[生成可视化 HTML]")

    # 构建站点数据
    markers = []
    for name, data in coords.items():
        lng, lat = data["location"].split(",")
        markers.append({
            "name": name,
            "lng": float(lng),
            "lat": float(lat),
            "district": data.get("district", ""),
        })

    # 构建路线数据
    route_lines = []
    for seg in segments:
        o_lng, o_lat = seg["origin_loc"].split(",")
        d_lng, d_lat = seg["dest_loc"].split(",")
        route_lines.append({
            "from": seg["from"],
            "to": seg["to"],
            "origin": [float(o_lng), float(o_lat)],
            "dest": [float(d_lng), float(d_lat)],
            "distance": seg["distance"],
            "duration": seg["duration"],
        })

    # 生成 HTML
    from config import AMAP_API_KEY
    amap_js_key = AMAP_API_KEY if AMAP_API_KEY and AMAP_API_KEY != "your_amap_key_here" else ""

    markers_json = json.dumps(markers, ensure_ascii=False)
    routes_json = json.dumps(route_lines, ensure_ascii=False)
    weather_json = json.dumps(weather, ensure_ascii=False)
    total_dist = sum(float(s["distance"].replace("km", "").replace("约", "")) for s in segments)
    total_dur = sum(int(s["duration"].replace("分钟", "").replace("约", "")) for s in segments)

    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>路径规划可视化 - 高德 MCP Demo</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f5f7fa; }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white; padding: 24px 32px;
        }}
        .header h1 {{ font-size: 24px; margin-bottom: 8px; }}
        .header .subtitle {{ opacity: 0.85; font-size: 14px; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 24px; }}
        .summary-cards {{
            display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px; margin-bottom: 24px;
        }}
        .card {{
            background: white; border-radius: 12px; padding: 20px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08);
        }}
        .card .label {{ font-size: 13px; color: #888; margin-bottom: 4px; }}
        .card .value {{ font-size: 28px; font-weight: 700; color: #333; }}
        .card .extra {{ font-size: 12px; color: #aaa; margin-top: 4px; }}
        .route-section {{ margin-bottom: 24px; }}
        .route-section h2 {{ font-size: 18px; color: #333; margin-bottom: 16px; }}
        .segment {{
            background: white; border-radius: 12px; padding: 20px;
            margin-bottom: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.06);
            border-left: 4px solid #667eea; position: relative;
        }}
        .segment .seg-header {{ display: flex; justify-content: space-between; align-items: center; }}
        .segment .seg-title {{ font-size: 16px; font-weight: 600; color: #333; }}
        .segment .seg-badge {{
            background: #667eea; color: white; padding: 4px 12px;
            border-radius: 20px; font-size: 12px;
        }}
        .segment .seg-detail {{ margin-top: 12px; color: #666; font-size: 14px; }}
        .segment .seg-meta {{
            display: flex; gap: 20px; margin-top: 8px; color: #999; font-size: 13px;
        }}
        .map-container {{
            background: white; border-radius: 12px; overflow: hidden;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08); margin-bottom: 24px;
        }}
        .map-container h2 {{ padding: 16px 20px 0; font-size: 18px; color: #333; }}
        #map {{ width: 100%; height: 500px; }}
        .no-map {{
            width: 100%; height: 500px; display: flex; align-items: center;
            justify-content: center; background: #f8f9fa; color: #999;
            flex-direction: column; gap: 12px;
        }}
        .no-map code {{ background: #e9ecef; padding: 4px 8px; border-radius: 4px; font-size: 13px; }}
        .poi-list {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; }}
        .poi-item {{
            background: white; border-radius: 10px; padding: 16px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        }}
        .poi-item .poi-name {{ font-weight: 600; color: #333; }}
        .poi-item .poi-meta {{ color: #888; font-size: 13px; margin-top: 4px; }}
        .timeline {{ position: relative; padding-left: 32px; }}
        .timeline::before {{
            content: ''; position: absolute; left: 12px; top: 8px;
            bottom: 8px; width: 2px; background: #e0e0e0;
        }}
        .timeline .point {{
            position: relative; margin-bottom: 16px;
        }}
        .timeline .point::before {{
            content: ''; position: absolute; left: -26px; top: 4px;
            width: 12px; height: 12px; border-radius: 50%;
            background: #667eea; border: 2px solid white;
            box-shadow: 0 0 0 2px #667eea;
        }}
        .timeline .point:first-child::before {{ background: #27ae60; box-shadow: 0 0 0 2px #27ae60; }}
        .timeline .point:last-child::before {{ background: #e74c3c; box-shadow: 0 0 0 2px #e74c3c; }}
        .timeline .point-name {{ font-weight: 600; color: #333; }}
        .timeline .point-coord {{ font-size: 12px; color: #aaa; font-family: monospace; }}
        .footer {{ text-align: center; color: #ccc; font-size: 12px; padding: 24px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>路径规划可视化</h1>
        <div class="subtitle">基于高德 MCP Server · langchain_mcp_adapters · AI Agent 自动规划</div>
    </div>

    <div class="container">
        <!-- 汇总卡片 -->
        <div class="summary-cards">
            <div class="card">
                <div class="label">总路线</div>
                <div class="value">{' → '.join(s['from'] for s in route_lines) + ' → ' + route_lines[-1]['to']}</div>
            </div>
            <div class="card">
                <div class="label">总距离</div>
                <div class="value">{total_dist:.1f}<span style="font-size:16px">km</span></div>
            </div>
            <div class="card">
                <div class="label">总时间</div>
                <div class="value">~{total_dur}<span style="font-size:16px">min</span></div>
            </div>
            <div class="card">
                <div class="label">天气</div>
                <div class="value">{weather.get('weather', '?')}</div>
                <div class="extra">{weather.get('temperature', '')} {weather.get('wind', '')} · {weather.get('tip', '')}</div>
            </div>
        </div>

        <!-- 站点时间线 -->
        <div class="route-section">
            <h2>途经站点</h2>
            <div class="card">
                <div class="timeline" id="timeline"></div>
            </div>
        </div>

        <!-- 地图 -->
        <div class="map-container">
            <h2>路线地图</h2>
            <div id="map"></div>
        </div>

        <!-- 分段详情 -->
        <div class="route-section">
            <h2>分段路线详情</h2>
            <div id="segments"></div>
        </div>
    </div>

    <div class="footer">
        Generated by AI Agent · MCP Protocol · Amap MCP Server
    </div>

    <script>
        const markers = {markers_json};
        const routes = {routes_json};

        // 渲染时间线
        const timeline = document.getElementById('timeline');
        markers.forEach((m, i) => {{
            const point = document.createElement('div');
            point.className = 'point';
            const label = i === 0 ? ' (起点)' : i === markers.length - 1 ? ' (终点)' : ` (第${{i}}站)`;
            point.innerHTML = `
                <div class="point-name">${{m.name}}${{label}}</div>
                <div class="point-coord">${{m.lng}}, ${{m.lat}} · ${{m.district}}</div>
            `;
            timeline.appendChild(point);
        }});

        // 渲染分段路线
        const segContainer = document.getElementById('segments');
        routes.forEach((r, i) => {{
            const seg = document.createElement('div');
            seg.className = 'segment';
            seg.innerHTML = `
                <div class="seg-header">
                    <div class="seg-title">第 ${{i+1}} 段: ${{r.from}} → ${{r.to}}</div>
                    <div class="seg-badge">${{r.distance}}</div>
                </div>
                <div class="seg-meta">
                    <span>距离: ${{r.distance}}</span>
                    <span>时间: ${{r.duration}}</span>
                </div>
            `;
            segContainer.appendChild(seg);
        }});

        // 地图渲染
        const mapDiv = document.getElementById('map');
        const AMAP_KEY = '{amap_js_key}';

        if (AMAP_KEY) {{
            const script = document.createElement('script');
            script.src = `https://webapi.amap.com/maps?v=2.0&key=${{AMAP_KEY}}`;
            script.onload = () => {{
                const map = new AMap.Map('map', {{
                    zoom: 12,
                    center: [markers[0].lng, markers[0].lat],
                }});

                const colors = ['#27ae60', '#667eea', '#e74c3c', '#f39c12'];
                markers.forEach((m, i) => {{
                    new AMap.Marker({{
                        position: [m.lng, m.lat],
                        map: map,
                        label: {{ content: m.name, direction: 'top' }},
                    }});
                }});

                routes.forEach((r, i) => {{
                    new AMap.Polyline({{
                        path: [r.origin, r.dest],
                        strokeColor: colors[i % colors.length],
                        strokeWeight: 4,
                        map: map,
                    }});
                }});

                map.setFitView();
            }};
            document.head.appendChild(script);
        }} else {{
            mapDiv.innerHTML = `
                <div class="no-map">
                    <div style="font-size:48px">🗺️</div>
                    <div>地图需要高德 JS API Key</div>
                    <div>在 .env 中配置 <code>AMAP_API_KEY</code> 后重新生成即可</div>
                    <div style="margin-top:12px; font-size:13px">
                        站点坐标（可复制到任意地图工具查看）：<br>
                        ${{markers.map(m => `${{m.name}}: ${{m.lng}}, ${{m.lat}}`).join(' → ')}}
                    </div>
                </div>
            `;
        }}
    </script>
</body>
</html>"""

    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(output_dir, "route_map.html")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"  ✅ HTML 地图已生成: {output_path}")
    print(f"  用浏览器打开即可查看可视化路线")
    if not amap_js_key:
        print(f"  ⚠️ 未配置 AMAP_API_KEY，地图为坐标文字版")
        print(f"     配置 Key 后重新运行可看到真实地图")
    # 预期输出 ↓
    # ✅ HTML 地图已生成: .../practice/06_mcp/route_map.html
    # 用浏览器打开即可查看可视化路线


# ============================================================
# 3. LLM 驱动的自然语言路径规划
#
#    用户用自然语言描述需求，Agent 自动拆解并执行
# ============================================================

def demo_nlp_route_planning():
    """
    用户用自然语言提出出行需求，
    Agent（LLM + MCP 工具）自动完成全部规划并输出结果。
    """
    print("\n=== 3. 自然语言路径规划 Agent ===\n")

    server_file = os.path.join(tempfile.gettempdir(), "_amap_route_server.py")
    with open(server_file, "w") as f:
        f.write(MOCK_SERVER_CODE)

    async def run():
        server_params = StdioServerParameters(command=sys.executable, args=[server_file])

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                tool_map = {t.name: t for t in tools}
                tool_desc = "\n".join(
                    f"- {t.name}({', '.join(t.args.keys())}): {t.description}"
                    for t in tools
                )

                query = (
                    "我下午从中关村出发，想先去颐和园逛逛，然后去鸟巢拍照，"
                    "最后去三里屯吃晚饭。帮我规划全程驾车路线，顺便查下北京天气。"
                )
                print(f"用户: {query}\n")

                # ① LLM 分析 → 提取站点和需求
                plan_prompt = ChatPromptTemplate.from_messages([
                    ("system",
                     f"你是出行规划师，有以下工具:\n{tool_desc}\n\n"
                     "分析用户需求，返回 JSON（无其他内容）:\n"
                     '{{"stops": ["站点1", "站点2", ...], '
                     '"need_weather": true/false, '
                     '"search_at_dest": "关键词或null"}}'),
                    ("human", "{query}"),
                ])
                plan_chain = plan_prompt | llm | StrOutputParser()
                raw_plan = plan_chain.invoke({"query": query})

                try:
                    clean = raw_plan.strip()
                    if clean.startswith("```"):
                        clean = clean.split("\n", 1)[1].rsplit("```", 1)[0]
                    plan = json.loads(clean)
                except Exception:
                    plan = {
                        "stops": ["中关村", "颐和园", "鸟巢", "三里屯"],
                        "need_weather": True,
                        "search_at_dest": "餐厅",
                    }

                stops = plan.get("stops", [])
                print(f"Agent 理解: {len(stops)} 个站点: {' → '.join(stops)}")
                print(f"  查天气: {plan.get('need_weather', False)}")
                print(f"  终点搜索: {plan.get('search_at_dest', 'null')}\n")

                # ② 地理编码
                coords = {}
                for stop in stops:
                    r = await tool_map["maps_geo"].ainvoke({"address": stop})
                    data = json.loads(r[0]["text"] if isinstance(r, list) else r)
                    coords[stop] = data
                    print(f"  📍 {stop}: {data.get('location', '?')}")

                # ③ 逐段路线
                print()
                total_dist = 0
                total_dur = 0
                for i in range(len(stops) - 1):
                    o, d = stops[i], stops[i+1]
                    r = await tool_map["maps_direction_driving"].ainvoke({
                        "origin": coords[o]["location"],
                        "destination": coords[d]["location"],
                    })
                    route = json.loads(r[0]["text"] if isinstance(r, list) else r)
                    dist = float(route["distance"].replace("km", "").replace("约", ""))
                    dur = int(route["duration"].replace("分钟", "").replace("约", ""))
                    total_dist += dist
                    total_dur += dur
                    print(f"  🚗 {o} → {d}: {route['distance']}, {route['duration']}")
                    print(f"     路线: {route['route']}")

                # ④ 天气
                if plan.get("need_weather"):
                    r = await tool_map["maps_weather"].ainvoke({"city": "北京"})
                    w = json.loads(r[0]["text"] if isinstance(r, list) else r)
                    print(f"\n  🌤️ 天气: {w['weather']} {w['temperature']}，{w.get('tip', '')}")

                # ⑤ 终点搜索
                if plan.get("search_at_dest"):
                    r = await tool_map["maps_around_search"].ainvoke({
                        "location": coords[stops[-1]]["location"],
                        "keywords": plan["search_at_dest"],
                    })
                    search = json.loads(r[0]["text"] if isinstance(r, list) else r)
                    if search.get("pois"):
                        print(f"\n  🍽️ {stops[-1]}附近{plan['search_at_dest']}:")
                        for poi in search["pois"][:3]:
                            print(f"    · {poi['name']} ({poi['distance']}) ⭐{poi['rating']} {poi['price']}")

                # ⑥ LLM 生成最终建议
                summary_prompt = ChatPromptTemplate.from_messages([
                    ("system", "你是出行顾问，根据规划数据给出简洁的出行建议，包含时间安排建议。"),
                    ("human",
                     "路线: {route}\n总距离: {dist}km\n总时间: {dur}分钟\n天气: {weather}\n"
                     "用户需求: {query}\n\n请给出出行建议:"),
                ])
                summary_chain = summary_prompt | llm | StrOutputParser()
                advice = summary_chain.invoke({
                    "route": " → ".join(stops),
                    "dist": f"{total_dist:.1f}",
                    "dur": str(total_dur),
                    "weather": f"{w['weather']} {w['temperature']}" if plan.get("need_weather") else "未查询",
                    "query": query,
                })
                print(f"\n{'='*60}")
                print(f"Agent 出行建议:\n{advice}")
                # 预期输出（大模型生成，每次不同）↓
                # Agent 出行建议:
                # 建议下午2点出发，全程约Xkm，预计X分钟...
                # 颐和园建议游览1-2小时...

    asyncio.run(run())


# ============================================================
# 4. 完整实战：出行规划 + H5 页面（带高德 APP 跳转）
#
#    模拟真实场景：
#    - 从北京南站到望京SOHO
#    - 对比公交和打车两种方案
#    - 查天气 + 周边搜索
#    - 生成可在高德地图 APP 中查看的 H5 页面
# ============================================================

def demo_travel_planner_h5():
    """
    完整出行规划 Agent，生成精美 H5 页面。

    需求：
      出行时间：明天上午10点
      起点：北京南站
      终点：北京望京SOHO
      出行方式：公交地铁 或 打车
      考虑因素：出行时间、路线、天气状况

    输出：
      1. 制作一个网页来展示路线和位置，输出一个 HTML 页面
      2. 网页风格简约美观，使用卡片式布局
      3. 行程规划结果集成高德地图 APP 跳转链接（H5 deeplink）
    """
    print("=== 4. 出行规划 Agent + H5 页面 ===\n")

    # 扩展 Mock Server：增加公交路线数据
    extended_server_code = MOCK_SERVER_CODE.replace(
        'if __name__ == "__main__":\n    mcp.run(transport="stdio")',
        '''
GEO_DB["北京南站"] = {"location": "116.378888,39.865026", "city": "北京市", "district": "丰台区", "name": "北京南站"}
GEO_DB["望京SOHO"] = {"location": "116.480881,39.993506", "city": "北京市", "district": "朝阳区", "name": "望京SOHO"}

ROUTE_DB[("116.378888,39.865026", "116.480881,39.993506")] = {
    "distance": "18.5km", "duration": "35分钟", "tolls": "无",
    "route": "北京南站 → 南二环 → 东二环 → 东北三环 → 京密路 → 望京SOHO",
    "steps": [
        {"road": "南二环", "distance": "3.2km", "instruction": "沿南二环向东行驶"},
        {"road": "东二环", "distance": "5.8km", "instruction": "沿东二环向北行驶"},
        {"road": "东北三环", "distance": "4.5km", "instruction": "沿东北三环向北"},
        {"road": "京密路", "distance": "3.2km", "instruction": "沿京密路到达望京"},
        {"road": "望京街", "distance": "1.8km", "instruction": "到达望京SOHO"},
    ],
}

@mcp.tool()
def maps_direction_transit(origin: str, destination: str, city: str = "北京") -> str:
    """公交/地铁路线规划。输入起终点经纬度和城市，返回公共交通方案。"""
    return json.dumps({
        "distance": "19.2km", "duration": "55分钟", "cost": "约6元",
        "walking_distance": "1.2km",
        "segments": [
            {"type": "walking", "instruction": "步行至北京南站地铁站", "distance": "200m", "duration": "3分钟"},
            {"type": "subway", "line": "4号线(安河桥北方向)", "on": "北京南站", "off": "西直门", "stops": 7, "duration": "18分钟"},
            {"type": "subway", "line": "13号线(东直门方向)", "on": "西直门", "off": "望京西", "stops": 5, "duration": "22分钟"},
            {"type": "walking", "instruction": "步行至望京SOHO", "distance": "800m", "duration": "10分钟"},
        ],
    }, ensure_ascii=False)

if __name__ == "__main__":
    mcp.run(transport="stdio")
''')

    server_file = os.path.join(tempfile.gettempdir(), "_amap_h5_server.py")
    with open(server_file, "w") as f:
        f.write(extended_server_code)

    async def create_and_run_agent():
        """
        出行规划需求：
          出行时间：明天上午10点
          起点：北京南站
          终点：北京望京SOHO
          出行方式：公交地铁 或 打车
          考虑因素：出行时间、路线、天气状况

        要求：
          1. 制作一个网页来展示路线和位置，输出一个 HTML 页面
          2. 网页风格简约美观，使用卡片式布局
          3. 行程规划结果能在高德地图 APP 中展示（H5 deeplink）
        """
        server_params = StdioServerParameters(command=sys.executable, args=[server_file])

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                tool_map = {t.name: t for t in tools}

                print(f"已连接 MCP Server，{len(tools)} 个工具可用\n")

                # ---- Step 1: 地理编码 ----
                print("[Step 1] 地理编码")
                origin_data = json.loads(
                    (await tool_map["maps_geo"].ainvoke({"address": "北京南站"}))[0]["text"])
                dest_data = json.loads(
                    (await tool_map["maps_geo"].ainvoke({"address": "望京SOHO"}))[0]["text"])
                print(f"  起点: {origin_data['name']} ({origin_data['location']})")
                print(f"  终点: {dest_data['name']} ({dest_data['location']})")
                # 预期输出 ↓
                # 起点: 北京南站 (116.378888,39.865026)
                # 终点: 望京SOHO (116.480881,39.993506)

                # ---- Step 2: 驾车路线 ----
                print(f"\n[Step 2] 驾车路线规划")
                driving = json.loads(
                    (await tool_map["maps_direction_driving"].ainvoke({
                        "origin": origin_data["location"],
                        "destination": dest_data["location"],
                    }))[0]["text"])
                print(f"  距离: {driving['distance']}  时间: {driving['duration']}")
                print(f"  路线: {driving['route']}")
                for step in driving.get("steps", []):
                    print(f"    → {step['instruction']} ({step['distance']})")

                # ---- Step 3: 公交/地铁路线 ----
                print(f"\n[Step 3] 公交/地铁路线规划")
                transit = json.loads(
                    (await tool_map["maps_direction_transit"].ainvoke({
                        "origin": origin_data["location"],
                        "destination": dest_data["location"],
                        "city": "北京",
                    }))[0]["text"])
                print(f"  距离: {transit['distance']}  时间: {transit['duration']}  费用: {transit['cost']}")
                for seg in transit["segments"]:
                    if seg["type"] == "subway":
                        print(f"    🚇 {seg['line']}: {seg['on']} → {seg['off']} ({seg['stops']}站, {seg['duration']})")
                    else:
                        print(f"    🚶 {seg['instruction']} ({seg['duration']})")

                # ---- Step 4: 天气 ----
                print(f"\n[Step 4] 天气查询")
                weather = json.loads(
                    (await tool_map["maps_weather"].ainvoke({"city": "北京"}))[0]["text"])
                print(f"  {weather['weather']} {weather['temperature']}，{weather.get('tip', '')}")

                # ---- Step 5: 终点周边 ----
                print(f"\n[Step 5] 终点周边搜索")
                nearby = json.loads(
                    (await tool_map["maps_around_search"].ainvoke({
                        "location": dest_data["location"],
                        "keywords": "咖啡",
                    }))[0]["text"])
                for poi in nearby.get("pois", [])[:3]:
                    print(f"  ☕ {poi['name']} ({poi['distance']}) {poi['price']}")

                # ---- Step 6: LLM 生成出行建议 ----
                print(f"\n[Step 6] 生成出行建议")
                advice_prompt = ChatPromptTemplate.from_messages([
                    ("system",
                     "你是出行顾问。根据数据对比两种出行方案，给出建议。"
                     "要包含：时间对比、费用对比、推荐方案、注意事项。简洁清晰。"),
                    ("human",
                     "出行时间: 明天上午10点\n"
                     "起点: 北京南站\n终点: 望京SOHO\n\n"
                     "方案A-打车: {driving_dist}, {driving_dur}\n"
                     "方案B-公交: {transit_dist}, {transit_dur}, 费用{transit_cost}\n"
                     "天气: {weather}\n\n请对比两个方案并给出建议:"),
                ])
                advice_chain = advice_prompt | llm | StrOutputParser()
                advice = advice_chain.invoke({
                    "driving_dist": driving["distance"],
                    "driving_dur": driving["duration"],
                    "transit_dist": transit["distance"],
                    "transit_dur": transit["duration"],
                    "transit_cost": transit["cost"],
                    "weather": f"{weather['weather']} {weather['temperature']}",
                })
                print(f"  {advice}")

                # ---- Step 7: 生成 H5 页面 ----
                print(f"\n[Step 7] 生成 H5 可视化页面")

                o_lng, o_lat = origin_data["location"].split(",")
                d_lng, d_lat = dest_data["location"].split(",")

                from config import AMAP_API_KEY
                amap_key = AMAP_API_KEY if AMAP_API_KEY and AMAP_API_KEY != "your_amap_key_here" else ""

                # 高德 APP deeplink: 可以从 H5 页面一键跳转高德地图 APP 导航
                amap_navi_link = (
                    f"https://uri.amap.com/navigation?"
                    f"from={o_lng},{o_lat},北京南站"
                    f"&to={d_lng},{d_lat},望京SOHO"
                    f"&mode=car&callnative=1"
                )
                amap_transit_link = (
                    f"https://uri.amap.com/navigation?"
                    f"from={o_lng},{o_lat},北京南站"
                    f"&to={d_lng},{d_lat},望京SOHO"
                    f"&mode=bus&callnative=1"
                )

                transit_steps_html = ""
                for seg in transit["segments"]:
                    icon = "🚇" if seg["type"] == "subway" else "🚶"
                    if seg["type"] == "subway":
                        desc = f"{seg['line']}: {seg['on']} → {seg['off']} ({seg['stops']}站)"
                    else:
                        desc = seg["instruction"]
                    transit_steps_html += f"""
                    <div class="step-item">
                        <span class="step-icon">{icon}</span>
                        <span class="step-text">{desc}</span>
                        <span class="step-time">{seg['duration']}</span>
                    </div>"""

                driving_steps_html = ""
                for step in driving.get("steps", []):
                    driving_steps_html += f"""
                    <div class="step-item">
                        <span class="step-icon">🚗</span>
                        <span class="step-text">{step['instruction']}</span>
                        <span class="step-time">{step['distance']}</span>
                    </div>"""

                nearby_html = ""
                for poi in nearby.get("pois", []):
                    nearby_html += f"""
                    <div class="poi-card">
                        <div class="poi-name">{poi['name']}</div>
                        <div class="poi-meta">{poi['distance']} · {poi.get('rating', '')} · {poi['price']}</div>
                    </div>"""

                html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
    <title>出行规划 · 北京南站 → 望京SOHO</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif; background: #f0f2f5; color: #333; }}
        .hero {{
            background: linear-gradient(135deg, #0066ff 0%, #5b86e5 50%, #36d1dc 100%);
            color: white; padding: 32px 20px 48px; text-align: center; position: relative;
        }}
        .hero h1 {{ font-size: 22px; font-weight: 600; }}
        .hero .route-text {{ margin-top: 12px; font-size: 16px; opacity: 0.9; }}
        .hero .route-text .arrow {{ margin: 0 8px; font-size: 20px; }}
        .hero .time-badge {{
            display: inline-block; margin-top: 12px; background: rgba(255,255,255,0.2);
            padding: 6px 16px; border-radius: 20px; font-size: 13px;
        }}
        .container {{ max-width: 640px; margin: -24px auto 0; padding: 0 16px 24px; position: relative; z-index: 1; }}
        .card {{
            background: white; border-radius: 16px; padding: 20px;
            margin-bottom: 16px; box-shadow: 0 2px 16px rgba(0,0,0,0.06);
        }}
        .card-title {{ font-size: 16px; font-weight: 600; margin-bottom: 16px; display: flex; align-items: center; gap: 8px; }}
        .card-title .badge {{
            font-size: 11px; padding: 2px 8px; border-radius: 10px;
            background: #e8f4fd; color: #0066ff;
        }}
        .compare-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
        .compare-item {{
            border: 1px solid #eee; border-radius: 12px; padding: 16px;
            text-align: center; cursor: pointer; transition: all 0.2s;
        }}
        .compare-item:hover {{ border-color: #0066ff; background: #f8fbff; }}
        .compare-item.recommended {{ border: 2px solid #0066ff; background: #f0f7ff; }}
        .compare-item .mode {{ font-size: 28px; margin-bottom: 8px; }}
        .compare-item .mode-name {{ font-size: 14px; font-weight: 600; color: #333; }}
        .compare-item .mode-time {{ font-size: 24px; font-weight: 700; color: #0066ff; margin: 4px 0; }}
        .compare-item .mode-detail {{ font-size: 12px; color: #999; }}
        .compare-item .rec-badge {{
            display: inline-block; background: #0066ff; color: white;
            padding: 2px 8px; border-radius: 8px; font-size: 11px; margin-top: 8px;
        }}
        .weather-bar {{
            display: flex; align-items: center; gap: 12px; padding: 12px 0;
        }}
        .weather-icon {{ font-size: 36px; }}
        .weather-info .temp {{ font-size: 20px; font-weight: 600; }}
        .weather-info .desc {{ font-size: 13px; color: #888; margin-top: 2px; }}
        .step-item {{
            display: flex; align-items: center; gap: 10px;
            padding: 10px 0; border-bottom: 1px solid #f5f5f5;
        }}
        .step-item:last-child {{ border-bottom: none; }}
        .step-icon {{ font-size: 20px; width: 28px; text-align: center; }}
        .step-text {{ flex: 1; font-size: 14px; color: #444; }}
        .step-time {{ font-size: 13px; color: #999; white-space: nowrap; }}
        .btn-row {{ display: flex; gap: 12px; margin-top: 16px; }}
        .btn {{
            flex: 1; display: block; text-align: center; padding: 14px;
            border-radius: 12px; font-size: 15px; font-weight: 600;
            text-decoration: none; transition: all 0.2s;
        }}
        .btn-primary {{ background: #0066ff; color: white; }}
        .btn-primary:hover {{ background: #0052cc; }}
        .btn-secondary {{ background: #f0f2f5; color: #333; }}
        .btn-secondary:hover {{ background: #e4e6ea; }}
        .poi-card {{
            padding: 12px 0; border-bottom: 1px solid #f5f5f5;
        }}
        .poi-card:last-child {{ border-bottom: none; }}
        .poi-name {{ font-size: 14px; font-weight: 500; }}
        .poi-meta {{ font-size: 12px; color: #999; margin-top: 4px; }}
        .map-placeholder {{
            width: 100%; height: 200px; border-radius: 12px;
            display: flex; align-items: center; justify-content: center;
            font-size: 14px; color: #999; margin-bottom: 16px;
        }}
        #map {{ width: 100%; height: 200px; border-radius: 12px; margin-bottom: 16px; }}
        .footer {{ text-align: center; padding: 24px; color: #ccc; font-size: 12px; }}
        .advice {{ font-size: 14px; line-height: 1.8; color: #555; white-space: pre-line; }}
    </style>
</head>
<body>
    <div class="hero">
        <h1>出行规划</h1>
        <div class="route-text">
            北京南站 <span class="arrow">→</span> 望京SOHO
        </div>
        <div class="time-badge">明天上午 10:00 出发</div>
    </div>

    <div class="container">
        <!-- 地图 -->
        <div class="card">
            <div id="map" class="map-placeholder" style="background:#e8f0fe;">
                {'正在加载地图...' if amap_key else '📍 北京南站 → 望京SOHO（配置 AMAP_API_KEY 后显示真实地图）'}
            </div>
        </div>

        <!-- 方案对比 -->
        <div class="card">
            <div class="card-title">出行方案对比</div>
            <div class="compare-grid">
                <div class="compare-item">
                    <div class="mode">🚗</div>
                    <div class="mode-name">打车/驾车</div>
                    <div class="mode-time">{driving['duration']}</div>
                    <div class="mode-detail">{driving['distance']} · 约¥45-60</div>
                </div>
                <div class="compare-item recommended">
                    <div class="mode">🚇</div>
                    <div class="mode-name">公交/地铁</div>
                    <div class="mode-time">{transit['duration']}</div>
                    <div class="mode-detail">{transit['distance']} · {transit['cost']}</div>
                    <div class="rec-badge">推荐</div>
                </div>
            </div>
            <div class="btn-row">
                <a href="{amap_navi_link}" class="btn btn-secondary">打车导航</a>
                <a href="{amap_transit_link}" class="btn btn-primary">公交导航</a>
            </div>
        </div>

        <!-- 天气 -->
        <div class="card">
            <div class="card-title">天气状况</div>
            <div class="weather-bar">
                <div class="weather-icon">{'☀️' if '晴' in weather.get('weather', '') else '⛅'}</div>
                <div class="weather-info">
                    <div class="temp">{weather['temperature']}</div>
                    <div class="desc">{weather['weather']} · {weather.get('humidity', '')} · {weather.get('wind', '')}</div>
                    <div class="desc" style="color:#0066ff">{weather.get('tip', '')}</div>
                </div>
            </div>
        </div>

        <!-- 地铁路线详情 -->
        <div class="card">
            <div class="card-title">🚇 公交/地铁路线 <span class="badge">{transit['duration']} · {transit['cost']}</span></div>
            {transit_steps_html}
        </div>

        <!-- 驾车路线详情 -->
        <div class="card">
            <div class="card-title">🚗 驾车路线 <span class="badge">{driving['duration']} · {driving['distance']}</span></div>
            {driving_steps_html}
        </div>

        <!-- 终点周边 -->
        <div class="card">
            <div class="card-title">📍 望京SOHO 周边</div>
            {nearby_html}
        </div>

        <!-- AI 建议 -->
        <div class="card">
            <div class="card-title">🤖 AI 出行建议</div>
            <div class="advice">{advice}</div>
        </div>
    </div>

    <div class="footer">
        AI Agent · MCP Protocol · Amap MCP Server<br>
        按钮可跳转高德地图 APP 导航
    </div>

    {'<script src="https://webapi.amap.com/maps?v=2.0&key=' + amap_key + '"></script>' if amap_key else ''}
    <script>
        {'const map = new AMap.Map("map", { zoom: 12, center: [' + o_lng + ',' + o_lat + '] });'
         'new AMap.Marker({ position: [' + o_lng + ',' + o_lat + '], map, label: { content: "北京南站" } });'
         'new AMap.Marker({ position: [' + d_lng + ',' + d_lat + '], map, label: { content: "望京SOHO" } });'
         'map.setFitView();'
         if amap_key else ''}
    </script>
</body>
</html>"""

                output_dir = os.path.dirname(os.path.abspath(__file__))
                output_path = os.path.join(output_dir, "travel_plan.html")
                with open(output_path, "w", encoding="utf-8") as f:
                    f.write(html)

                print(f"\n  ✅ H5 页面已生成: {output_path}")
                print(f"  用浏览器打开查看精美的出行规划页面")
                print(f"  页面内的按钮可一键跳转高德地图 APP 导航")
                if not amap_key:
                    print(f"  ⚠️  配置 AMAP_API_KEY 后可显示真实地图")
                # 预期输出 ↓
                # ✅ H5 页面已生成: .../practice/06_mcp/travel_plan.html
                # 用浏览器打开查看精美的出行规划页面
                # 页面内的按钮可一键跳转高德地图 APP 导航

    asyncio.run(create_and_run_agent())


if __name__ == "__main__":
    demo_route_visualization()
    # demo_nlp_route_planning()
    # demo_travel_planner_h5()
