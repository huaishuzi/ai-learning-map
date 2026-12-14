# Learning Map · 学习地图

[华为 ICT 赛题 1 · 学习导航演示、团队分工与部署说明](docs/华为ICT赛题1.md)

## 项目介绍

Learning Map 是面向计算机科学初学者的阅读与学习工作台。读者可以在教材里选中一段不懂的内容，带着原文提问，再从回答回到相关章节，沿知识地图查看前置概念和后续主题。归档的问题会逐步形成个人地图。

以《C Primer Plus》第 6 版为例，在 PDF 第 312 页读到数组传参时，可以问“为什么数组传入函数后 sizeof 变小了？”。在回答中打开“原书出处”查看相关章节，或打开“知识地图”回顾数组、指针与参数传递的关系。

| 功能 | 当前支持 |
| --- | --- |
| 书架与阅读器 | 多书切换、阅读进度、目录跳转、全文检索、划词、高亮、笔记和书签 |
| 学习路径与地图 | 精编书包可提供知识关系。新书默认按阅读顺序生成主题，精编后可补充前置关系 |
| 问答与档案 | 书包可附带离线示例。自由问答需单独连接兼容的 AI 服务。个人记录按浏览器来源和书籍分别保存 |

主分支包含 [前端](frontend/)、[业务后端](backend/) 和 [本地工具](tools/)。[exports](exports/) 中的四个书包都可以拖到根目录的“导入新书.cmd”上架。书架只显示已导入的教材。添加教材请看 [导书 README](tools/importer/README.md)。

## 从教材到练习

先导入《微积分》第四版上册。顶栏的「练习」提供 8 类共 30 道原创选择题，其中 6 道提供第二种解法。题目中的页码指向解题所用的教材内容。其他教材也可以自己收题。

1. 在 PDF 阅读器选中文字，或按 S、点击框选图标后拖动选取公式与图形。按 Esc 取消。「收集」保留原图或原文和页码，「收题」可直接用图片出题，也能补写题干、提示、解析和关联知识点。已收题目在练习页点「编辑」修改。
2. 在「笔记 → 收集箱」勾选多条材料合成笔记。整理时可在「练习」里选择历史作答，或在看解析时只收集需要的一步。导出 Markdown 会嵌入已加载的原图。
3. 从「地图」选择知识点，打开「详情 → 关联题型」。练习时可打字或手写，打开原书后点「返回练习」继续。选择题可自动核对，个人收题对照解析后自评。点选卡住的知识点，它会在「我的地图」标记为「待练习」。点该节点可以再练。
4. 答错、不熟练、已掌握分别在 10 分钟、1 天、3 天后进入复习。存在薄弱题或到期题时，「期末混练」从当前筛选范围内优先挑出薄弱题、同题型未练题和到期题，最多 10 道。每道题保留最近 40 次记录。

材料与练习数据按书籍保存在当前浏览器的 localStorage 和 IndexedDB 中，不随 .lmap 分发。移出收集箱不影响已保存笔记与题目。换设备、换端口或清除浏览器数据前请备份重要笔记。

### 可选的 AI 处理

在 AI 对话里登录后，对单条摘录点「AI 提炼」或「AI 识别」，确认后才将所选文字或原图和候选知识点发至后端 `POST /api/v1/qa/refine`。核对预览后点「填入建议」，编辑并保存。文字使用已有 MaaS 配置。图片需另外在后端配置支持图像输入的 `MAAS_VISION_MODEL`，支持 JPEG 或 PNG，最大 2 MiB。没有模型也可手动操作。批量 AI 分组只读取文字，纯图片请先逐条提炼或手动整理。

## 自选笔记与学习记录

打开《微积分》第四版上册，在「探索」点「整理笔记」可直接选用本节的知识点。要整理自己的学习过程，先从第 228 页开始探索，完成后点「整理这次学习」，也可从「笔记 → 探索记录」选择一次历史探索。这里的页码均为 PDF 页码。

- 选择「不明白 ξ 从哪里来」，将平均高度答为 12，回看第 226 页图 6.2。若先答 3，再选「只要可积就可以」，则回看第 225 页的证明与第 83 页介值定理。返回原题后可以回顾当时的选择、提示和验证。
- 选中原书或回答中的文字，点「加入笔记」。可以新建草稿，也可以追加到同一本书的笔记。知识点详情和历史高亮也支持收录。随手记仍可独立使用。
- 在整理页切换材料范围，勾选需要的片段、调整顺序、补写「我的理解」。预览后保存到「笔记 → 我的笔记」，从页码回到原书，或在地图的关联知识点查看。下载按钮导出当前选材和正文的 Markdown 文件。
- 笔记和探索过程按浏览器地址与教材保存在本地。切换端口或设备不会同步。清理浏览器数据前请先导出。旧记录只展示曾保存的信息。关闭编辑页会保留修改为草稿，可选择丢弃草稿恢复上次保存的版本。
- 手动整理不需要模型。登录后点「AI 整理」并确认，才会将选中材料的编号、标题和内容经后端发送给 MaaS。最多 20 条，每条正文最多 2000 字。模型建议标题与分组，不改写摘录或个人正文。可预览后决定是否采用。

笔记界面与本地数据逻辑位于 [notebook.js](frontend/js/notebook.js)，学习记录由 [navigator.js](frontend/js/navigator.js) 与 [diagnosis.js](frontend/js/diagnosis.js) 写入。可选的浏览器测试需要 Python Playwright 与 Edge。导入微积分并启动本地预览后运行以下命令，地址按实际端口调整。测试使用隔离浏览器。

```powershell
python tools/preview/check_notebook.py --url http://127.0.0.1:5215/
python tools/preview/check_collection.py --url http://127.0.0.1:5215/
```

## 共享 AI 精编书籍

组长用 Codex 精编后，双击 **导出书包.cmd** 选择一本已导入的书，将 exports 中的单个 .lmap 文件交给队员。队员把文件拖到 **导入新书.cmd**，刷新书架即可使用。接收端无需 Codex。书包含完整原书和全文，分享前请确认分发权限。详见[导出与接收步骤](tools/importer/README.md#把-ai-精编成果交给队友)。

## 三人分工

| 负责人 | 主要修改位置 | 具体任务与交付 |
| --- | --- | --- |
| 组长 | [tools/importer/](tools/importer/)、[tools/preview/](tools/preview/)、[.agents/skills/learning-map-import/](.agents/skills/learning-map-import/)、[frontend/data/](frontend/data/)、[docs/](docs/) | 维护书包格式和导书流程，核对章节、页码和知识关系，协调接口与验收。根目录的导入脚本和 README 由组长维护 |
| 前端同学 | [frontend/](frontend/) 下的 index.html、[js/](frontend/js/)、[css/](frontend/css/)、[assets/](frontend/assets/) | 做界面、交互和接口调用。提交前走通开书、搜索、提问、地图、返回原书 |
| 后端同学 | 在 [backend/](backend/) 修改服务代码，协作维护 [docs/接口约定.md](docs/接口约定.md) | 提供登录、学科列表和问答服务，确认字段、端口与允许访问的前端地址，提供可用的联调账号和测试数据 |

### 前端任务速查

| 要改的内容 | 从哪个文件入手 |
| --- | --- |
| 页面结构、导航、主页、路径、档案 | `frontend/index.html`、`frontend/js/app.js` |
| 框选、收集箱、笔记 | [collection.js](frontend/js/collection.js)、[notebook.js](frontend/js/notebook.js) |
| 题库、练习、复习 | [question-bank.js](frontend/data/question-bank.js)、[practice.js](frontend/js/practice.js) |
| 书架、阅读器、检索 | `frontend/js/shelf.js`、`reader.js`、`search.js` |
| 地图布局、节点与连线 | `frontend/js/graph.js`。前置关系来自各书包 book.json 的 prior 字段 |
| 对话界面、接口请求、学习记录 | `frontend/js/chat.js`、`model.js` |
| 书籍数据与离线问答 | 书包内的 book.json、frontend/js/model.js |
| 图标与玻璃效果 | `frontend/assets/glyphs.js`、`frontend/js/liquid.js` |
| 基础布局、书架、透明材质、配色字体 | `frontend/css/` 中依次加载 style.css、glass.css、liquid.css、sky.css |

[开发日志](docs/开发日志.md)记录实现细节，[更新日志](docs/更新日志.md)记录用户可见的变化。[archive](docs/archive/) 保存早期 3D 原型和历史资料。

## 本地启动

### 双击打开或用 VS Code 静态预览

用新版 Edge 或 Chrome 打开 [frontend/index.html](frontend/index.html)。首次打开会尝试连接本机已有书库的预览服务（5221、5205、5215）。若没有服务，点「选择书包」，从 [exports](exports/) 多选 .lmap 文件。此后用书架右上角的「＋」继续添加。

静态模式把书包保存在浏览器的 IndexedDB 中，与项目的本地书库分开。后续从同一地址打开会优先显示已选书包。双击文件或静态预览缺少 PDF.js 时使用浏览器自带的 PDF 阅读器。框选、划词和精确的阅读进度同步需要下方完整预览。VS Code 预览若限制脚本或存储，请用外部浏览器打开。

### 完整预览

安装 Python 3.11 或更高版本，以及带 npm 的 Node.js。以下命令在仓库根目录的 PowerShell 中执行。

```powershell
npm.cmd --prefix frontend ci --omit=optional --ignore-scripts
$env:STUDIO_PORT = '5215'
python tools/preview/serve.py
```

打开 [本地书架](http://127.0.0.1:5215/)。首次安装或依赖锁文件变动时再执行第一行。保持运行窗口开启，按 Ctrl+C 停止。未设置 `STUDIO_PORT` 时默认使用 5205。切换端口后，浏览器会使用独立的学习记录。

首次启动若书架为空，请先[导入书包](tools/importer/README.md)。预览服务从本地书库统一读取封面、原书、全文索引和学习数据。

## 提交前检查

1. 用一本已导入的书检索关键词，跳到命中页并添加书签。切换到另一本，确认书签各自独立。
2. 用《C Primer Plus》书包的离线示例检查问答归档、分屏地图和原书跳转。联网联调按[接口约定](docs/接口约定.md)执行。
3. 查看 `git status`，核对提交范围。不要提交个人书库、全文索引、密码或依赖目录。合并独立开发分支时，检查是否意外删除其他成员的文件。
