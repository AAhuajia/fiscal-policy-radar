# 财税政策雷达

> 每天定时抓取国家税务总局、财政部、中国政府网的最新财税政策法规，自动生成 Obsidian Markdown 笔记并沉淀到知识库。

零服务器、零 API Key、全免费。基于 GitHub Actions 定时运行。

## 工作原理

```
税务总局 / 财政部 / 中国政府网 列表页
        ↓ 每天 06:00 自动抓取
   解析标题、文号、日期、正文
        ↓ 按 URL 哈希去重（只存新的）
   生成带 frontmatter 的 Markdown
        ↓ 提交到 GitHub 仓库
   Obsidian Git 插件自动拉取 → 知识库
```

## 信源

| 信源 | 网址 | 状态 |
|---|---|---|
| 国家税务总局·最新政策 | www.chinatax.gov.cn | ✅ 已验证 |
| 财政部·政策发布 | www.mof.gov.cn | ✅ 已验证 |
| 中国政府网·政策 | www.gov.cn | ✅ 已验证 |

## 本地运行

```bash
pip install beautifulsoup4 lxml

# 抓取最近 3 天政策（含正文）
python scripts/fetch_policies.py --output notes --days 3 --fetch-body

# 首次全量抓取
python scripts/fetch_policies.py --output notes --days 0 --fetch-body
```

参数：
- `--output`：笔记输出目录
- `--state`：去重状态文件（默认输出目录下的 `.state.json`）
- `--days`：只抓最近 N 天，`0` 表示全部
- `--fetch-body`：抓取详情页正文（较慢但内容完整）
- `--max`：每信源最多写入条数

## 部署到 GitHub

1. 在 GitHub 新建一个仓库（建议私有），把本目录内容推上去
2. 仓库 `Settings → Actions → General → Workflow permissions` 设为 **Read and write**
3. workflow 已配置在 `.github/workflows/daily.yml`，每天 UTC 22:00（北京时间 06:00）自动运行
4. 可在 Actions 页面手动点 `Run workflow` 立即测试

## 同步到 Obsidian

在 Obsidian 安装 **Obsidian Git** 插件，配置：
- Vault 指向知识库目录
- 设置自动 pull 间隔（如每 30 分钟）
- 拉取后政策笔记出现在 `财税政策库/` 目录

## 去重机制

`scripts/.state.json` 记录已抓取政策的 URL 哈希。每次运行只写入新政策，重复运行不会产生重复笔记。

## 许可

MIT
