# Learning Map 开发交接 · 2026-12-14

## 接手起点

仓库 niceapplezz/Learning-map，本机请进入 C:/Users/29621/Documents/ChatGPT/工作环境/Learning-map-main。同级另有 Learning-map，注意核对 git status -sb。当前分支 codex/ict-learning-navigator，恢复提交 718d68c 与用户选定的 c21158e 文件树完全相同。之后只加本文。未推送。保留用户手写的注意事项文件。

用户选定「人工框选与 AI 整理」版。后来的统一路由、独立登录弹窗和默认书架已撤回。060326b、e06112b 仅供查阅。当前默认进入探索，顶栏可打开书架。切书会重新加载，浏览器返回和跨模块恢复仍有缺陷。

## 启动和端口

在仓库根目录用 PowerShell。已有依赖可跳过 npm 安装。先打开 5221 检查现有服务，避免重复启动。

~~~powershell
npm.cmd --prefix frontend ci --omit=optional --ignore-scripts
$env:STUDIO_PORT='5221'
python tools/preview/serve.py
~~~

- 本次前端实测 http://127.0.0.1:5221/ 。脚本默认 5205，README 示例 5215。固定使用 127.0.0.1 和原端口，换域名、端口或浏览器会看到另一份记录。预览服务按 book 参数注入教材目录和数据，直接打开 HTML 会缺书。
- 可选后端在 backend 目录按 requirements.txt 和 .env.example 配置，执行 python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 。检查 http://127.0.0.1:8000/api/v1/health 和 /docs。前端 AI 对话中连接后端，登录并选学科。8000 是配置值，未确认常驻。
- 华为云比赛同源入口 app.contest:app，见 [部署说明](华为ICT赛题1.md)。本地分端口联调注意 DEBUG 与 CORS。密钥仅放服务端，配置 MAAS_BASE_URL、MAAS_MODEL、MAAS_API_KEY，图片另需 MAAS_VISION_MODEL。真实云模型效果尚未验证。

## 现有能力与代码

[微积分练习](http://127.0.0.1:5221/?book=07098d21ea0f4ad6c42020ac562d2ca3a070265cd02572d68d09b447ab7438ee&open=practice) 可将末尾 practice 换成 crop、case、notes 或 inbox。链接进入后会移除 open 参数。

- frontend/index.html 加载原生 JS。frontend/js/app.js 负责页面和事件，shelf.js 管切书，reader.js 用 PDF.js。按 S 框选公式，collection.js 保留图与页码，支持收集、提炼和收题。notebook.js 支持多选、草稿和 Markdown 导出。图片存 IndexedDB，其他个人记录主要在 localStorage，未云同步。
- navigator.js、diagnosis.js 管探索和断点验证。graph.js 连接前置知识、题型和用户标记。practice.js 管草稿、错题和期末混练。frontend/data/question-bank.js 有微积分 8 类 30 道原创题，6 道含第二解。自收题手动自评。
- backend/app/routers/guide.py 提供 /api/v1/qa 下的 diagnose、guide、refine、organize。单条识别用户确认后发送，批量分组只读文字。导书见 [导书说明](../tools/importer/README.md)。exports 有微积分、网络、数据结构和 C Primer Plus 四个 .lmap。教材统一导入，不需要单独传入 PDF。书包不含个人记录。

## 下一步建议

1. 优先画清书架、阅读器、练习和笔记的返回路径。用「题目 → 查原书 → 返回」验收，保留题目、草稿和滚动位置，避免临时查阅改写进度。先小范围改，保留白色玻璃和浅蓝风格。
2. 围绕一道微积分错题，串起诊断、回看原文、自选整理、同型新题验证、期末复习。区分独立答对、提示后答对和自评，避免凭一次错题判定薄弱点。
3. 联调真实视觉模型，以公式、图表、跨页例题测识别质量，保留人工校对。再设计跨书题库格式与个人数据备份。

提交前在根目录运行 python tools/preview/check_collection.py --url http://127.0.0.1:5221/ 和 python tools/preview/check_notebook.py --url http://127.0.0.1:5221/ （Python Playwright 和 Edge），以及 python backend/test_navigator.py。团队分工详见 [README](../README.md)。
