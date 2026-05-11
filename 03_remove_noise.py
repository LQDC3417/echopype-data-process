# -*- coding: utf-8 -*-
"""
【脚本03】剔除数据中的环境噪声和虚假回声
=============================================================
功能说明:
    echopype.clean.remove_noise() 通过局部噪声估计识别并标记噪声回声。
    它在数据中寻找信噪比低于局部背景水平的区域，将其替换为 NaN。

    噪声估计逻辑：
    - 在每个 ping 的距离序列上，用邻域（range_sample_num 个距离单元）
      估计局部背景噪声水平
    - 在距离方向上，用邻域（ping_num 个 ping）估计时间维噪声水平
    - 信噪比低于局部噪声水平的回声被判定为噪声

针对水库环境的建议:
    - 水面气泡噪声（风浪/船舶）：range_sample_num 设大一些（40-50）
    - 底部混响：ping_num 设大一些（10-20）以平滑时域噪声
    - 目标偏弱的水库：noise_estimate_flag=True 查看估计效果再调整

依赖:
    - echopype[clean] >= 0.11.1

使用示例:
    python 03_remove_noise.py
"""

# 导入标准库
from pathlib import Path

# 导入 echopype 清洗模块
import echopype.clean

# 导入 echopype 核心
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# 上一步校准后的 Sv Zarr 路径
SV_ZARR_PATH = PROJECT_ROOT / "calibrated_sv" / "survey_example_Sv.zarr"

# 噪声剔除后的输出路径
CLEAN_OUTPUT_DIR = PROJECT_ROOT / "cleaned_noise_removed"
CLEAN_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 加载 Sv 数据
# ============================================================
print("=" * 60)
print("【Step 3/7】 剔除噪声回声")
print("=" * 60)
print(f"输入文件: {SV_ZARR_PATH}")

if not SV_ZARR_PATH.exists():
    raise FileNotFoundError(
        f"Sv Zarr文件不存在: {SV_ZARR_PATH}\n"
        "请先运行 02_calibrate_and_compute_sv.py！"
    )

# 懒加载 Sv 数据集
ds_sv = echopype.open_raw(str(SV_ZARR_PATH), sonar_model="EK80")
print(f"数据加载成功!")
print(f"  - 数据维度: ping_time={ds_sv.sizes.get('ping_time','N/A')}, "
      f"range_bin={ds_sv.sizes.get('range_bin','N/A')}")

# ============================================================
# 3. 配置噪声剔除参数
# ============================================================
# 重要参数说明（来自 echopype 官方文档）:
#
#   range_sample_num : 在距离方向上估计噪声的邻域窗口大小（距离单元数）
#                      值越大，噪声估计越平滑，但可能过度标记弱目标
#                      建议: 20-50，默认 30
#
#   ping_num         : 在时间（ping）方向上估计噪声的邻域窗口大小（ping 数）
#                      值越大，时间维噪声估计越稳定
#                      建议: 3-10，默认 5
#
#   noise_estimate_flag : 是否将噪声估计值保存为一个新变量（用于调试和验证）
#                         设为 True 可以查看噪声估计的效果
#
# 水库场景推荐参数:
#   - 浅水（水深<30m，有强底部混响）: range_sample_num=50, ping_num=10
#   - 中等水深（30-80m）: range_sample_num=30, ping_num=5
#   - 深水（>80m）: range_sample_num=20, ping_num=3

RANGE_SAMPLE_NUM = 30     # 距离方向邻域窗口（距离单元数）
PING_NUM = 5              # 时间方向邻域窗口（Ping 数）
NOISE_ESTIMATE_FLAG = True  # 保存噪声估计值，方便调试

# ============================================================
# 4. 执行噪声剔除
# ============================================================
# echopype.clean.remove_noise() 是噪声剔除的核心函数
#
# 算法原理:
#   (1) 对每个距离单元，用前后 range_sample_num 个距离单元的
#       回声强度中位数作为该位置的局部背景噪声估计
#   (2) 对每个 ping，用前后 ping_num 个 ping 的对应距离单元
#       回声强度中位数作为时间维背景噪声估计
#   (3) 综合两个维度的噪声估计，得到最终的局部噪声水平
#   (4) 每个回声单元的 SNR = Sv - noise_estimate
#       SNR < 0 的单元标记为噪声，替换为 NaN
#
# 参数说明:
#   ds_sv              : 校准后的 Sv 数据集（xarray.Dataset）
#   range_sample_num   : 距离维邻域大小（距离单元数），默认 30
#   ping_num           : 时间维邻域大小（Ping 数），默认 5
#   noise_estimate_flag: True = 输出中包含 "noise_estimate" 变量（调试用）
#
# 返回值:
#   ds_clean           : 噪声标记后的 Sv 数据集
#                        被判定为噪声的位置设为 NaN

print(f"\n正在进行噪声剔除...")
print(f"  参数: range_sample_num={RANGE_SAMPLE_NUM}, ping_num={PING_NUM}")
print(f"  （大文件分块处理，内存占用低，请耐心等待）")

ds_clean = echopype.clean.remove_noise(
    ds_sv,
    range_sample_num=RANGE_SAMPLE_NUM,
    ping_num=PING_NUM,
    noise_estimate_flag=NOISE_ESTIMATE_FLAG
)

# ============================================================
# 5. 统计噪声剔除效果
# ============================================================
sv_values = ds_clean["Sv"].values
nan_ratio = (sv_values != sv_values).sum() / sv_values.size
nan_count = int((sv_values != sv_values).sum())
total_count = sv_values.size

print(f"\n噪声剔除完成！效果统计:")
print(f"  - 总数据点数  : {total_count:,}")
print(f"  - 噪声标记点数: {nan_count:,} ({nan_ratio*100:.2f}%)")
print(f"  - 有效数据点数: {total_count - nan_count:,}")

# ============================================================
# 6. 保存清洗后的数据
# ============================================================
CLEAN_ZARR_PATH = CLEAN_OUTPUT_DIR / "survey_example_clean.zarr"
ds_clean.to_zarr(str(CLEAN_ZARR_PATH), consolidated=True, mode="w")
print(f"\n清洗后数据已保存（Zarr 格式）: {CLEAN_ZARR_PATH}")

CLEAN_NC_PATH = CLEAN_OUTPUT_DIR / "survey_example_clean.nc"
ds_clean.to_netcdf(
    str(CLEAN_NC_PATH),
    format="NETCDF4",
    engine="netcdf4",
    encoding={"Sv": {"zlib": True, "complevel": 4}}
)
print(f"清洗后数据已保存（NetCDF4 格式）: {CLEAN_NC_PATH}")
print("=" * 60 + "\n")