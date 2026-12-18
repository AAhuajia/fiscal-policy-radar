#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财税政策雷达 - 每日更新主程序（本地抓取为主力）
流程：
  1. 本地抓取三大政府信源最新政策 → 写入 Obsidian vault（国内网络，稳定）
  2. 把新笔记与去重状态同步到 GitHub 仓库（云端备份，可追溯）
  3. 全程写日志，失败不影响已抓取的本地笔记

建议用 Windows 任务计划程序每天定时运行一次（如 07:30）。
"""
import os
import shutil
import subprocess
import sys
from datetime import datetime

# ---- 配置 ----
REPO_DIR = r"C:\Users\EDY\WorkBuddy\2026-12-18-08-58-57\fiscal-policy-radar"
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
REPO_NOTES = os.path.join(REPO_DIR, "notes")
REPO_STATE = os.path.join(SCRIPTS_DIR, ".state.json")

VAULT_DIR = r"D:\工作助手\知识库\财税政策库"
VAULT_STATE = os.path.join(VAULT_DIR, ".state.json")

FETCH_SCRIPT = os.path.join(SCRIPTS_DIR, "fetch_policies.py")
GIT_EXE = r"E:\workbuddy\versions\5.13.2\resources\vendor\PortableGit\mingw64\bin\git.exe"
PY_EXE = sys.executable
LOG_FILE = os.path.join(REPO_DIR, "daily_update.log")

DAYS = 7          # 抓最近 7 天，配合去重不会重复写入
FETCH_BODY = True  # 抓正文


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def step_fetch():
    """第1步：本地抓取政策写入 vault"""
    log("—— 开始抓取政策 ——")
    cmd = [PY_EXE, FETCH_SCRIPT,
           "--output", VAULT_DIR,
           "--state", VAULT_STATE,
           "--days", str(DAYS)]
    if FETCH_BODY:
        cmd.append("--fetch-body")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", timeout=900)
        out = (r.stdout or "") + (r.stderr or "")
        for line in out.splitlines():
            if any(k in line for k in ("抓取到", "正文", "完成", "失败", "!!")):
                log("  " + line.strip()[:120])
        log(f"抓取脚本退出码: {r.returncode}")
        return r.returncode == 0
    except Exception as e:
        log(f"抓取异常: {e}")
        return False


def step_sync_to_repo():
    """第2步：把 vault 的笔记和 state 同步到仓库"""
    os.makedirs(REPO_NOTES, exist_ok=True)
    copied = 0
    for name in os.listdir(VAULT_DIR):
        if not name.lower().endswith(".md"):
            continue
        src = os.path.join(VAULT_DIR, name)
        dst = os.path.join(REPO_NOTES, name)
        if not os.path.exists(dst) or \
           os.path.getsize(src) != os.path.getsize(dst):
            shutil.copy2(src, dst)
            copied += 1
    if os.path.exists(VAULT_STATE):
        shutil.copy2(VAULT_STATE, REPO_STATE)
    log(f"同步到仓库: {copied} 篇笔记 + 去重状态")
    return copied


def step_push():
    """第3步：提交并推送到 GitHub（失败不影响本地）"""
    if not os.path.exists(GIT_EXE):
        log(f"!! 找不到 git，跳过云端备份: {GIT_EXE}")
        return
    try:
        def git(*args):
            return subprocess.run([GIT_EXE, "-C", REPO_DIR, *args],
                                  capture_output=True, text=True,
                                  encoding="utf-8", timeout=120)
        git("add", "-A")
        st = git("status", "--porcelain")
        if not (st.stdout or "").strip():
            log("云端无变更，跳过提交")
            return
        git("config", "user.name", "policy-bot")
        git("config", "user.email", "policy-bot@users.noreply.github.com")
        git("commit", "-m", f"每日政策更新 {datetime.now():%Y-%m-%d}")
        # 先 pull 再 push，减少冲突；网络抖动时重试 3 次
        for i in range(3):
            pull = git("pull", "--ff-only", "origin", "main")
            push = git("push", "origin", "main")
            if push.returncode == 0:
                log("已推送到 GitHub 云端备份")
                return
            log(f"推送第 {i+1} 次失败: {(push.stderr or '')[:120]}")
        log("!! 网络原因推送失败，本地笔记已保存，下次会重试")
    except Exception as e:
        log(f"推送异常（不影响本地）: {e}")


def main():
    log("========== 每日政策更新开始 ==========")
    ok = step_fetch()
    if ok:
        step_sync_to_repo()
        step_push()
    else:
        log("抓取未成功完成，跳过同步与推送")
    log("========== 每日政策更新结束 ==========\n")


if __name__ == "__main__":
    main()
