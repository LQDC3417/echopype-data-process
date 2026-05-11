# -*- coding: utf-8 -*-
"""
【工具模块 utils.py】通用辅助函数集
=============================================================
功能说明:
    本模块提供 echopype 数据处理流程中常用的辅助函数，包括：
    - 数据质量可视化（回声图生成）
    - 参数配置文件读写
    - 处理流程日志记录
    - 批量文件查找与配对

这些函数可供 01-07 脚本和 batch_process.py 共同调用，
避免在每个脚本中重复编写相同的辅助代码。

依赖:
    - echopype >= 0.11.1
    - matplotlib（用于可视化）
    - pandas, xarray
"""

# 导入标准库
import os
import sys
import json                    # JSON 配置读写
import logging                 # 日志记录
from pathlib import Path              # 路径操作
from datetime import datetime          # 时间戳

# 导入第三方库
import numpy as np             # 数值计算
import matplotlib.pyplot as plt   # 可视化（注意：实际出图推荐用 echopype 配套的 echoview 或重新封装）
import matplotlib.colors as mcolors  # 颜色映射
import xarray as xr            # 多维数据数组

# 设置中文字体支持（解决 matplotlib 默认不显示中文的问题）
# 在 Windows 环境下使用 SimHei（黑体），Linux 下使用 DejaVuSans
try:
    plt.rcParams["font.sans-serif"] = ["SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False   # 解决负号显示为方块的问题
except Exception:
    pass   # 如果系统没有中文字体，静默跳过，不影响主要功能


# ============================================================
# 1. 日志配置
# ============================================================
def setup_logger(name="echopype", log_file=None, level=logging.INFO):
    """
    配置日志记录器，返回一个标准 logging.Logger 对象。

    参数说明:
        name      : logger 名称，默认 "echopype"
        log_file  : 日志文件路径（可选），设为 None 则只输出到终端
        level     : 日志级别，默认 INFO（DEBUG 会输出更详细信息）

    返回值:
        logging.Logger 对象

    使用示例:
        logger = setup_logger("echopype", "D:/桌面/logs/process.log")
        logger.info("处理开始")
        logger.debug("调试信息")
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # 避免重复添加 handler（多次调用 setup_logger 时防止日志重复输出）
    if logger.handlers:
        return logger

    # 格式化：时间 + 日志级别 + 内容
    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 输出到终端（StreamHandler）
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    # 输出到文件（FileHandler，可选）
    if log_file is not None:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(str(log_path), encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


# ============================================================
# 2. 加载和处理配置文件（YAML/JSON）
# ============================================================
def load_config(config_path):
    """
    加载 JSON 配置文件。

    参数说明:
        config_path : 配置文件路径（.json 格式）

    返回值:
        dict，配置参数字典

    使用示例:
        config = load_config("D:/桌面/config/processing_params.json")
        min_snr = config["noise_removal"]["min_snr"]
    """
    config_path = Path(config_path)
    if not config_path.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with open(str(config_path), "r", encoding="utf-8") as f:
        config = json.load(f)

    return config


def save_config(config, config_path):
    """
    将配置字典保存为 JSON 文件。

    参数说明:
        config      : 配置字典
        config_path : 输出文件路径
    """
    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    with open(str(config_path), "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def get_default_config():
    """
    返回一套适合水库鱼类资源调查的默认处理参数。
    用户可以此为模板，根据实际情况调整后保存为 JSON 文件。

    返回值:
        dict，默认配置字典
    """
    return {
        "project_name": "水库鱼类资源调查",
        "sonar": {
            "model": "EK80",
            "waveform_mode": "BB",       # "BB" 宽带 或 "CW" 连续波
            "encode_mode": "complex"
        },
        "calibration": {
            "吸收系数_dB_per_m": 0.1,    # 默认淡水吸收系数（实际应根据温度和盐度计算）
            "音速_m_per_s": 1470         # 默认淡水音速（实际应根据温度和深度计算）
        },
        "noise_removal": {
            "min_snr": 6,                # 信噪比阈值(dB)
            "range_mask_min_m": 5,      # 最小距离掩膜(m)
            "range_mask_max_m": 120     # 最大距离掩膜(m)
        },
        "mvbs": {
            "ping_num": 10,              # 水平平均窗口（Ping数）
            "range_bin": 5              # 垂直平均间隔(m)
        },
        "target_detection": {
            "min_TS": -70,              # 最小目标强度(dB re 1 m^2)
            "r_min": 5,                 # 最小检测距离(m)
            "r_max": 120,               # 最大检测距离(m)
            "snr_thresh": 6             # 信噪比阈值(dB)
        },
        "output": {
            "格式": "NETCDF4",
            "压缩": True,
            "压缩级别": 4
        }
    }


# ============================================================
# 3. 快速回声图（Echogram）绘制
# ============================================================
def plot_echogram(sv_dataset, output_path=None, title=None, 
                  vmin=-80, vmax=-30, cmap="viridis",
                  figsize=(14, 6), dpi=150):
    """
    绘制 Sv 回声图（Echogram）。

    参数说明:
        sv_dataset  : 包含 Sv 变量的 xarray.Dataset 或 DataArray
        output_path : 图片保存路径（可选），如 "D:/桌面/echogram.png"
        title       : 图片标题（默认自动生成）
        vmin/vmax   : 颜色映射范围（dB），默认 -80 ~ -30
        cmap        : 颜色映射方案，默认 "viridis"（绿黄渐变）
                      常用方案: "viridis", "magma", "gray"
        figsize     : 图片尺寸（英寸），默认 (14, 6)
        dpi         : 图片分辨率，默认 150

    返回值:
        matplotlib.figure.Figure 对象

    使用示例:
        ds_sv = echopype.open_raw("D:/桌面/survey_Sv.nc")
        fig = plot_echogram(ds_sv["Sv"], output_path="D:/桌面/echogram.png")
        plt.show()
    """
    # 提取 Sv 数据（兼容 Dataset 和 DataArray 两种输入）
    if isinstance(sv_dataset, xr.Dataset):
        sv_data = sv_dataset["Sv"]
    else:
        sv_data = sv_dataset

    # 创建图形
    fig, ax = plt.subplots(figsize=figsize)

    # 绘制回声图（imshow 模式，按距离纵坐标）
    # transpose=True 将 ping_time 设为横轴，range 设为纵轴（符合水声学惯例）
    im = ax.imshow(
        sv_data.values.T,                  # 转置：横轴=时间，纵轴=距离
        aspect="auto",
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        origin="lower",                    # 原点放左下（0距离在底部）
        extent=[
            0, sv_data.values.shape[0],   # 横轴范围（Ping数）
            sv_data.coords["range_bin"].values.min(),   # 纵轴起点（最小距离）
            sv_data.coords["range_bin"].values.max()    # 纵轴终点（最大距离）
        ]
    )

    # 设置坐标轴标签
    ax.set_xlabel("Ping 序号（时间）", fontsize=11)
    ax.set_ylabel("距离 (m)", fontsize=11)
    ax.set_title(title or "Sv 回声图 (Echogram)", fontsize=13)

    # 添加颜色条（Colorbar）
    cbar = plt.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label("Sv (dB re 1 m⁻¹)", fontsize=10)

    # 调整布局
    plt.tight_layout()

    # 保存图片
    if output_path is not None:
        plt.savefig(str(output_path), dpi=dpi, bbox_inches="tight")
        print(f"回声图已保存至: {output_path}")

    return fig


# ============================================================
# 4. 文件查找与配对工具
# ============================================================
def find_raw_xml_pairs(data_dir, recursive=False):
    """
    在指定目录中查找所有配对的 .raw 和 .xml 文件。

    参数说明:
        data_dir   : 搜索目录路径
        recursive  : 是否递归搜索子目录（默认 False，仅当前目录）

    返回值:
        list of tuple: [(raw_path, xml_path), ...]

    使用示例:
        pairs = find_raw_xml_pairs("D:/桌面/raw_data")
        for raw, xml in pairs:
            print(f"RAW: {raw.name} <-> XML: {xml.name}")
    """
    data_dir = Path(data_dir)
    pattern = "**/*.raw" if recursive else "*.raw"
    raw_files = sorted(data_dir.glob(pattern))
    if not raw_files:
        raw_files = sorted(data_dir.glob(pattern.upper()))

    pairs = []
    for raw_file in raw_files:
        # 尝试同名的 .xml 文件
        xml_file = raw_file.with_suffix(".xml")
        if not xml_file.exists():
            # 尝试其他常见扩展名
            for ext in [".XML", ".cal", ".CAL"]:
                alt = raw_file.with_suffix(ext)
                if alt.exists():
                    xml_file = alt
                    break
            else:
                print(f"[警告] RAW 文件无配对 XML: {raw_file.name}，跳过")
                continue
        pairs.append((raw_file, xml_file))

    return pairs


def ensure_dir(path):
    """
    确保目录存在（如不存在则创建）。

    参数说明:
        path : 目录路径（str 或 Path）

    返回值:
        Path 对象
    """
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


# ============================================================
# 5. 数据质量检查工具
# ============================================================
def check_sv_quality(sv_dataset, min_valid_ratio=0.3):
    """
    检查 Sv 数据的有效性，输出质量报告。

    参数说明:
        sv_dataset  : Sv 数据集（xarray.Dataset 或 DataArray）
        min_valid_ratio : 有效数据比例阈值，低于此值则报告警告

    返回值:
        dict: 质量检查结果字典，包含以下键：
            - valid_ratio : 有效（非NaN）数据比例
            - sv_mean     : Sv 均值
            - sv_std      : Sv 标准差
            - sv_min/max  : Sv 极值
            - quality_flag: "OK" 或 "WARNING"
    """
    if isinstance(sv_dataset, xr.Dataset):
        sv = sv_dataset["Sv"]
    else:
        sv = sv_dataset

    values = sv.values
    valid_mask = ~np.isnan(values)
    valid_ratio = valid_mask.sum() / values.size

    sv_mean = np.nanmean(values)
    sv_std = np.nanstd(values)
    sv_min = np.nanmin(values)
    sv_max = np.nanmax(values)

    quality_flag = "OK" if valid_ratio >= min_valid_ratio else "WARNING"

    report = {
        "valid_ratio": round(valid_ratio, 4),
        "sv_mean": round(float(sv_mean), 2),
        "sv_std": round(float(sv_std), 2),
        "sv_min": round(float(sv_min), 2),
        "sv_max": round(float(sv_max), 2),
        "quality_flag": quality_flag
    }

    return report


# ============================================================
# 6. 处理流程摘要打印
# ============================================================
def print_pipeline_summary(steps_completed, total_steps=9):
    """
    打印处理流程完成进度条。

    参数说明:
        steps_completed : 已完成的步骤数
        total_steps     : 总步骤数
    """
    bar_len = 40
    filled = int(bar_len * steps_completed / total_steps)
    bar = "=" * filled + "-" * (bar_len - filled)
    pct = steps_completed * 100 // total_steps
    print(f"\r进度: [{bar}] {pct}% ({steps_completed}/{total_steps} 步)", end="")
    if steps_completed == total_steps:
        print()   # 完成后换行