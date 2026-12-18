#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财税政策雷达 - 本地同步器
定时执行：从 GitHub 拉取云端抓取的最新政策笔记，复制进 Obsidian vault。

建议用 Windows 任务计划程序每天运行一次（如 07:30，晚于云端 06:00 抓取）。
"""
import os
import shutil
import subprocess
import sys
from datetime import datetime

# ---- 配置 ----
REPO_DIR = r"C:\Users\EDY\WorkBuddy\2026-12-18-08-58-57\fiscal-policy-radar"
NOTES_DIR = os.path.join(REPO_DIR, "notes")
VAULT_DIR = r"D:\工作助手\知识库\财税政策库"
GIT_EXE = r"E:\workbuddy\versions\5.13.2\resources\vendor\PortableGit\mingw64\bin\git.exe"
LOG_FILE = os.path.join(REPO_DIR, "sync.log")


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def git_pull():
    """从 GitHub 拉取最新提交"""
    if not os.path.exists(GIT_EXE):
        log(f"!! 找不到 git: {GIT_EXE}")
        return False
    try:
        r = subprocess.run(
            [GIT_EXE, "-C", REPO_DIR, "pull", "--ff-only", "origin", "main"],
            capture_output=True, text=True, encoding="utf-8", timeout=120
        )
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode == 0:
            if "up to date" in out or "Already up to date" in out:
                log("git pull: 已是最新")
            else:
                log("git pull: 有更新\n" + out.strip()[:500])
            return True
        else:
            log(f"git pull 失败: {out.strip()[:500]}")
            return False
    except Exception as e:
        log(f"git pull 异常: {e}")
        return False


def sync_notes():
    """把仓库 notes/ 的 md 同步到 vault，只复制新增或内容变化的"""
    if not os.path.isdir(NOTES_DIR):
        log(f"!! 找不到笔记目录: {NOTES_DIR}")
        return 0
    os.makedirs(VAULT_DIR, exist_ok=True)
    copied = 0
    for name in os.listdir(NOTES_DIR):
        if not name.lower().endswith(".md"):
            continue
        src = os.path.join(NOTES_DIR, name)
        dst = os.path.join(VAULT_DIR, name)
        need = False
        if not os.path.exists(dst):
            need = True
        else:
            # 大小或内容不同则更新
            if os.path.getsize(src) != os.path.getsize(dst):
                need = True
            else:
                with open(src, "rb") as f1, open(dst, "rb") as f2:
                    if f1.read() != f2.read():
                        need = True
        if need:
            shutil.copy2(src, dst)
            copied += 1
    log(f"同步完成：新增/更新 {copied} 篇 → {VAULT_DIR}")
    return copied


def main():
    log("===== 同步开始 =====")
    git_pull()
    sync_notes()
    log("===== 同步结束 =====\n")


if __name__ == "__main__":
    main()
