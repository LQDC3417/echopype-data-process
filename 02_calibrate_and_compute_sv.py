# -*- coding: utf-8 -*-
"""
【脚本02】校准原始数据并计算体积后向散射强度 Sv
=============================================================
功能说明:
    echopype.calibrate.compute_Sv() 对原始回声数据进行科学校准，
    将回声强度转换为物理量：体积后向散射强度 Sv (dB re 1 m^-1)。
    Sv 是估算鱼类资源量的核心参数。

    本脚本使用新版 API（v0.8+）：
    - 从 Zarr 格式懒加载 EchoData（内存友好）
    - 支持 CW 和 BB 两种波形模式

针对你的数据（200kHz CW 模式）:
    - EK80 单频 200kHz 大概率是 CW（连续波）模式，不是 BB 模式
    - CW 模式参数：waveform_mode="CW"，encode_mode="complex"（或 "power"）
    - 如果仪器设置为"宽带"但实际发射单频，尝试 "BB" 模式

依赖:
    - echopype >= 0.11.1
    - zarr
    - xarray

使用示例:
    python 02_calibrate_and_compute_sv.py
"""

# 导入标准库
from pathlib import Path

# 导入 echopype 校准模块
import echopype.calibrate

# 导入 echopype 核心（EchoData 对象）
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# 上一步保存的 Zarr 文件路径
ZARR_PATH = PROJECT_ROOT / "converted_data" / "survey_example_raw.zarr"

# 校准后数据的输出路径
CALIBRATED_OUTPUT_DIR = PROJECT_ROOT / "calibrated_sv"
CALIBRATED_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 从 Zarr 文件懒加载 EchoData
# ============================================================
print("=" * 60)
print("【Step 2/7】 校准原始数据并计算 Sv")
print("=" * 60)
print(f"输入文件: {ZARR_PATH}")

if not ZARR_PATH.exists():
    raise FileNotFoundError(
        f"Zarr文件不存在: {ZARR_PATH}\n"
        "请先运行 01_convert_raw_to_nc.py 生成该文件！"
    )

# 从 Zarr 加载 EchoData 对象（懒加载，几十GB数据不会全部读入内存）
# 这个操作非常快，因为只是读取元数据和索引
ed = echopype.open_raw(str(ZARR_PATH), sonar_model="EK80")

print(f"EchoData 加载成功!")
print(f"  - 换能器频率: {float(ed.frequency_nominal)/1000:.0f} kHz")
print(f"  - Ping 数: {ed.number_of_pings_relative}")

# ============================================================
# 3. 判断波形模式（关键！选错会报错）
# ============================================================
# EK80 的 200kHz 换能器可能是 CW 模式或 BB 模式，取决于调查设置
# 判断方法：
#   - 查看 XML 文件中的 "Transducer type"：CWDM 或 BAMS = BB 模式
#   - 一般水深勘测用 CW 模式，精细资源评估用 BB 模式
#   - 如果不确定，先试 CW 模式，报错再换 BB 模式

# 你的数据是 200kHz，通常是 CW 模式（连续波）
# 尝试用 CW 模式，如果报错会提示你用 BB 模式
WAVEFORM_MODE = "CW"    # "CW" 连续波 或 "BB" 宽带
ENCODE_MODE = "complex"  # CW 模式用 "complex"（复数采样）或 "power"（功率）

# ============================================================
# 4. 计算 Sv（体积后向散射强度）
# ============================================================
# echopype.calibrate.compute_Sv() 是校准的核心函数
#
# 参数说明:
#   ed              : EchoData 对象（来自 open_raw 或从 Zarr 加载）
#   waveform_mode   : 波形模式
#                     "CW"（Continuous Wave，连续波）  - 单频脉冲
#                     "BB"（Broadband，宽带，v0.11+ 也支持 "FM"） - 调频脉冲
#   encode_mode     : 数据编码格式，必须与实际存储格式匹配
#                     "complex"（复数）- 多数 EK80 CW/BB 数据
#                     "power"（功率） - 老式仪器或特定设置
#
# 返回值:
#   ds_sv           : xarray.Dataset，包含 Sv 和校准参数
#                     数据量通常比原始数据小（校准后去掉了冗余参数）

print(f"\n正在计算 Sv (waveform_mode={WAVEFORM_MODE}, encode_mode={ENCODE_MODE})...")
print(f"  （几十 GB 文件请耐心等待，Zarr 格式会分块处理，内存占用低）")

ds_sv = echopype.calibrate.compute_Sv(
    ed,
    waveform_mode=WAVEFORM_MODE,
    encode_mode=ENCODE_MODE
)

# ============================================================
# 5. 查看 Sv 数据的基本统计信息
# ============================================================
print(f"\nSv 计算完成！数据摘要:")
print(f"  - Sv 范围: {float(ds_sv['Sv'].min()):.2f} ~ {float(ds_sv['Sv'].max()):.2f} dB re 1 m^-1")
print(f"  - 数据维度: ping_time={ds_sv.sizes.get('ping_time','N/A')}, "
      f"range_bin={ds_sv.sizes.get('range_bin','N/A')}")

# ============================================================
# 6. 保存校准后的数据
# ============================================================
# 保存为 Zarr 格式（支持分块读写，适合大文件）
SV_ZARR_PATH = CALIBRATED_OUTPUT_DIR / "survey_example_Sv.zarr"
ds_sv.to_zarr(str(SV_ZARR_PATH), consolidated=True, mode="w")
print(f"\n校准后 Sv 数据已保存（Zarr 格式）: {SV_ZARR_PATH}")

# 同时保存一份 NetCDF4（方便用其他工具查看）
SV_NC_PATH = CALIBRATED_OUTPUT_DIR / "survey_example_Sv.nc"
ds_sv.to_netcdf(
    str(SV_NC_PATH),
    format="NETCDF4",
    engine="netcdf4",
    encoding={"Sv": {"zlib": True, "complevel": 4}}
)
print(f"校准后 Sv 数据已保存（NetCDF4 格式）: {SV_NC_PATH}")
print("=" * 60 + "\n")