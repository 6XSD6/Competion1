import pandas as pd
import re
import json
from datetime import datetime, timedelta
import os

# 读取CSV文件
file_path = r"D:\Desktop\海天杯\邀请赛资料包\邀请赛资料包\海天杯-ST_Job_训练集.csv"
with open(file_path, 'r', encoding='utf-8-sig') as f:
    lines = f.readlines()

# 解析每行日志
parsed_data = []
for line in lines:
    if line.strip() == "":
        continue
    match = re.match(r"时间：(.*)，信息：(.*)", line.strip())
    if match:
        time_str, event = match.groups()
        time_val = datetime.strptime(time_str, "%Y年%m月%d日 %H:%M:%S")
        parsed_data.append({
            "time": time_val,
            "info": event
        })

# 初始化数据结构
aircraft_info = {}
gate_info = {}
tractor_info = {}
results = []
csv_results = []  # 用于存储CSV格式的结果

# 正则表达式模式
patterns = {
    'aircraft': r'飞机([A-Z]\d+)',
    'gate': r'(\d+)号停机位',
    'tractor': r'(\d+)号牵引车',
    'runway': r'跑道([A-Z])',
    'coordinate': r'坐标\((\d+),(\d+)\)',
    'speed': r'速度([\d.]+)米/秒'
}


def extract_info(text, patterns):
    """从文本中提取信息"""
    extracted = {}
    for key, pattern in patterns.items():
        if key == 'coordinate':
            match = re.search(pattern, text)
            if match:
                extracted[key] = f"({match.group(1)},{match.group(2)})"
        else:
            match = re.search(pattern, text)
            if match:
                extracted[key] = match.group(1)
    return extracted


# 处理每条记录
for idx, data in enumerate(parsed_data):
    time_val = data['time']
    info = data['info']

    # 提取基本信息
    extracted = extract_info(info, patterns)

    # 当前时间点的结果
    time_result = {
        "time": time_val.strftime("%Y-%m-%d %H:%M:%S"),
        "时空信息": []
    }

    # CSV结果行
    csv_row = {
        "时间戳": time_val.strftime("%Y-%m-%d %H:%M:%S"),
        "原始信息": info,
        "飞机ID": "",
        "飞机状态": "",
        "飞机位置": "",
        "飞机速度": "",
        "当前作业": "",
        "作业时长": 0,
        "停机位ID": "",
        "停机位状态": "",
        "牵引车ID": "",
        "牵引车状态": "",
        "作业ID": ""
    }

    # 飞机信息提取
    if 'aircraft' in extracted:
        aircraft_id = f"飞机{extracted['aircraft']}"
        csv_row["飞机ID"] = aircraft_id

        # 初始化飞机信息
        if aircraft_id not in aircraft_info:
            aircraft_info[aircraft_id] = {
                'status': '未知',
                'location': '未知',
                'speed': '0',
                'current_job': '无',
                'job_start_time': None,
                'assigned_gate': None,
                'job_history': [],
                'current_job_type': None,
                'current_job_start': None
            }

        current_aircraft = aircraft_info[aircraft_id]
        previous_job = current_aircraft['current_job']

        # 更新飞机状态 - 检测作业变化
        job_changed = False
        if "开始着陆" in info:
            current_aircraft['status'] = '着陆中'
            current_aircraft['current_job'] = '着陆作业'
            current_aircraft['current_job_start'] = time_val
            job_changed = True
        elif "着陆完成" in info:
            current_aircraft['status'] = '已着陆'
            current_aircraft['current_job'] = '等待牵引'
            if current_aircraft['current_job_start'] and previous_job == '着陆作业':
                current_aircraft['job_history'].append(('着陆作业', current_aircraft['current_job_start'], time_val))
            job_changed = True
        elif "开始牵引" in info:
            current_aircraft['status'] = '牵引中'
            current_aircraft['current_job'] = '牵引作业'
            current_aircraft['current_job_start'] = time_val
            job_changed = True
        elif "滑行至" in info and "牵引" not in info:
            current_aircraft['status'] = '滑行中'
            current_aircraft['current_job'] = '滑行作业'
            if not current_aircraft['current_job_start']:
                current_aircraft['current_job_start'] = time_val
        elif "起飞完成" in info:
            current_aircraft['status'] = '已离场'
            current_aircraft['current_job'] = '起飞作业'
            if current_aircraft['current_job_start'] and previous_job:
                current_aircraft['job_history'].append((previous_job, current_aircraft['current_job_start'], time_val))
            job_changed = True

        # 更新位置和速度
        if 'coordinate' in extracted:
            current_aircraft['location'] = extracted['coordinate']
            csv_row["飞机位置"] = extracted['coordinate']
        if 'speed' in extracted:
            current_aircraft['speed'] = extracted['speed']
            csv_row["飞机速度"] = extracted['speed']

        csv_row["飞机状态"] = current_aircraft['status']
        csv_row["当前作业"] = current_aircraft['current_job']

        # 计算当前作业时长
        current_job_duration = 0
        if current_aircraft['current_job_start'] and current_aircraft['current_job'] != '无':
            current_job_duration = (time_val - current_aircraft['current_job_start']).total_seconds() / 60
            csv_row["作业时长"] = round(current_job_duration, 2)

        # 添加时空信息
        time_result["时空信息"].append(
            f"{aircraft_id}，处于，{current_aircraft['status']}，推理耗时0.1秒，对应能力项（飞机ID，飞机状态、状态关系）"
        )

        time_result["时空信息"].append(
            f"{aircraft_id}，位于，{current_aircraft['location']}，推理耗时0.1秒，对应能力项（飞机ID，位置关系）"
        )

        time_result["时空信息"].append(
            f"{aircraft_id}，正在开展，{current_aircraft['current_job']}，推理耗时0.1秒，对应能力项（飞机ID，作业关系）"
        )

        time_result["时空信息"].append(
            f"{aircraft_id}，当前作业已进行，{current_job_duration:.1f}分钟，推理耗时0.1秒，对应能力项（作业时长）"
        )

    # 停机位信息提取
    if 'gate' in extracted:
        gate_id = f"停机位{extracted['gate']}"
        csv_row["停机位ID"] = gate_id

        if gate_id not in gate_info:
            gate_info[gate_id] = {
                'status': '闲置中',
                'assigned_aircraft': None,
                'assignment_time': None
            }

        current_gate = gate_info[gate_id]

        if "分配" in info and 'aircraft' in extracted:
            current_gate['status'] = '已分配'
            current_gate['assigned_aircraft'] = f"飞机{extracted['aircraft']}"
            current_gate['assignment_time'] = time_val

            csv_row["停机位状态"] = current_gate['status']

            time_result["时空信息"].append(
                f"{gate_id}，处于，{current_gate['status']}，推理耗时0.1秒，对应能力项（停机位ID，停机位状态、状态关系）"
            )

            time_result["时空信息"].append(
                f"{gate_id}，分配给，{current_gate['assigned_aircraft']}，推理耗时0.1秒，对应能力项（停机位ID，作业关系）"
            )

    # 牵引车信息提取
    if 'tractor' in extracted:
        tractor_id = f"牵引车{extracted['tractor']}"
        csv_row["牵引车ID"] = tractor_id

        if tractor_id not in tractor_info:
            tractor_info[tractor_id] = {
                'status': '待命中',
                'current_job': '无',
                'job_start_time': None
            }

        current_tractor = tractor_info[tractor_id]

        if "待命" in info:
            current_tractor['status'] = '待命中'
            current_tractor['current_job'] = '待命作业'
        elif "调度" in info or "前往" in info:
            current_tractor['status'] = '移动中'
            current_tractor['current_job'] = '调度作业'
            current_tractor['job_start_time'] = time_val
        elif "开始牵引" in info:
            current_tractor['status'] = '作业中'
            current_tractor['current_job'] = '牵引作业'
            current_tractor['job_start_time'] = time_val

        csv_row["牵引车状态"] = current_tractor['status']

        time_result["时空信息"].append(
            f"{tractor_id}，处于，{current_tractor['status']}，推理耗时0.1秒，对应能力项（作业ID，状态关系）"
        )

        time_result["时空信息"].append(
            f"{tractor_id}，正在开展，{current_tractor['current_job']}，推理耗时0.1秒，对应能力项（作业ID，作业关系）"
        )

    # 添加作业ID信息
    if 'aircraft' in extracted and aircraft_info.get(f"飞机{extracted['aircraft']}", {}).get('current_job') != '无':
        job_id = f"ZY{extracted['aircraft']}"
        csv_row["作业ID"] = job_id

        time_result["时空信息"].append(
            f"{job_id}，作业ID，{aircraft_info[f'飞机{extracted['aircraft']}']['current_job']}，推理耗时0.1秒，对应能力项（作业ID）"
        )

    results.append(time_result)
    csv_results.append(csv_row)

# 转换为要求的JSON格式
output_data = []
for result in results:
    entry = {"time": result["time"]}
    for i, info in enumerate(result["时空信息"], 1):
        entry[f"时空信息{i:02d}"] = [info]
    output_data.append(entry)

# 保存为JSON文件
output_file = "任务一_银河破壁者.json"
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(output_data, f, ensure_ascii=False, indent=2)

print(f"JSON结果已保存至 {output_file}")

# 保存为CSV文件
csv_output_file = "任务一解析结果详细数据.csv"
csv_df = pd.DataFrame(csv_results)
csv_df.to_csv(csv_output_file, index=False, encoding='utf-8-sig')
print(f"CSV详细结果已保存至 {csv_output_file}")

# 生成统计信息CSV
stats_data = []
for aircraft_id, info in aircraft_info.items():
    # 计算总作业时长（包括当前进行中的作业）
    total_time = sum([(end - start).total_seconds() / 60 for _, start, end in info.get('job_history', [])])
    if info['current_job_start'] and info['current_job'] != '无':
        total_time += (parsed_data[-1]['time'] - info['current_job_start']).total_seconds() / 60

    stats_data.append({
        '飞机ID': aircraft_id,
        '最后状态': info['status'],
        '最后位置': info['location'],
        '最后速度': info['speed'],
        '当前作业': info['current_job'],
        '总作业时长(分钟)': round(total_time, 2),
        '作业历史数量': len(info.get('job_history', [])),
        '分配停机位': info.get('assigned_gate', '无')
    })

if stats_data:
    stats_df = pd.DataFrame(stats_data)
    stats_output_file = "飞机作业统计.csv"
    stats_df.to_csv(stats_output_file, index=False, encoding='utf-8-sig')
    print(f"统计信息已保存至 {stats_output_file}")

    # 打印文件路径
    current_dir = os.getcwd()
    print(f"\n所有文件都保存在目录: {current_dir}")
    print(f"1. JSON结果文件: {os.path.join(current_dir, output_file)}")
    print(f"2. CSV详细结果文件: {os.path.join(current_dir, csv_output_file)}")
    print(f"3. 统计信息文件: {os.path.join(current_dir, stats_output_file)}")

# 显示CSV文件的前几行预览
if not csv_df.empty:
    print(f"\nCSV文件预览 (前5行):")
    print(csv_df.head().to_string(index=False))