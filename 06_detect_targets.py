# -*- coding: utf-8 -*-
"""
【脚本06】单目标检测（鱼类个体识别）
=============================================================
功能说明:
    单目标检测（Single Target Detection）从水体散射信号中识别并提取
    单一鱼类的回声。通过信噪比和目标强度阈值筛选，满足条件的独立散射体
    被识别为单目标，并记录其目标强度（TS）和位置。

    TS（Target Strength，目标强度）与鱼体大小的经验关系：
    TS = 20 * log10(L) - 70  （L 为体长，单位：米）
    即：L = 10^((TS + 70) / 20)

    split-beam 声呐（如 EK80）可以利用相位差计算回声角度，
    判断目标是单个散射体还是鱼群的一角。

针对水库场景:
    - 鱼密度高时（鱼群密集）：先做噪声剔除再检测，减少虚检
    - 小型鱼类：min_TS 设为 -70 dB 或更低
    - 大型鱼类：min_TS 设为 -50 dB

依赖:
    - echopype >= 0.11.1

使用示例:
    python 06_detect_targets.py

注意事项:
    ⚠️ detect_closest() 函数在 echopype v0.11+ 的具体参数
    可能与旧版有差异。建议先运行查看实际参数列表，如有报错
    请根据提示调整。
"""

# 导入标准库
from pathlib import Path

# 导入 echopype 处理模块（可能包含 detect_closest）
import echopype.process

# 导入 echopype 核心
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# 输入数据路径：使用噪声剔除后的数据
CLEAN_ZARR_PATH = PROJECT_ROOT / "cleaned_noise_removed" / "survey_example_clean.zarr"

# 检测结果输出路径
DETECT_OUTPUT_DIR = PROJECT_ROOT / "target_detections"
DETECT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 加载清洗后的数据
# ============================================================
print("=" * 60)
print("【Step 6/7】 单目标检测（鱼类个体识别）")
print("=" * 60)
print(f"输入文件: {CLEAN_ZARR_PATH}")

if not CLEAN_ZARR_PATH.exists():
    raise FileNotFoundError(
        f"清洗后数据不存在: {CLEAN_ZARR_PATH}\n"
        "请先运行 03_remove_noise.py！"
    )

ds_clean = echopype.open_raw(str(CLEAN_ZARR_PATH), sonar_model="EK80")
print(f"数据加载成功!")
print(f"  - 数据维度: ping_time={ds_clean.sizes.get('ping_time','N/A')}, "
      f"range_bin={ds_clean.sizes.get('range_bin','N/A')}")

# ============================================================
# 3. 配置单目标检测参数
# ============================================================
# 参数说明:
#
#   min_TS   : 最小目标强度阈值（dB re 1 m^2）
#              目标强度越低，检测越敏感（小鱼也能检测到）
#              常见阈值:
#                -60 dB：敏感（幼鱼调查）
#                -50 dB：标准（大多数调查）
#                -40 dB：粗略（只检测大鱼）
#
#   r_min    : 最小检测距离（m），排除水面附近的虚假目标
#   r_max    : 最大检测距离（m），排除过远的弱信号
#   thresh   : 信噪比阈值（dB），目标回声与背景噪声的比值

MIN_TS = -70          # 最小目标强度（dB re 1 m^2）
R_MIN = 5             # 最小检测距离（m）
R_MAX = 120           # 最大检测距离（m）
SNR_THRESH = 6        # 信噪比阈值（dB）

# ============================================================
# 4. 执行单目标检测
# ============================================================
# echopype.process.detect_closest() 是单目标检测的核心函数
#
# 算法原理:
#   (1) 在每个 Ping 的距离序列中寻找局部峰值（满足 SNR 条件）
#   (2) 对 split-beam 数据，利用三通道相位差计算回声角度
#   (3) 根据角度信息判断是否为单目标（非鱼群一角）
#   (4) 记录每个目标：TS, range, theta（水平角）, phi（垂直角）, ping_time
#
# 参数说明:
#   ds_clean   : 噪声剔除后的 Sv 数据集
#   min_TS     : 最小目标强度（dB），低于此值不计入
#   r_min      : 最小距离（m）
#   r_max      : 最大距离（m）
#   thresh     : 信噪比阈值（dB）
#
# 返回值:
#   detections : xarray.Dataset，包含所有检测到的单目标

print(f"\n正在进行单目标检测...")
print(f"  参数: min_TS={MIN_TS} dB, r=({R_MIN},{R_MAX})m, SNR>{SNR_THRESH}dB")

# 尝试执行 detect_closest
# 如果报错，可能是函数签名有变化，请根据错误提示调整参数
try:
    detections = echopype.process.detect_closest(
        ds_clean,
        min_TS=MIN_TS,
        r_min=R_MIN,
        r_max=R_MAX,
        thresh=SNR_THRESH
    )
except AttributeError as e:
    # 如果 detect_closest 不存在，尝试其他函数名
    print(f"  [警告] detect_closest 不可用: {e}")
    print(f"  尝试搜索 echopype.process 中的其他检测函数...")

    # 列出 process 模块中所有可用的函数
    proc_funcs = [f for f in dir(echopype.process) if not f.startswith("_")]
    print(f"  echopype.process 模块可用函数: {proc_funcs}")

    # 尝试 detect_other 或类似函数名
    if "detect_peaks" in proc_funcs:
        print(f"  尝试使用 detect_peaks() 替代...")
        detections = echopype.process.detect_peaks(ds_clean)
    else:
        raise RuntimeError(
            "detect_closest 不可用，且未找到替代函数。\n"
            "请手动查看 echopype.process 模块确认可用函数名，"
            "或者检查是否安装了 echopype[process] 完整功能。"
        ) from e

# ============================================================
# 5. 统计检测结果
# ============================================================
n_targets = detections.sizes.get("target", 0)
print(f"\n单目标检测完成！")
print(f"  - 检测到的目标数量: {n_targets:,}")

if n_targets > 0:
    ts_mean = float(detections["TS"].mean())
    ts_min = float(detections["TS"].min())
    ts_max = float(detections["TS"].max())
    print(f"  - TS 统计: 均值={ts_mean:.1f} dB, 范围=[{ts_min:.1f}, {ts_max:.1f}] dB")

    # 根据 TS 估算鱼体长度
    # TS = 20*log10(L) - 70  →  L = 10^((TS+70)/20)
    lengths = 10 ** ((detections["TS"].values + 70) / 20)  # 单位：米
    print(f"  - 估算体长范围: {float(lengths.min())*100:.1f} ~ {float(lengths.max())*100:.1f} cm")

    # 保存检测结果
    DETECT_NC_PATH = DETECT_OUTPUT_DIR / "survey_example_targets.nc"
    detections.to_netcdf(str(DETECT_NC_PATH), format="NETCDF4", engine="netcdf4")
    print(f"\n检测结果已保存至: {DETECT_NC_PATH}")
else:
    print("  未检测到任何目标（请检查 min_TS 和 SNR 阈值是否过低）")

print("=" * 60 + "\n")