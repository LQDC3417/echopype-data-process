# -*- coding: utf-8 -*-
"""
【脚本07】导出处理结果为通用格式（CSV/Parquet）
=============================================================
功能说明:
    经过 echopype 处理后的数据（MVBS、单目标检测结果）最终需要导出为
    通用格式，以便在 R、Python 或其他统计软件中进行进一步分析。

    本脚本支持：
    - MVBS 数据导出为 CSV（适合快速查看和 R 读取）
    - 单目标检测结果导出为 CSV 和 Parquet（适合大数据量分析）
    - 同时生成简单的统计摘要报告

依赖:
    - echopype >= 0.11.1
    - pandas
    - xarray

使用示例:
    python 07_export_results.py
"""

# 导入标准库
from pathlib import Path              # 路径操作
from datetime import datetime          # 时间戳，用于文件名

# 导入第三方库
import pandas as pd                   # 数据分析库，用于导出表格型数据

# 导入 echopype 核心（用于加载数据）
import echopype

# ============================================================
# 1. 配置路径参数
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")

# MVBS 结果路径
MVBS_NC_PATH = PROJECT_ROOT / "mvbs_results" / "survey_example_MVBS.nc"

# 单目标检测结果路径
DETECT_NC_PATH = PROJECT_ROOT / "target_detections" / "survey_example_targets.nc"

# 导出输出目录
EXPORT_OUTPUT_DIR = PROJECT_ROOT / "exported_data"
EXPORT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 导出 MVBS 数据
# ============================================================
print("=" * 60)
print("【Step 7/9】 导出处理结果为通用数据格式")
print("=" * 60)

# ----- 2.1 MVBS CSV 导出 -----
print("\n[1/3] 正在导出 MVBS 数据...")
if MVBS_NC_PATH.exists():
    # 加载 MVBS 数据
    mvbs = echopype.open_raw(str(MVBS_NC_PATH))
    
    # 将 xarray.Dataset 转换为 pandas.DataFrame
    # 使用 to_dataframe() 自动将多维数据平铺为长表格式
    mvbs_df = mvbs["Sv"].to_dataframe(name="MVBS_Sv_dB")
    
    # 添加元数据列
    mvbs_df = mvbs_df.reset_index()           # 将坐标变量（ping_time, range_bin）展开为列
    mvbs_df["frequency_kHz"] = float(mvbs.frequency_nominal.values) / 1000  # 频率转为 kHz
    
    # 导出为 CSV（gzip 压缩，减少文件体积）
    mvbs_csv_path = EXPORT_OUTPUT_DIR / "mvbs_export.csv.gz"
    mvbs_df.to_csv(str(mvbs_csv_path), index=False)
    print(f"  MVBS 已导出至: {mvbs_csv_path}")
    print(f"  数据行数: {len(mvbs_df):,}")
else:
    print(f"  MVBS 文件不存在: {MVBS_NC_PATH}，跳过")

# ============================================================
# 3. 导出单目标检测结果
# ============================================================
# ----- 3.1 导出为 CSV（便于 R/SPSS 读取）-----
print("\n[2/3] 正在导出单目标检测结果...")
if DETECT_NC_PATH.exists():
    # 加载检测结果
    detections = echopype.open_raw(str(DETECT_NC_PATH))
    n_targets = detections.sizes.get("target", 0)
    
    if n_targets > 0:
        # 将检测结果 Dataset 转换为 DataFrame
        detect_df = detections.to_dataframe()
        
        # 导出为 CSV
        detect_csv_path = EXPORT_OUTPUT_DIR / "targets_export.csv"
        detect_df.to_csv(str(detect_csv_path), index=False)
        print(f"  单目标检测已导出至: {detect_csv_path}")
        print(f"  目标数量: {n_targets:,}")
        
        # ----- 3.2 导出为 Parquet（压缩列存格式，适合大数据）-----
        detect_parquet_path = EXPORT_OUTPUT_DIR / "targets_export.parquet"
        detect_df.to_parquet(
            str(detect_parquet_path),
            compression="snappy",        # 快速压缩格式
            index=False
        )
        print(f"  Parquet 格式已导出至: {detect_parquet_path}")
        
        # ----- 3.3 生成统计摘要 -----
        print("\n[3/3] 生成统计摘要报告...")
        summary_lines = [
            "=" * 50,
            "单目标检测统计摘要",
            "=" * 50,
            f"检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"总目标数: {n_targets:,}",
            f"频率: {float(detections.frequency_nominal.values)/1000:.0f} kHz",
            "",
            "目标强度 (TS) 统计:",
            f"  均值: {float(detections['TS'].mean()):.2f} dB re 1 m^2",
            f"  标准差: {float(detections['TS'].std()):.2f} dB",
            f"  最小值: {float(detections['TS'].min()):.2f} dB",
            f"  最大值: {float(detections['TS'].max()):.2f} dB",
            "",
            "距离 (range) 统计:",
            f"  均值: {float(detections['range'].mean()):.2f} m",
            f"  范围: [{float(detections['range'].min()):.2f}, {float(detections['range'].max()):.2f}] m",
        ]
        
        # 如果有角度信息，也加入统计
        if "phi" in detections.data_vars:
            summary_lines += [
                "",
                "角度统计:",
                f"  水平角(phi) 均值: {float(detections['phi'].mean()):.3f} rad",
                f"  垂直角(theta) 均值: {float(detections['theta'].mean()):.3f} rad",
            ]
        
        summary_text = "\n".join(summary_lines)
        print(summary_text)
        
        # 保存摘要为文本文件
        summary_path = EXPORT_OUTPUT_DIR / "detection_summary.txt"
        with open(str(summary_path), "w", encoding="utf-8") as f:
            f.write(summary_text)
        print(f"\n摘要已保存至: {summary_path}")
    else:
        print("  未检测到任何目标，跳过导出")
else:
    print(f"  检测结果文件不存在: {DETECT_NC_PATH}，跳过")

print(f"\n{'=' * 60}")
print("所有导出操作完成！")
print(f"输出目录: {EXPORT_OUTPUT_DIR}")
print("=" * 60 + "\n")
