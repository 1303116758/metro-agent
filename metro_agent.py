
from openai import OpenAI
import json
import pandas as pd

# ========== 1. 配置 ==========
MODEL = "deepseek-flash"
MAX_TOKENS = 1500
MAX_ITER = 5
STATIONS_CSV = "data/stations.csv"
COMMUNITIES_CSV = "data/communities.csv"

# ========== 2. 工具实现 ==========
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
            args = json.loads(ct.function.arguments)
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
    answer = run_agent("番禺广场站和体育西路站，哪个更像居住区？")
    print(f"\n✅ 最终答案：{answer}")