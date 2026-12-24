# -*- coding: utf-8 -*-
"""安全打包：PyInstaller 的 COLLECT 会清空 dist/A股情绪监测，
本脚本先备份该目录下的 data/ 与 reports/，构建完成后原样恢复，
避免每次重新打包都丢失用户的自选池、跟踪记录和看板。

背景（2026-11-23）：本机启用了批量删除保护，shutil.rmtree / PyInstaller 清理
含大量文件的目录会被拦截。因此备份目录改为时间戳命名、不删除旧备份，
打包目标也用全新临时目录，全程不触发对大目录的删除操作。

用法：python build_exe.py
"""
import shutil
import subprocess
import sys
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "dist" / "A股情绪监测"
STAMP = dt.datetime.now().strftime("%m%d%H%M")
BACKUP = ROOT / "dist" / f"_数据备份_{STAMP}"
BUILD_TARGET = ROOT / "dist" / f"_新构建_{STAMP}"
KEEP = ("data", "reports")


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)

    # 备份现有目标数据（若目标存在）
    saved = []
    for name in KEEP:
        src = TARGET / name
        if src.exists():
            shutil.copytree(src, BACKUP / name, dirs_exist_ok=True)
            saved.append(name)
    # 兜底：若目标不存在，尝试从上一份数据备份恢复
    if not saved:
        for prev in sorted(ROOT.glob("dist/_数据备份_*")) + [ROOT / "dist" / "_A股情绪监测_数据备份"]:
            if prev.exists() and (prev / "data").exists():
                for name in KEEP:
                    if (prev / name).exists():
                        shutil.copytree(prev / name, BACKUP / name, dirs_exist_ok=True)
                        saved.append(name)
                break

    # 打包到一个全新目录名，避开 COLLECT 对既有大目录的删除
    spec = ROOT / "build.spec"
    spec_text = spec.read_text(encoding="utf-8")
    import re
    new_spec = spec_text.replace("name='A股情绪监测',\n)", f"name='_新构建_{STAMP}',\n)")
    tmp_spec = ROOT / f"build_tmp_{STAMP}.spec"
    tmp_spec.write_text(new_spec, encoding="utf-8")

    cmd = [sys.executable, "-m", "PyInstaller", str(tmp_spec.name), "--noconfirm",
           "--distpath", str(ROOT / "dist")]
    print("[build]", " ".join(cmd), flush=True)
    try:
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode != 0:
            print(f"[build] 失败（退出码 {r.returncode}），备份保留在 {BACKUP}")
            return r.returncode

        src_dir = BUILD_TARGET
        if not src_dir.exists():
            print(f"[build] 失败：未找到构建产物 {src_dir}")
            return 1

        # 把新构建内容复制进 TARGET（不删除旧目录，直接覆盖同名文件）
        TARGET.mkdir(parents=True, exist_ok=True)
        for item in src_dir.iterdir():
            dst = TARGET / item.name
            if item.is_dir():
                shutil.copytree(item, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dst)

        # 恢复用户数据
        for name in saved:
            dst = TARGET / name
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copytree(BACKUP / name, dst, dirs_exist_ok=True)
        print(f"[build] 完成，已恢复本地数据目录：{saved}")
        print(f"[build] 备份位置（可手动清理）：{BACKUP}")
        print(f"[build] 新构建副本（可手动清理）：{src_dir}")
        print(f"[build] 临时 spec（可手动清理）：{tmp_spec}")
        return 0
    finally:
        tmp_spec.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
