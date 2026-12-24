# 每日新闻速递

一个部署在 GitHub Pages 上的静态新闻聚合站，GitHub Actions 每天自动拉取最新新闻并刷新页面，无需维护服务器。

## 板块

| 板块 | 新闻来源（公开 RSS） |
| --- | --- |
| 📝 新媒体运营 | 人人都是产品经理、运营派 |
| 🌐 互联网行业 | 虎嗅、钛媒体、爱范儿、少数派、开源中国、InfoQ 中文 |
| 💄 美妆护肤 | Glossy、WWD、Beauty Industry Report |
| 🤖 AI 行业 | 雷锋网、TechCrunch AI、The Verge AI、arXiv cs.AI |

每个板块每日展示最新 10 条，按发布时间倒序。新媒体运营板块的选题方向参考了[考拉新媒体导航](https://www.kaolamedia.com/)，可按需在源配置中补充更多运营类站点。

## 目录结构

```
├── index.html                       # 站点页面（简洁新闻列表）
├── data/news.json                   # 抓取脚本生成的新闻数据
├── scripts/refresh_news.py         # RSS 抓取与解析脚本（仅 Python 标准库）
├── .github/workflows/daily-news.yml # 每日定时更新工作流
└── README.md
```

## 本地运行

1. 安装 Python 3.10 及以上版本；
2. 在项目根目录执行：

   ```bash
   python scripts/refresh_news.py
   ```

   生成 `data/news.json`；
3. 用浏览器直接打开 `index.html`，或启动本地静态服务器预览。

## 部署到 GitHub Pages

1. 在 GitHub 新建一个**公开**仓库（例如 `daily-news`），不要勾选初始化 README；
2. 将本工程文件上传到仓库 `main` 分支（网页拖拽上传或 `git push`）；
3. 仓库 **Settings → Pages**：Source 选择 `Deploy from a branch`，Branch 选择 `main` / `(root)`，保存；
4. 等待几分钟后访问：`https://<用户名>.github.io/<仓库名>/`；
5. 进入仓库 **Actions** 页面确认工作流已启用；定时任务默认每天北京时间 08:00 运行，也可手动点击 **Run workflow** 触发。

## 每日自动更新说明

- 工作流 `.github/workflows/daily-news.yml` 每天 UTC 00:00（北京时间 08:00）运行一次；
- 脚本流程：拉取 RSS → 解析标题 / 链接 / 来源 / 时间 / 摘要 → 去重 → 按时间倒序 → 每板块取 10 条 → 写回 `data/news.json`；
- 有更新时自动提交并推送到 `main` 分支，Pages 随即刷新；
- 单个源失败会自动跳过；某板块全部抓取失败时沿用上一次数据，站点不会白屏。

## 新增 / 更换新闻源

编辑 `scripts/refresh_news.py` 顶部的 `CATEGORIES`，在对应板块的 `sources` 中添加：

```python
{"name": "站点名称", "url": "https://example.com/feed"},
```

支持 RSS 2.0 与 Atom 格式，提交后下一次自动更新生效。

## 注意事项

- 仓库为公开仓库；新闻标题与链接来自第三方公开 RSS，内容版权归原站点所有。
- 美妆板块目前以海外行业媒体为主；如需补充中文美妆媒体（青眼、聚美丽等），确认其 RSS 地址后按上述方式加入即可。
- GitHub 定时工作流在仓库长期不活动时可能被自动禁用，定期检查 Actions 页面即可。
- 新仓库首次推送后，定时触发可能要等待首个整点；可先用 `workflow_dispatch` 手动运行一次验证。
