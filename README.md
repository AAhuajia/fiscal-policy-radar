# 财税政策雷达

> 每天定时抓取国家税务总局、财政部、中国政府网的最新财税政策法规，自动生成 Obsidian Markdown 笔记，沉淀进你的知识库，并在 GitHub 云端留档。

无需服务器、无需 API Key、全免费。

## 工作原理（本地抓取为主力）

```
三大政府网站列表页
      ↓ 每天 07:30 本地定时抓取（国内网络，稳定）
 解析标题 / 文号 / 日期 / 正文
      ↓ 按 URL 哈希去重（只存新的）
 生成带 frontmatter 的 Markdown
      ↓
 写入 Obsidian 知识库「财税政策库/」
      ↓ 顺手 push
 GitHub 仓库云端留档（可追溯、可迁移）
```

**为什么抓取放在本地**：GitHub Actions 服务器在境外，访问中国政府网站经常超时；本地抓取稳定可靠。GitHub 仓库负责代码托管、笔记云端备份与版本追溯。

## 信源

| 信源 | 网址 | 状态 |
|---|---|---|
| 国家税务总局·最新政策 | www.chinatax.gov.cn | ✅ 已验证 |
| 财政部·政策发布 | www.mof.gov.cn | ✅ 已验证 |
| 中国政府网·政策 | www.gov.cn | ✅ 已验证 |

## 目录结构

```
fiscal-policy-radar/
├── scripts/
│   ├── fetch_policies.py   # 抓取器：三大信源 + 去重 + 生成笔记
│   ├── daily_update.py     # 主程序：抓取 → 写入 vault → 推送 GitHub
│   └── sync_vault.py       # 备用：仅从 GitHub 拉取同步到本地
├── notes/                  # 政策笔记（与云端同步）
├── .github/workflows/daily.yml  # 云端备用定时任务（默认关闭）
└── daily_update.log        # 运行日志
```

## 每日自动运行（已配置）

通过 Windows 任务计划程序，每天 **07:30** 自动运行 `scripts/daily_update.py`：
- 抓取最近 7 天政策，去重后写入 `D:\工作助手\知识库\财税政策库\`
- 自动推送到 GitHub 云端备份
- 全过程写入 `daily_update.log`

可手动运行验证：
```bash
python scripts/daily_update.py
```

## 手动抓取参数

```bash
# 抓取最近 3 天（含正文）
python scripts/fetch_policies.py --output <目录> --days 3 --fetch-body

# 首次全量抓取
python scripts/fetch_policies.py --output <目录> --days 0 --fetch-body
```

- `--output`：笔记输出目录
- `--state`：去重状态文件（默认输出目录下的 `.state.json`）
- `--days`：只抓最近 N 天，`0` 表示全部
- `--fetch-body`：抓详情页正文（较慢但完整）
- `--max`：每信源最多写入条数

## 云端备用任务

`.github/workflows/daily.yml` 已配置，但因境外访问政府网站不稳，默认不启用定时触发，仅保留 `workflow_dispatch` 手动触发作为备用。如需启用，去掉文件里 `schedule` 段的注释即可。

## 同步到 Obsidian

笔记直接写入 vault 的 `财税政策库/` 目录，Obsidian 会自动刷新显示，无需额外插件。每篇笔记带 frontmatter 和双链（[[增值税及附加税费申报表填写说明]]、[[财税政策库索引]]）。

## 去重机制

`.state.json` 记录已抓政策的 URL 哈希，重复运行不会产生重复笔记。

## 许可

MIT
