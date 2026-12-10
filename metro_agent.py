
from openai import OpenAI
import json
import pandas as pd
import sqlite3
import os
from datetime import datetime

# ========== 1. 配置 ==========
MODEL = "deepseek-flash"
MAX_TOKENS = 4000
MAX_ITER = 5
STATIONS_CSV = "data/stations.csv"
COMMUNITIES_CSV = "data/communities.csv"
DB_PATH= "data/metro.db"


# ========== 2. 工具实现 ==========
# 只允许以 SELECT 开头
ALLOWER_PREFIX = "SELECT"

# 出现这些词就拒绝（防误操作和恶意）
FORBIDDEN = ["DROP","DELETE","UPDATE","INSERT","ALTER","CREATE","REPLACE","TRUNCATE"]

# 最多50行
MAX_ROWS=50

def save_report(question,answer):
    """把一次分析保存成 Markdown 文件，返回保存路径。"""
    # ① 目录不存在就建（exist_ok=True 避免"已存在"报错）
    os.makedirs("report",exist_ok=True)

    #② 文件名只用时间戳，不掺任何外部输入
    ts=datetime.now().strftime("%Y%m%d%H%M%S_%f") # 精确到微秒，避免同秒覆盖
    路径=f"report/{ts}.md"

    # ③ 写文件，必须指定 UTF-8
    with open(路径,"w",encoding="utf-8") as f:
        f.write(f"# {question}\n\n{answer}\n")

    return f"已保存，文件名：{路径}"



def query_db(sql):
    """执行一条 SELECT 查询，返回结果表格的文本。不安全的语句一律拒绝。"""
    s=sql.strip()

    # 白名单
    if not s.upper().startswith(ALLOWER_PREFIX):
        return "错误：只允许执行 SELECT 查询。"

    # 黑名单
    upper = s.upper()
    for bad in FORBIDDEN:
        if bad in upper:
            return f"错误：语句中包含被禁止的关键字 {bad},拒绝执行。"

    # 执行+异常处理
    conn=sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql(sql,conn)
    except Exception as e:
        return f"SQL 执行失败：{e}"
    finally:
        conn.close()

    # 空结果
    if df.empty:
        return "查询结果为空"

    # 行数上限
    if len(df)>MAX_ROWS:
        df=df.head(MAX_ROWS)
        提示 = f"(结果超过{MAX_ROWS})行，只显示前{MAX_ROWS}行）"
    else:
        提示 = ""

    # 转成文本表格
    return df.to_string(index=False)+"\n"+提示

def get_community_stats(station):
    df=pd.read_csv(COMMUNITIES_CSV)
    key=station.strip().removesuffix("站")
    hit=df[df["所属站点"]==key]

    if hit.empty:
        all_stations="、".join(df["所属站点"].unique())
        return f"没找到({station})周边小区，有数据的站点：{all_stations}"

    小区数=len(hit)
    总户数=hit["户数"].sum()
    均价=round(hit["挂牌均价"].mean())
    最近=hit["直线距离m"].min()

    return f"{key}站周边{小区数}个小区，共{总户数}户，平均挂牌均价{均价}元/㎡，最近小区距站{最近}米"

def get_station_info(station):
    df=pd.read_csv(STATIONS_CSV)
    key = station.strip().removesuffix("站")
    hit = df[df["站点"] == key]
    if hit.empty:
        all_stations = "、".join(df["站点"])
        return f"没找到「{station}」。可用的站点有：{all_stations}"
    行=hit.iloc[0]
    return f"{行['站点']}，{行['线路']}，{行['所属区']}，日均客流 {行['日均客流']} 人"

def get_station_profile(station):
    df1=pd.read_csv(COMMUNITIES_CSV)
    df2=pd.read_csv(STATIONS_CSV)
    key=station.strip().removesuffix("站")
    hit1=df1[df1["所属站点"]==key]
    hit2=df2[df2["站点"]==key]
    if hit1.empty :
        all_stations = "、".join(df1["所属站点"].unique())
        return f"文件：communities.csv中没找到({station})周边小区，有数据的站点：{all_stations}"
    elif hit2.empty :
        all_stations = "、".join(df2["站点"])
        return f"文件：stations.csv中没找到「{station}」。可用的站点有：{all_stations}"
    小区数 = len(hit1)
    总户数 = hit1["户数"].sum()
    均价 = round(hit1["挂牌均价"].mean())
    最近 = hit1["直线距离m"].min()
    行=hit2.iloc[0]
    客流户数比=round(行['日均客流']/总户数,1)
    if 客流户数比 > 100:
        判读 = "强目的地型：大量人流来此工作/换乘，居住功能弱"
    elif 客流户数比 > 20:
        判读 = "偏目的地型：客流明显超过本地居民出行量"
    elif 客流户数比 > 5:
        判读 = "相对平衡"
    else:
        判读 = "强居住型：客流主要来自本地居民出行"
    return (
        f"{key}站（{行['线路']}，{行['所属区']}）\n"
        f"- 日均客流：{行['日均客流']} 人\n"
        f"- 周边小区：{小区数} 个，共 {总户数} 户\n"
        f"- 平均挂牌均价：{均价} 元/㎡，最近小区 {最近} 米\n"
        f"- 客流/户数比：{客流户数比}\n"
        f"- 判读：{判读}"
    )


def get_time(city):
    return f"{city}现在是下午 3 点"

def get_weather(city):
    return f"{city}现在晴，26 度"

# ========== 3. 工具说明书 ==========
TOOLS=[
    {
    "type":"function",
    "function":{
        "name":"get_time",
        "description":"查询某个城市当前的实时时间。",
        "parameters":{
            "type":"object",
            "properties":{
                "city":{"type":"string"},
            },
            "required":["city"],
            "additionalProperties":False
        }
    }
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询某个城市当前的实时天气。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string"},
                },
                "required": ["city"],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name":"get_station_info",
            "description":"查询某个站点日均客流。",
            "parameters":{
                "type":"object",
                "properties":{
                    "station":{"type":"string"},
                },
                "required":["station"],
                "additionalProperties":False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name":"get_community_stats",
            "description":"查询某个地铁站周边小区的居住情况：小区数量、总户数、平均挂牌均价、最近小区距离。",
            "parameters":{
                "type":"object",
                "properties":{"station":{"type":"string"}},
                "required":["station"],
                "additionalProperties":False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name":"get_station_profile",
            "description":"查询某个地铁站的完整画像：日均客流、周边小区数、总户数、平均挂牌均价、客流与户数之比及其功能判读（目的地型/居住型）。当需要判断站点功能定位时使用。",
            "parameters":{
                "type":"object",
                "properties":{"station":{"type":"string"}},
                "required":["station"],
                "additionalProperties":False
            }
        }
    },
    {
        "type": "function",
        "function":{
            "name":"query_db",
            "description":"执行一条 SQLite 查询语句（只允许 SELECT）。数据库有两张表：stations(站点, 线路, 所属区, 日均客流) 和 communities(小区, 所属站点, 直线距离m, 户数, 挂牌均价)。当需要聚合统计、跨表关联、或现有工具无法回答的问题时使用。",
            "parameters":{
                "type":"object",
                "properties":{"sql":{"type":"string"}},
                "required":["sql"],
                "additionalProperties":False
            }
        }
    },
    {
        "type": "function",
        "function":{
            "name":"save_report",
            "description":("把一次分析结果保存成Markdown文件，返回保存路径"
            "只在用户明确要求'保存'、'导出'、'生成报告文件'时使用"
            "不用主动调用"),
            "parameters":{
                "type":"object",
                "properties":{
                    "question":{"type":"string","description":"这次分析的问题"},
                    "answer":{"type":"string","description":"要保存的分析内容"},
                },
                "required":["question","answer"],
                "additionalProperties":False
            }
        }
    }

]

# ========== 4. 分发器 ==========
def execute_tool(name,args):
    """工具名 + 参数 → 执行 → 返回文字结果。不认识的名字返回错误信息。"""
    try:
        if name == "get_time":
            result = get_time(args["city"])
        elif name == "get_weather":
            result = get_weather(args["city"])
        elif name == "get_station_info":
            result = get_station_info(args["station"])
        elif name == "get_community_stats":
            result = get_community_stats(args["station"])
        elif name == "get_station_profile":
            result = get_station_profile(args["station"])
        elif name == "query_db":
            result = query_db(args["sql"])
        elif name == "save_report":
            result = save_report(args["question"],args["answer"])
        else:
            result = f"错误：不支持的工具{name}"
    except Exception as e:
        result = f"工具执行失败:{e}"
    return result

# ========== 5. 主循环 ==========
def run_agent(question,verbose=True):
    """输入问题，跑 ReAct 循环，返回最终答案。"""
    client=OpenAI(base_url="https://api.deepseek.com")
    messages=[{"role":"user","content":question}]

    for step in range(MAX_ITER):
        if verbose:
            print(f"\n[step {step}]")
        r = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            max_tokens=MAX_TOKENS,
            tools=TOOLS
        )

        msg = r.choices[0].message

        if not msg.tool_calls:
            if msg.content:
                return msg.content
            return f"模型没给答案(finish_reason={r.choices[0].finish_reason})"
        messages.append(msg.model_dump(exclude_none=True))

        for ct in msg.tool_calls:
            name = ct.function.name
            try:
                args = json.loads(ct.function.arguments)
            except json.JSONDecodeError as e:
                result = f"工具参数解析失败（可能是输出被截断）：{e}"
                print(f"  ⚠️ {name} 参数解析失败：{e}")
                messages.append({  # ⚠️ 关键：即使失败也要回填
                    "role": "tool",
                    "tool_call_id": ct.id,
                    "content": result,
                })
                continue
            result = execute_tool(name, args)
            if verbose:
                print(f"  调用 {name}({args})")
                print(f"  → {result}")
            messages.append({
                "role": "tool",
                "tool_call_id": ct.id,
                "content": result,
            })

    return "⚠️ 达到最大轮数仍未得出结论"

# ========== 6. 入口 ==========
if __name__ == "__main__":
    answer = run_agent("番禺广场站和体育西路站，哪个更像居住区？先分析，然后把结果保存成报告文件。")
    print(f"\n✅ 最终答案：{answer}")