# -*- coding: utf-8 -*-
"""
【批量处理主脚本】一键处理 EK80 原始数据
=============================================================
功能说明:
    本脚本将 01-07 的分步处理流程串联起来，实现一键批量处理。
    支持指定输入文件夹，自动扫描所有 .raw 文件，逐一转换为 NetCDF、
    校准、去噪、脉冲压缩、计算 MVBS 并导出结果。

    特别适合一次调查包含多个 RAW 文件的情况（如长时间记录被分割），
    或需要处理多个站位的批量操作。

依赖:
    - echopype >= 0.11.1
    - pandas, xarray

使用示例:
    # 处理 raw_data 文件夹下所有 RAW 文件
    python batch_process.py

    # 只处理特定文件
    python batch_process.py --files "D:/桌面/raw_data/survey_001.raw"
"""

# 导入标准库
import os
import sys
import glob                    # 文件通配符，用于批量查找文件
import argparse                 # 命令行参数解析
from pathlib import Path
from datetime import datetime

# 导入 echopype 核心模块
import echopype
import echopype.convert
import echopype.calibrate
import echopype.clean
import echopype.process

# 导入第三方库
import pandas as pd

# ============================================================
# 0. 命令行参数解析
# ============================================================
parser = argparse.ArgumentParser(
    description="EK80 数据批量处理脚本",
    formatter_class=argparse.RawDescriptionHelpFormatter,
    epilog="""
示例:
  python batch_process.py                                    # 处理默认目录
  python batch_process.py --input "D:/数据/2024_调查"          # 指定输入目录
  python batch_process.py --ping-num 20 --range-bin 5        # 自定义参数
  python batch_process.py --skip-pulse                       # 跳过脉冲压缩
    """
)
parser.add_argument("--input", "-i", type=str, default=None,
    help="原始数据目录路径，默认为 'raw_data' 子目录")
parser.add_argument("--output", "-o", type=str, default=None,
    help="输出目录路径，默认为 'batch_output'")
parser.add_argument("--ping-num", type=int, default=10,
    help="MVBS 计算的 Ping 平均数（默认: 10）")
parser.add_argument("--range-bin", type=float, default=5,
    help="MVBS 计算的距离平均间隔/米（默认: 5）")
parser.add_argument("--min-snr", type=float, default=6,
    help="噪声剔除的信噪比阈值/dB（默认: 6）")
parser.add_argument("--skip-pulse", action="store_true",
    help="跳过脉冲压缩步骤（处理 CW 模式数据时使用）")
parser.add_argument("--min-ts", type=float, default=-70,
    help="单目标检测的最小目标强度/dB（默认: -70）")

args = parser.parse_args()

# ============================================================
# 1. 配置路径
# ============================================================
PROJECT_ROOT = Path(r"D:\桌面\echopype-data-process")
INPUT_DIR = Path(args.input) if args.input else PROJECT_ROOT / "raw_data"
OUTPUT_DIR = Path(args.output) if args.output else PROJECT_ROOT / "batch_output"

# 创建输出子目录
(OUTPUT_DIR / "converted_nc").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "calibrated_sv").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "cleaned").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "pulse_compressed").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "mvbs").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "targets").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "exported").mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 扫描所有 RAW 文件
# ============================================================
# 使用 glob 查找所有 .raw 文件（不区分大小写）
raw_files = sorted(INPUT_DIR.glob("*.raw"))
if not raw_files:
    raw_files = sorted(INPUT_DIR.glob("*.RAW"))

if not raw_files:
    print(f"错误：在 {INPUT_DIR} 中未找到任何 .raw 文件！")
    print("请将 RAW 文件放入该目录后重试。")
    sys.exit(1)

print("=" * 60)
print("EK80 数据批量处理")
print("=" * 60)
print(f"输入目录: {INPUT_DIR}")
print(f"输出目录: {OUTPUT_DIR}")
print(f"找到 {len(raw_files)} 个 RAW 文件:")
for f in raw_files:
    size_mb = f.stat().st_size / 1024 / 1024
    print(f"  - {f.name} ({size_mb:.1f} MB)")
print("=" * 60)

# ============================================================
# 3. 逐文件处理
# ============================================================
start_time = datetime.now()
results = []   # 存储每个文件的处理结果摘要

for idx, raw_file in enumerate(raw_files, 1):
    print(f"\n{'='*60}")
    print(f"正在处理 [{idx}/{len(raw_files)}]: {raw_file.name}")
    print(f"{'='*60}")
    
    file_start = datetime.now()
    
    # 获取配对的 XML 文件（与 RAW 文件同名，扩展名为 .xml）
    xml_file = raw_file.with_suffix(".xml")
    if not xml_file.exists():
        # 尝试其他常见扩展名
        for ext in [".XML", ".cal", ".CAL"]:
            alt_xml = raw_file.with_suffix(ext)
            if alt_xml.exists():
                xml_file = alt_xml
                break
        else:
            print(f"  [警告] 未找到配套 XML 文件: {xml_file}，跳过此文件")
            continue
    
    # 生成中间文件名（基于 RAW 文件名）
    stem = raw_file.stem          # 不带扩展名的文件名
    converted_nc = OUTPUT_DIR / "converted_nc" / f"{stem}_raw.nc"
    sv_nc = OUTPUT_DIR / "calibrated_sv" / f"{stem}_Sv.nc"
    clean_nc = OUTPUT_DIR / "cleaned" / f"{stem}_clean.nc"
    pc_nc = OUTPUT_DIR / "pulse_compressed" / f"{stem}_pc.nc"
    mvbs_nc = OUTPUT_DIR / "mvbs" / f"{stem}_MVBS.nc"
    target_nc = OUTPUT_DIR / "targets" / f"{stem}_targets.nc"
    
    # ---- Step 1: RAW -> NC ----
    print(f"\n[1/6] 格式转换...")
    try:
        if converted_nc.exists():
            print(f"  已存在，跳过: {converted_nc.name}")
        else:
            ds_raw = echopype.convert.convert_raw(
                raw_file=str(raw_file),
                xml_file=str(xml_file),
                output_path=str(OUTPUT_DIR / "converted_nc"),
                sonar_model="EK80"
            )
        print(f"  完成")
    except Exception as e:
        print(f"  [错误] 转换失败: {e}")
        continue
    
    # ---- Step 2: 计算 Sv ----
    print(f"[2/6] 校准 & 计算 Sv...")
    try:
        if sv_nc.exists():
            print(f"  已存在，跳过")
        else:
            # 复用已转换的文件
            raw_nc = list((OUTPUT_DIR / "converted_nc").glob(f"{stem}*.nc"))
            ds_sv = echopype.calibrate.compute_Sv(
                converted_raw=str(raw_nc[0]) if raw_nc else str(converted_nc),
                waveform_mode="BB",
                encode_mode="complex"
            )
            ds_sv.to_netcdf(str(sv_nc), format="NETCDF4", engine="netcdf4",
                            encoding={"Sv": {"zlib": True, "complevel": 4}})
        print(f"  完成")
    except Exception as e:
        print(f"  [错误] 校准失败: {e}")
        continue
    
    # ---- Step 3: 噪声剔除 ----
    print(f"[3/6] 噪声剔除...")
    try:
        if clean_nc.exists():
            print(f"  已存在，跳过")
        else:
            ds_clean = echopype.clean.remove_noise(
                echopype.open_raw(str(sv_nc)),
                sonar_name="EK80",
                min_SNR=args.min_snr,
                range_mask=(5, 120)
            )
            ds_clean.to_netcdf(str(clean_nc), format="NETCDF4", engine="netcdf4",
                               encoding={"Sv": {"zlib": True, "complevel": 4}})
        print(f"  完成")
    except Exception as e:
        print(f"  [错误] 去噪失败: {e}")
        continue
    
    # ---- Step 4: 脉冲压缩（可选）----
    if not args.skip_pulse:
        print(f"[4/6] 脉冲压缩...")
        try:
            if pc_nc.exists():
                print(f"  已存在，跳过")
            else:
                ds_pc = echopype.process.pulse_compression(
                    echopype.open_raw(str(clean_nc))
                )
                ds_pc.to_netcdf(str(pc_nc), format="NETCDF4", engine="netcdf4",
                                encoding={"Sv": {"zlib": True, "complevel": 4}})
            print(f"  完成")
        except Exception as e:
            print(f"  [错误] 脉冲压缩失败: {e}")
    else:
        print(f"[4/6] 跳过脉冲压缩（--skip-pulse）")
    
    # ---- Step 5: 计算 MVBS ----
    print(f"[5/6] 计算 MVBS...")
    try:
        if mvbs_nc.exists():
            print(f"  已存在，跳过")
        else:
            input_nc = pc_nc if (not args.skip_pulse and pc_nc.exists()) else clean_nc
            ds_mvbs = echopype.process.get_MVBS(
                echopype.open_raw(str(input_nc)),
                ping_num=args.ping_num,
                range_bin=args.range_bin
            )
            ds_mvbs.to_netcdf(str(mvbs_nc), format="NETCDF4", engine="netcdf4",
                              encoding={"Sv": {"zlib": True, "complevel": 4}})
        print(f"  完成")
    except Exception as e:
        print(f"  [错误] MVBS 计算失败: {e}")
    
    # ---- Step 6: 单目标检测 ----
    print(f"[6/6] 单目标检测...")
    try:
        if target_nc.exists():
            print(f"  已存在，跳过")
        else:
            ds_detect = echopype.process.detect_closest(
                echopype.open_raw(str(clean_nc)),
                min_TS=args.min_ts,
                r_min=5,
                r_max=120,
                thresh=6
            )
            ds_detect.to_netcdf(str(target_nc), format="NETCDF4", engine="netcdf4")
        n_targets = echopype.open_raw(str(target_nc)).sizes.get("target", 0)
        print(f"  完成，检测到 {n_targets} 个目标")
    except Exception as e:
        print(f"  [错误] 目标检测失败: {e}")
        n_targets = 0
    
    # ---- 记录结果 ----
    file_elapsed = (datetime.now() - file_start).total_seconds()
    results.append({
        "文件名": raw_file.name,
        "处理状态": "成功",
        "目标数": n_targets,
        "耗时(秒)": round(file_elapsed, 1)
    })
    print(f"\n  [{idx}/{len(raw_files)}] {raw_file.name} 处理完成，耗时 {file_elapsed:.1f}s")

# ============================================================
# 4. 生成批量处理报告
# ============================================================
print(f"\n{'='*60}")
print("批量处理完成！")
print(f"{'='*60}")

# 保存处理结果表格
results_df = pd.DataFrame(results)
results_csv = OUTPUT_DIR / "batch_processing_report.csv"
results_df.to_csv(str(results_csv), index=False, encoding="utf-8-sig")
print(f"处理报告: {results_csv}")
print(results_df.to_string(index=False))

# 总耗时
total_elapsed = (datetime.now() - start_time).total_seconds()
print(f"\n总耗时: {total_elapsed:.1f} 秒")
print(f"输出目录: {OUTPUT_DIR}")