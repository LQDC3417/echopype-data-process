# -*- coding: utf-8 -*-
"""
【脚本04】脉冲压缩（仅 BB 宽带模式数据适用）
=============================================================
功能说明:
    脉冲压缩（Pulse Compression）仅适用于 EK80 宽带（Broadband/FM）模式数据。
    它将调频扫频信号（Chirp）压缩为窄脉冲，提升距离分辨率。

    ============================================================
    ⚠️  重要提醒（针对你的 200kHz CW 数据）：
    ============================================================
    如果你的数据是 CW（连续波）模式，则【不需要】执行此步骤！
    跳过此脚本，直接运行 05_compute_mvbs.py

    如何判断：
    - CW 模式：发射单频脉冲，XML 中 "WaveformMode" = "CW"
    - BB 模式：发射调频扫频，XML 中 "WaveformMode" = "BB" 或 "FM"
    - 通常资源调查 200kHz 用 CW 模式，精细研究用 BB 模式

依赖:
    - echopype >= 0.11.1

使用示例:
    python 04_pulse_compression.py  # 仅 BB 模式数据需要
"""

# 导入标准库
from pathlib import Path

# 导入 echopype 处理模块
import echopype.process

# 导入 echopype 核心
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# 清洗后的数据路径
CLEAN_ZARR_PATH = PROJECT_ROOT / "cleaned_noise_removed" / "survey_example_clean.zarr"

# 脉冲压缩后的输出路径
PC_OUTPUT_DIR = PROJECT_ROOT / "pulse_compressed"
PC_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 加载数据
# ============================================================
print("=" * 60)
print("【Step 4/7】 脉冲压缩（BB 模式数据）")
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
# 3. 重要提示
# ============================================================
print("\n" + "!" * 60)
print("【重要提示】")
print("!" * 60)
print("脉冲压缩仅适用于 BB（宽带/FM）模式数据！")
print("如果你的 200kHz 数据是 CW 模式（单频脉冲），")
print("请【不要】运行此脚本，跳过直接运行 05_compute_mvbs.py")
print("!" * 60)

# ============================================================
# 4. 执行脉冲压缩
# ============================================================
# echopype.process.pulse_compression() 是脉冲压缩函数
#
# 原理:
#   EK80 BB 模式发射线性调频信号（LFM）
#   频率随时间线性变化（如 180 -> 260 kHz）
#   脉冲压缩在频域做匹配滤波，将整个扫频带宽压缩为窄脉冲
#   等效脉冲宽度 = 1 / 信号带宽
#   例如 80kHz 带宽 -> 等效脉冲约 12.5 微秒 -> 距离分辨率约 1cm
#
# 参数说明:
#   ds_clean     : 噪声剔除后的 Sv 数据集
#                  【重要】必须是 BB 模式数据，CW 模式会报错
#
# 返回值:
#   ds_pc        : 脉冲压缩后的数据集，距离分辨率提升

print("\n正在进行脉冲压缩（这可能需要较长时间）...")
ds_pc = echopype.process.pulse_compression(ds_clean)

print(f"\n脉冲压缩完成!")
print(f"  - 压缩后距离单元数: {ds_pc.sizes.get('range_bin','N/A')}")
print(f"  - 较压缩前: {ds_clean.sizes.get('range_bin','N/A')}")

# ============================================================
# 5. 保存压缩后的数据
# ============================================================
PC_ZARR_PATH = PC_OUTPUT_DIR / "survey_example_pc.zarr"
ds_pc.to_zarr(str(PC_ZARR_PATH), consolidated=True, mode="w")
print(f"\n脉冲压缩数据已保存（Zarr 格式）: {PC_ZARR_PATH}")
print("=" * 60 + "\n")