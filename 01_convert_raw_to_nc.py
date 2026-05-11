# -*- coding: utf-8 -*-
"""
【脚本01】将 EK80 原始 RAW 文件转换为 NetCDF4/Zarr 格式
=============================================================
功能说明:
    echopype 的 open_raw 模块负责将 Simrad 仪器原始数据文件(.raw) 打开并解析，
    返回一个 EchoData 对象。转换后的数据可以保存为 Zarr 格式（推荐，支撑大文件
    分块读写）或 NetCDF4 格式。

    重要更新（v0.8+）：
    - open_raw() 直接返回 EchoData 对象，无需调用 convert 模块
    - Zarr 格式支持分块读写，是处理大文件（几十GB）的首选格式
    - 支持 CW（连续波）和 BB（宽带）两种模式

针对你的数据（200kHz CW 模式）:
    - EK80 单频 200kHz 通常是 CW 模式，不是 BB 模式
    - CW 模式下 waveform_mode="CW"，encode_mode="complex" 或 "power"

依赖:
    - echopype >= 0.11.1
    - zarr（用于 Zarr 格式存储，大文件必备）
    - xarray, dask

使用示例:
    python 01_convert_raw_to_nc.py
"""

# 导入标准库
import os
from pathlib import Path

# 导入 echopype 核心模块
# open_raw() 是新版 API 的入口点，直接返回 EchoData 对象
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# 输入目录：存放原始 RAW 文件
RAW_INPUT_DIR = PROJECT_ROOT / "raw_data"

# 输出目录：存放转换后的数据文件
CONVERTED_OUTPUT_DIR = PROJECT_ROOT / "converted_data"
CONVERTED_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 指定要处理的 RAW 文件和声呐型号
# ============================================================
# 示例：单文件处理（请根据实际情况修改文件名）
RAW_FILE = RAW_INPUT_DIR / "survey_example.raw"

# 声呐型号：EK80
SONAR_MODEL = "EK80"

# ============================================================
# 3. 打开 RAW 文件（解析为 EchoData 对象）
# ============================================================
sep = "=" * 60
print(f"{sep}")
print("【Step 1/7】 打开 RAW 文件并解析为 EchoData 对象")
print(f"{sep}")
print(f"原始文件: {RAW_FILE}")

# 检查文件是否存在
if not RAW_FILE.exists():
    raise FileNotFoundError(
        f"原始文件不存在: {RAW_FILE}\n"
        "请检查文件路径是否正确！"
    )

# 调用 echopype.open_raw() 打开 RAW 文件
# 参数说明:
#   raw_file     : 原始 .raw 文件路径（str 或 Path）
#   sonar_model  : 声呐型号，"EK80"（也支持 EK60、EK11、AZFP 等）
#
# 返回值:
#   ed           : EchoData 对象，这是 echopype v0.8+ 的核心数据结构
#                  包含原始回声数据以及所有仪器参数（元数据）
#                  支持懒加载，不会一次性将几十GB数据读入内存
ed = echopype.open_raw(str(RAW_FILE), sonar_model=SONAR_MODEL)

# 打印数据摘要，确认数据正常
print(f"\n文件打开成功！数据摘要:")
print(f"  - 换能器频率: {float(ed.frequency_nominal)/1000:.0f} kHz")
print(f"  - 总 Ping 数 : {ed.number_of_pings_relative or 'N/A'}")
print(f"  - 数据子组数 : {len(ed-beam_group_names)}")

# ============================================================
# 4. 保存为 Zarr 格式（推荐用于大文件）
# ============================================================
# Zarr 是一种支持分块存储和并行读写的数据格式
# 对于几十 GB 的 RAW 文件，Zarr 可以：
#   - 分块读写（每次只加载需要的部分，内存占用低）
#   - 支持并行处理（多个进程/线程同时读写不同块）
#   - 转换后的文件可断点续传（中断后可从上次位置继续）
#
# 如果数据量较小（< 5GB），也可以用 NetCDF4 格式（见下方注释）

ZARR_OUTPUT_PATH = CONVERTED_OUTPUT_DIR / "survey_example_raw.zarr"

print(f"\n正在保存为 Zarr 格式（分块存储，支撑大文件）...")
# to_zarr() 将 EchoData 保存为 Zarr 格式
# consolidated=True 会创建元数据索引，提高随机访问速度
ed.to_zarr(str(ZARR_OUTPUT_PATH), consolidated=True)
print(f"Zarr 数据已保存至: {ZARR_OUTPUT_PATH}")
print(f"  （后续处理可直接从 Zarr 加载，无需重新解析 RAW 文件）")

# ============================================================
# [可选] 保存为 NetCDF4 格式（如果不需要分块读写）
# ============================================================
# NC_OUTPUT_PATH = CONVERTED_OUTPUT_DIR / "survey_example_raw.nc"
# ed.to_netcdf(str(NC_OUTPUT_PATH))
# print(f"NetCDF4 数据已保存至: {NC_OUTPUT_PATH}")

print(f"{sep}\n")