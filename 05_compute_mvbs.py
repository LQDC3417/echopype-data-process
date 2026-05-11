# -*- coding: utf-8 -*-
"""
【脚本05】计算平均体积后向散射强度（MVBS）
=============================================================
功能说明:
    MVBS（Mean Volume Backscattering Strength，平均体积后向散射强度）
    是鱼类资源量评估中最常用的回声积分指标。将多个 Ping 的 Sv 数据
    在水平和垂直方向做平均，得到代表水体散射强度的二维分布图。

    从 echopype v0.11 起，get_MVBS 位于 echopype.commongrid 模块，
    支持多种平均算法。

依赖:
    - echopype >= 0.11.1

使用示例:
    python 05_compute_mvbs.py
"""

# 导入标准库
from pathlib import Path

# 导入 echopype 通用网格模块（v0.11+ 的 MVBS 在这里）
import echopype.commongrid

# 导入 echopype 核心
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# 输入数据路径（使用清洗后的数据；如果是 BB 模式可换成脉冲压缩后的数据）
CLEAN_ZARR_PATH = PROJECT_ROOT / "cleaned_noise_removed" / "survey_example_clean.zarr"

# MVBS 结果输出路径
MVBS_OUTPUT_DIR = PROJECT_ROOT / "mvbs_results"
MVBS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 加载数据
# ============================================================
print("=" * 60)
print("【Step 5/7】 计算平均体积后向散射强度（MVBS）")
print("=" * 60)
print(f"输入文件: {CLEAN_ZARR_PATH}")

if not CLEAN_ZARR_PATH.exists():
    raise FileNotFoundError(
        f"清洗后数据不存在: {CLEAN_ZARR_PATH}\n"
        "请先运行 03_remove_noise.py！"
    )

ds_input = echopype.open_raw(str(CLEAN_ZARR_PATH), sonar_model="EK80")
print(f"数据加载成功!")
print(f"  - 数据维度: ping_time={ds_input.sizes.get('ping_time','N/A')}, "
      f"range_bin={ds_input.sizes.get('range_bin','N/A')}")

# ============================================================
# 3. 配置 MVBS 计算参数
# ============================================================
# 这些参数决定 MVBS 的空间分辨率
#
#   ping_num     : 水平方向平均窗口（Ping 数）
#                  值越大，水平分辨率越低（平均的 Ping 更多），
#                  但信噪比越高，适合探测整体分布
#                  推荐:
#                    船速 2-3 节: 10-20
#                    船速 4-5 节: 20-50
#                    船速 >5 节: 50-100
#
#   range_bin    : 垂直方向平均间隔（米）
#                  值越大，垂直分辨率越低，但信噪比越高
#                  推荐:
#                    浅水（水深<30m）: 1-2 m
#                    中等水深: 5 m
#                    深水: 10 m

PING_NUM = 10       # 水平方向平均窗口（Ping 数）
RANGE_BIN = 5       # 垂直方向平均间隔（米）

# ============================================================
# 4. 计算 MVBS
# ============================================================
# echopype.commongrid.compute_MVBS() 是计算 MVBS 的函数
# （v0.11+ 从 echopype.process 移至 echopype.commongrid）
#
# 计算逻辑:
#   (1) 将 Sv 从 dB 转换为线性功率（10^(Sv/10)）
#   (2) 按 ping_num 和 range_bin 分块求平均
#   (3) 将平均后的线性功率转回 dB（10*log10(平均功率)）
#
# 参数说明:
#   ds_input     : 输入的 Sv 数据集（xarray.Dataset）
#   ping_num     : 时间（水平）方向的平均窗口（Ping 数）
#   range_bin    : 距离（垂直）方向的平均间隔（米）
#   method       : 平均算法
#                  "mean"（默认）：算术平均，最常用
#                  "sum"：累加，用于某些特定的资源量估算方法
#
# 返回值:
#   mvbs         : MVBS 数据集，维度已降采样

print(f"\n正在计算 MVBS（ping_num={PING_NUM}, range_bin={RANGE_BIN}m）...")
print(f"  （大文件分块处理中，请耐心等待）")

mvbs = echopype.commongrid.compute_MVBS(
    ds_input,
    ping_num=PING_NUM,
    range_bin=RANGE_BIN,
    method="mean"
)

print(f"\nMVBS 计算完成!")
print(f"  - MVBS 网格: ping_time={mvbs.sizes.get('ping_time','N/A')}, "
      f"range_bin={mvbs.sizes.get('range_bin','N/A')}")
print(f"  - MVBS 范围: {float(mvbs['Sv'].min()):.2f} ~ {float(mvbs['Sv'].max()):.2f} dB re 1 m^-1")

# ============================================================
# 5. 保存 MVBS 结果
# ============================================================
MVBS_ZARR_PATH = MVBS_OUTPUT_DIR / "survey_example_MVBS.zarr"
mvbs.to_zarr(str(MVBS_ZARR_PATH), consolidated=True, mode="w")
print(f"\nMVBS 结果已保存（Zarr 格式）: {MVBS_ZARR_PATH}")

MVBS_NC_PATH = MVBS_OUTPUT_DIR / "survey_example_MVBS.nc"
mvbs.to_netcdf(
    str(MVBS_NC_PATH),
    format="NETCDF4",
    engine="netcdf4",
    encoding={"Sv": {"zlib": True, "complevel": 4}}
)
print(f"MVBS 结果已保存（NetCDF4 格式）: {MVBS_NC_PATH}")
print("=" * 60 + "\n")