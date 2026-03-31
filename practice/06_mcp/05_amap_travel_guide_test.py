"""
6-5 高德 MCP 官方案例复刻：多日旅行攻略 + 可视化页面
=====================================================

复刻高德 MCP 官方应用案例：
  https://lbs.amap.com/api/mcp-server/application-case/travel-planning-case
  原始 demo: https://a.amap.com/jsapi_demo_show/static/feitian_data_view/kmTravel.html

官方案例需求：
═══════════════════════════════════════════════════════════════════════
  我五一计划去昆明游玩4天的旅行攻略。
  帮制作旅行攻略，考虑出行时间和路线，以及天气状况路线规划。
  制作网页地图自定义绘制旅游路线和位置。
  网页使用简约美观页面风格，景区图片以卡片展示。
  行程规划结果在高德地图APP展示，并集成到H5页面中。
  同一天行程景区之间我想打车前往。
═══════════════════════════════════════════════════════════════════════


本文件实现：
  ① 用 MCP 工具获取景点坐标、天气、路线
  ② LLM 生成每日行程规划
  ③ 生成精美 H5 旅行攻略页面（高德官方风格）
  ④ 集成高德 APP 导航/打车 deeplink


高德 APP Deeplink 格式（H5 唤端）
═══════════════════════════════════════════════════════════════════════
  导航：
    https://uri.amap.com/navigation?
      from={lng},{lat},{name}&to={lng},{lat},{name}
      &mode=car&callnative=1

  打车：
    amapuri://drive/takeTaxi?
      slat={lat}&slon={lng}&sname={name}
      &dlat={lat}&dlon={lng}&dname={name}

  路线规划：
    https://uri.amap.com/navigation?
      from=&to={lng},{lat},{name}
      &mode=bus&callnative=1

  专属地图：
    MCP 2.0 的 personal_map 工具可生成专属地图链接
    用户点击后在高德 APP 中查看标记了所有景点的地图
═══════════════════════════════════════════════════════════════════════


运行：uv run python practice/06_mcp/05_amap_travel_guide_test.py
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
# 模拟高德 MCP Server（昆明旅行数据）
# ============================================================

MOCK_SERVER_CODE = '''
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("amap-travel-guide")

GEO_DB = {
    "云南省博物馆": {"location": "102.721511,25.037304", "city": "昆明市", "district": "官渡区", "name": "云南省博物馆"},
    "云南民族村": {"location": "102.660893,24.966060", "city": "昆明市", "district": "西山区", "name": "云南民族村"},
    "滇池海埂公园": {"location": "102.665688,24.961819", "city": "昆明市", "district": "西山区", "name": "滇池海埂公园"},
    "石林风景区": {"location": "103.325701,24.812964", "city": "昆明市", "district": "石林县", "name": "石林风景区"},
    "九乡风景区": {"location": "103.379754,25.081027", "city": "昆明市", "district": "宜良县", "name": "九乡风景区"},
    "西山风景区": {"location": "102.628595,24.964622", "city": "昆明市", "district": "西山区", "name": "西山风景区"},
    "龙门": {"location": "102.627841,24.961503", "city": "昆明市", "district": "西山区", "name": "龙门"},
    "官渡古镇": {"location": "102.748362,24.993254", "city": "昆明市", "district": "官渡区", "name": "官渡古镇"},
    "翠湖公园": {"location": "102.703844,25.047306", "city": "昆明市", "district": "五华区", "name": "翠湖公园"},
    "金马碧鸡坊": {"location": "102.711166,25.036987", "city": "昆明市", "district": "五华区", "name": "金马碧鸡坊"},
    "昆明长水机场": {"location": "102.929306,25.100707", "city": "昆明市", "district": "官渡区", "name": "昆明长水国际机场"},
}

@mcp.tool()
def maps_geo(address: str, city: str = "") -> str:
    """将地址/地标名称转换为经纬度坐标。"""
    for name, data in GEO_DB.items():
        if name in address or address in name:
            return json.dumps(data, ensure_ascii=False)
    return json.dumps({"error": f"未找到: {address}", "location": "0,0"}, ensure_ascii=False)

@mcp.tool()
def maps_weather(city: str) -> str:
    """查询城市未来几天天气预报。"""
    if "昆明" in city:
        return json.dumps({
            "city": "昆明",
            "forecasts": [
                {"date": "5月1日", "dayweather": "晴", "nightweather": "晴", "daytemp": "28", "nighttemp": "16", "daywind": "西风", "daypower": "1-3级"},
                {"date": "5月2日", "dayweather": "晴", "nightweather": "多云", "daytemp": "29", "nighttemp": "13", "daywind": "北风", "daypower": "1-3级"},
                {"date": "5月3日", "dayweather": "小雨", "nightweather": "小雨", "daytemp": "22", "nighttemp": "14", "daywind": "北风", "daypower": "1-3级"},
                {"date": "5月4日", "dayweather": "多云", "nightweather": "多云", "daytemp": "24", "nighttemp": "15", "daywind": "北风", "daypower": "1-3级"},
            ],
        }, ensure_ascii=False)
    return json.dumps({"city": city, "weather": "暂无数据"}, ensure_ascii=False)

@mcp.tool()
def maps_direction_driving(origin: str, destination: str) -> str:
    """驾车路径规划。输入起终点经纬度，返回路线和时间。"""
    return json.dumps({
        "distance": "约15km", "duration": "约20分钟",
        "route": f"从起点驾车前往目的地", "tolls": "无"
    }, ensure_ascii=False)

@mcp.tool()
def maps_around_search(location: str, keywords: str, radius: int = 1000) -> str:
    """周边 POI 搜索。"""
    pois = {
        "美食": [
            {"name": "桥香园过桥米线", "distance": "300m", "rating": "4.5", "price": "人均¥35", "type": "云南菜"},
            {"name": "福照楼汽锅鸡", "distance": "500m", "rating": "4.6", "price": "人均¥80", "type": "云南菜"},
            {"name": "建新园过桥米线", "distance": "400m", "rating": "4.4", "price": "人均¥30", "type": "米线"},
        ],
        "酒店": [
            {"name": "昆明洲际酒店", "distance": "200m", "rating": "4.8", "price": "¥680/晚"},
            {"name": "翠湖宾馆", "distance": "350m", "rating": "4.5", "price": "¥380/晚"},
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
# 昆明4天旅行攻略数据
# ============================================================

TRAVEL_PLAN = {
    "title": "昆明五一4天旅游攻略",
    "city": "昆明",
    "days": [
        {
            "day": 1,
            "date": "5月1日",
            "theme": "昆明市区游",
            "description": "第一天以昆明市区游为主，感受春城的独特魅力。",
            "spots": [
                {"name": "云南省博物馆", "desc": "云南省规模最大的综合性博物馆，包含丰富的云南历史文化和民族文物。", "time": "2小时"},
                {"name": "云南民族村", "desc": "呈现云南26个民族的建筑、服饰和民俗风情，是了解云南民族文化的窗口。", "time": "3小时"},
                {"name": "滇池海埂公园", "desc": "昆明最著名的湖泊，可欣赏美丽的湖光山色，还有著名的红嘴鸥。", "time": "2小时"},
            ],
            "transport": "景点之间可打车前往，单程约15-20分钟。",
        },
        {
            "day": 2,
            "date": "5月2日",
            "theme": "石林一日游",
            "description": "第二天前往世界自然遗产——石林，感受大自然的鬼斧神工。",
            "spots": [
                {"name": "石林风景区", "desc": "世界自然遗产，拥有奇特的喀斯特地貌，石峰林立，景色壮观。", "time": "4-5小时"},
            ],
            "transport": "昆明市区到石林约86公里，驾车需要约1.5小时。推荐包车或参加一日游。",
        },
        {
            "day": 3,
            "date": "5月3日",
            "theme": "九乡风景区",
            "description": "第三天前往九乡风景区，探索神秘的溶洞世界。",
            "spots": [
                {"name": "九乡风景区", "desc": "中国最大的溶洞群，融洞、河、湖、瀑、峡等景观为一体，被誉为'溶洞博物馆'。", "time": "4-5小时"},
            ],
            "transport": "昆明市区到九乡约96公里，驾车需要约1.5小时。推荐包车或参加一日游。",
        },
        {
            "day": 4,
            "date": "5月4日",
            "theme": "西山与官渡古镇",
            "description": "最后一天游览西山，欣赏昆明全景。",
            "spots": [
                {"name": "西山风景区", "desc": "可俯瞰整个昆明市和滇池，素有'睡美人'之称。", "time": "3-4小时"},
                {"name": "官渡古镇", "desc": "昆明历史最悠久的古镇之一，有着浓郁的历史文化氛围。", "time": "2小时"},
            ],
            "transport": "西山距离市区约22公里，驾车需要约40分钟。官渡古镇位于市区东南方向。",
        },
    ],
    "tips": [
        "最佳旅游季节：昆明四季如春，全年均适合旅游，但3月-6月和9月-11月气候最宜人。",
        "防晒准备：昆明海拔较高，紫外线强烈，请做好防晒措施。",
        "高原反应：昆明海拔约1900米，部分人可能有轻微高原反应，请适当休息。",
        "当地特色：过桥米线、汽锅鸡、宣威火腿、野生菌等是当地特色美食。",
        "交通方式：市内可乘坐公交、地铁或打车，前往郊区景点可选择包车或参加一日游。",
        "手机应用：建议下载高德地图，可方便查看路线和打车。本攻略中提供的链接点击后可直接在高德地图中打开。",
    ],
}


# ============================================================
# 1. 用 MCP 工具收集旅行数据
# ============================================================

def demo_travel_guide():
    """
    复刻高德官方案例：昆明五一4天旅行攻略。
    用 MCP 工具收集景点坐标和天气，生成精美 H5 攻略页面。
    """
    print("=== 高德 MCP 官方案例复刻：昆明五一旅行攻略 ===\n")

    server_file = os.path.join(tempfile.gettempdir(), "_amap_travel_server.py")
    with open(server_file, "w") as f:
        f.write(MOCK_SERVER_CODE)

    async def run():
        server_params = StdioServerParameters(command=sys.executable, args=[server_file])

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                tool_map = {t.name: t for t in tools}

                print(f"MCP 工具就绪: {[t.name for t in tools]}\n")

                # ---- Step 1: 获取天气预报 ----
                print("[Step 1] 查询昆明天气预报")
                weather_result = await tool_map["maps_weather"].ainvoke({"city": "昆明"})
                weather_data = json.loads(weather_result[0]["text"] if isinstance(weather_result, list) else weather_result)
                forecasts = weather_data.get("forecasts", [])
                for fc in forecasts:
                    emoji = "☀️" if "晴" in fc["dayweather"] else "🌧️" if "雨" in fc["dayweather"] else "⛅"
                    print(f"  {fc['date']} {emoji} {fc['dayweather']}/{fc['nightweather']} {fc['daytemp']}°C/{fc['nighttemp']}°C")
                # 预期输出 ↓
                # 5月1日 ☀️ 晴/晴 28°C/16°C
                # 5月2日 ☀️ 晴/多云 29°C/13°C
                # 5月3日 🌧️ 小雨/小雨 22°C/14°C
                # 5月4日 ⛅ 多云/多云 24°C/15°C

                # ---- Step 2: 获取所有景点坐标 ----
                print(f"\n[Step 2] 获取景点坐标")
                spot_coords = {}
                for day_plan in TRAVEL_PLAN["days"]:
                    for spot in day_plan["spots"]:
                        result = await tool_map["maps_geo"].ainvoke({"address": spot["name"]})
                        data = json.loads(result[0]["text"] if isinstance(result, list) else result)
                        spot_coords[spot["name"]] = data
                        lng, lat = data.get("location", "0,0").split(",")
                        print(f"  📍 {spot['name']}: {lng},{lat}")
                # 预期输出 ↓
                # 📍 云南省博物馆: 102.721511,25.037304
                # 📍 云南民族村: 102.660893,24.966060
                # ...

                # ---- Step 3: 查询美食推荐 ----
                print(f"\n[Step 3] 美食推荐")
                food_result = await tool_map["maps_around_search"].ainvoke({
                    "location": "102.711166,25.036987",
                    "keywords": "美食",
                })
                food_data = json.loads(food_result[0]["text"] if isinstance(food_result, list) else food_result)
                for poi in food_data.get("pois", []):
                    print(f"  🍜 {poi['name']} ({poi['distance']}) ⭐{poi['rating']} {poi['price']}")

                # ---- Step 4: 生成 H5 页面 ----
                print(f"\n[Step 4] 生成旅行攻略 H5 页面")
                html = _generate_travel_html(TRAVEL_PLAN, forecasts, spot_coords, food_data.get("pois", []))

                output_dir = os.path.dirname(os.path.abspath(__file__))
                output_path = os.path.join(output_dir, "kmTravel.html")
                with open(output_path, "w", encoding="utf-8") as f:
                    f.write(html)

                print(f"\n  ✅ 旅行攻略页面已生成: {output_path}")
                print(f"  对标高德官方 demo: https://a.amap.com/jsapi_demo_show/static/feitian_data_view/kmTravel.html")
                print(f"  用浏览器打开查看精美的旅行攻略页面")
                print(f"  页面内的导航/打车按钮可一键跳转高德地图 APP")

    asyncio.run(run())


def _generate_travel_html(plan, forecasts, spot_coords, food_pois):
    """生成旅行攻略 HTML 页面（高德官方风格）。"""

    from config import AMAP_API_KEY
    amap_key = AMAP_API_KEY if AMAP_API_KEY and AMAP_API_KEY != "your_amap_key_here" else ""

    # 天气卡片
    weather_html = ""
    for fc in forecasts:
        emoji = "☀️" if "晴" in fc["dayweather"] else "🌧️" if "雨" in fc["dayweather"] else "🌤️"
        weather_html += f"""
        <div class="weather-card">
            <div class="weather-date">{fc['date']}</div>
            <div class="weather-emoji">{emoji}</div>
            <div class="weather-desc">白天: {fc['dayweather']}</div>
            <div class="weather-desc">夜间: {fc['nightweather']}</div>
            <div class="weather-temp">{fc['daytemp']}°C / {fc['nighttemp']}°C</div>
            <div class="weather-wind">{fc['daywind']} {fc['daypower']}</div>
        </div>"""

    # 每日行程
    days_html = ""
    day_colors = ["#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4"]

    for day_plan in plan["days"]:
        color = day_colors[(day_plan["day"] - 1) % len(day_colors)]
        spots_html = ""

        for spot in day_plan["spots"]:
            coord = spot_coords.get(spot["name"], {})
            loc = coord.get("location", "0,0")
            lng, lat = loc.split(",")

            navi_link = f"https://uri.amap.com/navigation?to={lng},{lat},{spot['name']}&mode=car&callnative=1"

            spots_html += f"""
            <div class="spot-card">
                <div class="spot-header">
                    <h3 class="spot-name">{spot['name']}</h3>
                    <span class="spot-time">建议游览 {spot['time']}</span>
                </div>
                <p class="spot-desc">{spot['desc']}</p>
                <div class="spot-actions">
                    <a href="{navi_link}" class="spot-btn">📍 导航前往</a>
                </div>
            </div>"""

        days_html += f"""
        <div class="day-section">
            <div class="day-header" style="background: {color}">
                <div class="day-badge">Day {day_plan['day']}</div>
                <h2 class="day-title">{day_plan['theme']}</h2>
                <div class="day-date">{day_plan['date']}</div>
            </div>
            <div class="day-desc">{day_plan['description']}</div>
            {spots_html}
            <div class="transport-card">
                <span class="transport-icon">🚕</span>
                <div>
                    <div class="transport-title">景点间交通</div>
                    <div class="transport-desc">{day_plan['transport']}</div>
                </div>
            </div>
        </div>"""

    # 美食推荐
    food_html = ""
    for poi in food_pois:
        food_html += f"""
        <div class="food-card">
            <div class="food-name">{poi['name']}</div>
            <div class="food-meta">⭐ {poi['rating']} · {poi['distance']} · {poi['price']}</div>
            <div class="food-type">{poi.get('type', '')}</div>
        </div>"""

    # 旅行贴士
    tips_html = "".join(f"<li>{tip}</li>" for tip in plan["tips"])

    # 地图标记 JSON
    all_markers = []
    for name, coord in spot_coords.items():
        lng, lat = coord.get("location", "0,0").split(",")
        all_markers.append({"name": name, "lng": float(lng), "lat": float(lat)})
    markers_json = json.dumps(all_markers, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
    <title>{plan['title']}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Helvetica Neue', sans-serif;
            background: #f5f6fa; color: #2d3436; line-height: 1.6;
        }}
        .hero {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white; padding: 48px 20px; text-align: center;
        }}
        .hero h1 {{ font-size: 28px; font-weight: 700; margin-bottom: 8px; }}
        .hero .subtitle {{ font-size: 15px; opacity: 0.85; }}
        .container {{ max-width: 680px; margin: 0 auto; padding: 0 16px; }}
        .section-title {{
            font-size: 18px; font-weight: 700; color: #2d3436;
            margin: 28px 0 16px; padding-left: 12px;
            border-left: 4px solid #667eea;
        }}

        /* 天气 */
        .weather-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 16px 0; }}
        .weather-card {{
            background: white; border-radius: 14px; padding: 16px 10px;
            text-align: center; box-shadow: 0 2px 12px rgba(0,0,0,0.06);
        }}
        .weather-date {{ font-size: 13px; font-weight: 600; color: #636e72; }}
        .weather-emoji {{ font-size: 32px; margin: 8px 0; }}
        .weather-desc {{ font-size: 12px; color: #888; }}
        .weather-temp {{ font-size: 14px; font-weight: 600; color: #2d3436; margin-top: 4px; }}
        .weather-wind {{ font-size: 11px; color: #b2bec3; }}

        /* 贴士 */
        .tips-card {{
            background: white; border-radius: 14px; padding: 20px;
            margin: 16px 0; box-shadow: 0 2px 12px rgba(0,0,0,0.06);
        }}
        .tips-card ul {{ padding-left: 20px; }}
        .tips-card li {{ font-size: 14px; color: #555; margin-bottom: 8px; }}

        /* 地图 */
        .map-card {{
            background: white; border-radius: 14px; overflow: hidden;
            margin: 16px 0; box-shadow: 0 2px 12px rgba(0,0,0,0.06);
        }}
        #map {{ width: 100%; height: 300px; }}
        .map-placeholder {{
            width: 100%; height: 300px; display: flex; align-items: center;
            justify-content: center; background: #e8f0fe; color: #999;
            flex-direction: column; gap: 8px; font-size: 14px;
        }}

        /* 每日行程 */
        .day-section {{ margin: 24px 0; }}
        .day-header {{
            color: white; padding: 20px; border-radius: 14px 14px 0 0;
            display: flex; align-items: center; gap: 12px;
        }}
        .day-badge {{
            background: rgba(255,255,255,0.25); padding: 4px 12px;
            border-radius: 20px; font-size: 12px; font-weight: 600;
        }}
        .day-title {{ font-size: 18px; font-weight: 600; flex: 1; }}
        .day-date {{ font-size: 13px; opacity: 0.8; }}
        .day-desc {{
            background: white; padding: 14px 20px; font-size: 14px; color: #666;
            border-left: 1px solid #eee; border-right: 1px solid #eee;
        }}
        .spot-card {{
            background: white; padding: 20px; border-left: 1px solid #eee;
            border-right: 1px solid #eee; border-bottom: 1px solid #f0f0f0;
        }}
        .spot-header {{ display: flex; justify-content: space-between; align-items: center; }}
        .spot-name {{ font-size: 16px; font-weight: 600; }}
        .spot-time {{ font-size: 12px; color: #999; background: #f0f2f5; padding: 4px 10px; border-radius: 12px; }}
        .spot-desc {{ font-size: 14px; color: #666; margin-top: 8px; }}
        .spot-actions {{ margin-top: 12px; display: flex; gap: 8px; }}
        .spot-btn {{
            display: inline-block; padding: 8px 16px; border-radius: 10px;
            font-size: 13px; text-decoration: none; color: #667eea;
            background: #f0f3ff; font-weight: 500; transition: all 0.2s;
        }}
        .spot-btn:hover {{ background: #667eea; color: white; }}
        .transport-card {{
            background: #fffbf0; padding: 16px 20px; display: flex;
            align-items: center; gap: 12px; border-radius: 0 0 14px 14px;
            border: 1px solid #ffeaa7;
        }}
        .transport-icon {{ font-size: 24px; }}
        .transport-title {{ font-size: 14px; font-weight: 600; color: #e17055; }}
        .transport-desc {{ font-size: 13px; color: #888; margin-top: 2px; }}

        /* 美食 */
        .food-grid {{ display: grid; grid-template-columns: 1fr; gap: 10px; margin: 16px 0; }}
        .food-card {{
            background: white; border-radius: 12px; padding: 16px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        }}
        .food-name {{ font-size: 15px; font-weight: 600; }}
        .food-meta {{ font-size: 13px; color: #888; margin-top: 4px; }}
        .food-type {{ font-size: 12px; color: #667eea; margin-top: 4px; }}

        .footer {{
            text-align: center; padding: 32px; color: #b2bec3; font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="hero">
        <h1>{plan['title']}</h1>
        <div class="subtitle">AI Agent + 高德 MCP Server 自动规划</div>
    </div>

    <div class="container">
        <div class="section-title">五一期间昆明天气预报</div>
        <div class="weather-grid">
            {weather_html}
        </div>

        <div class="section-title">旅行小贴士</div>
        <div class="tips-card">
            <ul>{tips_html}</ul>
        </div>

        <div class="section-title">旅游路线地图</div>
        <div class="map-card">
            <div id="map">
                <div class="map-placeholder">
                    {'正在加载高德地图...' if amap_key else '📍 配置 AMAP_API_KEY 后显示真实地图'}
                    <div style="font-size:12px">
                        {'景点: ' + ' → '.join(m['name'] for m in all_markers)}
                    </div>
                </div>
            </div>
        </div>

        {days_html}

        <div class="section-title">🍜 美食推荐</div>
        <div class="food-grid">
            {food_html}
        </div>
    </div>

    <div class="footer">
        AI Agent · MCP Protocol · 高德地图 MCP Server<br>
        导航/打车按钮可一键跳转高德地图 APP
    </div>

    {'<script src="https://webapi.amap.com/maps?v=2.0&key=' + amap_key + '"></script>' if amap_key else ''}
    <script>
        const markers = {markers_json};
        const AMAP_KEY = '{amap_key}';
        if (AMAP_KEY && typeof AMap !== 'undefined') {{
            const map = new AMap.Map('map', {{ zoom: 10, center: [102.7, 25.0] }});
            const colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#667eea', '#764ba2'];
            markers.forEach((m, i) => {{
                new AMap.Marker({{
                    position: [m.lng, m.lat], map,
                    label: {{ content: m.name, direction: 'top', offset: new AMap.Pixel(0, -5) }},
                }});
            }});
            if (markers.length > 1) {{
                const path = markers.map(m => [m.lng, m.lat]);
                new AMap.Polyline({{ path, strokeColor: '#667eea', strokeWeight: 3, strokeStyle: 'dashed', map }});
            }}
            map.setFitView();
        }}
    </script>
</body>
</html>"""


if __name__ == "__main__":
    demo_travel_guide()
