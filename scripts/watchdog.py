#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财税政策雷达 - 开机自启看门狗
随 Windows 开机登录后静默运行，常驻后台：
  - 启动后立即检查一次，该抓就抓（覆盖"关机后刚开机联网"场景）
  - 之后每小时检查一次；若当天 09:30 之后还没成功抓过，则补抓一次
  - 每天最多成功抓取一次，避免重复

靠 scripts/.last_run 记录上次成功日期，配合去重状态，绝对不会产生重复笔记。
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, date

REPO_DIR = r"C:\Users\EDY\WorkBuddy\2026-12-18-08-58-57\fiscal-policy-radar"
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
DAILY_SCRIPT = os.path.join(SCRIPTS_DIR, "daily_update.py")
LAST_RUN_FILE = os.path.join(SCRIPTS_DIR, ".last_run")
PY_EXE = sys.executable
CHECK_INTERVAL = 3600  # 每 1 小时检查一次
TARGET_HOUR, TARGET_MIN = 9, 30  # 每天 9:30 之后视为"该抓了"


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] [watchdog] {msg}"
    print(line, flush=True)
    try:
        with open(os.path.join(REPO_DIR, "watchdog.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def last_run_date():
    try:
        s = open(LAST_RUN_FILE, encoding="utf-8").read().strip()
        return date.fromisoformat(s)
    except Exception:
        return None


def mark_run():
    try:
        open(LAST_RUN_FILE, "w", encoding="utf-8").write(date.today().isoformat())
    except Exception:
        pass


def should_run():
    today = date.today()
    last = last_run_date()
    if last is None:
        return True  # 从没抓过，立刻抓
    if last < today:
        # 今天是新的一天：过了 9:30 就抓；没到就等
        now = datetime.now()
        return now.hour > TARGET_HOUR or (now.hour == TARGET_HOUR and now.minute >= TARGET_MIN)
    return False  # 今天已抓过


def do_run():
    log("触发每日更新……")
    try:
        r = subprocess.run([PY_EXE, DAILY_SCRIPT], timeout=1200)
        if r.returncode == 0:
            mark_run()
            log("本次更新成功完成")
        else:
            log(f"本次更新退出码 {r.returncode}，下小时重试")
    except Exception as e:
        log(f"更新异常: {e}，下小时重试")


def main():
    log("看门狗启动，常驻后台运行")
    while True:
        try:
            if should_run():
                do_run()
            else:
                log("无需抓取，休眠中……")
        except Exception as e:
            log(f"检查异常: {e}")
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
