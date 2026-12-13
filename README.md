# Learning Map · 前端与导书工具

当前入口为 [frontend/studio/index.html](frontend/studio/index.html)。书架、阅读、地图、检索和个人档案均可在本机使用。项目不包含业务后端。真实 AI 问答需另行连接兼容服务。

## 本地预览

在仓库根目录用 PowerShell 运行以下命令。首次使用需要 Node.js、npm 和 Python 3.11 以上版本。

```powershell
cd frontend/studio
npm ci --omit=optional --ignore-scripts
$env:STUDIO_PORT='5215'
python serve.py
```

打开 [本地书架](http://127.0.0.1:5215/)。预览工具只监听本机地址，提供页面和本地书籍资源。导入书籍、配置书库和切换预览端口请看 [Studio 使用说明](frontend/studio/README.md)。

## 仓库根目录

| 路径 | 用途 |
|---|---|
| frontend/studio/ | 当前工作台。下表说明每个文件的分工 |
| frontend/AI学习地图.html | 旧版地图演示，独立于当前工作台 |
| frontend/开发日志.md | 早期 3D 地图的开发记录 |
| .agents/skills/learning-map-import/ | 项目导书技能。SKILL.md 写操作流程，agents/openai.yaml 写名称和提示，references/format.md 约定书包结构 |
| 导入新书.cmd | Windows 导入入口。可双击扫描 inbox，也可以拖入文件或文件夹 |
| .security/scan-config.json | 仓库扫描超时设置，目前是 30 分钟 |
| .gitattributes | Git 文本换行和二进制文件规则 |
| .gitignore | 排除书籍、索引、依赖、缓存及本地配置 |
| README.md | 本说明 |

本地生成的目录不提交到 Git。inbox/ 存待导入文件，.book-tools/ 存导书依赖，.learning-books/ 存已导入书籍。每本书的 book.pdf 是阅读文件，cover.jpg 是封面，book.json 是目录与地图，pages.json 是逐页文本。不要把书库当作缓存清空。

## frontend/studio 文件分工

| 文件 | 用途 |
|---|---|
| index.html | 页面骨架、工具栏、对话框和脚本加载顺序 |
| app.js | 页面导航、主页、路径、档案、目录、详情和操作分发 |
| shelf.js | 书架列表、封面入口、进度和切书 |
| reader.js | PDF.js 渲染、翻页、缩放、划词与书签 |
| search.js | 在浏览器检索逐页文本，索引缺失时用 PDF.js 逐页查找 |
| graph.js | 知识地图布局、连线动画、缩放和个人地图 |
| model.js | 按书保存学习记录、匹配离线示例、调用可选的外部问答接口 |
| chat.js | 对话面板、引用、问答归档和可选的连接设置 |
| book.js | 《C Primer Plus》内置章节与主题数据，不含原书 PDF |
| relations.js | 内置问答案例关联的知识点、章节出处与别名 |
| glyphs.js | SVG 图标及文本转义工具 |
| style.css | 全局布局与阅读、地图等组件基础样式 |
| glass.css | 书架网格、封面、导航和玻璃界面的基础样式 |
| liquid.css | 悬浮控件、透明材质、阅读工具栏与交互动效 |
| liquid.js | 按控件尺寸生成玻璃折射效果 |
| sky.css | 浅蓝背景、配色、字体等最终视觉调整 |
| package.json | 前端依赖清单，包括 PDF.js 和字体 |
| package-lock.json | 锁定安装版本，供 npm ci 复现依赖 |
| node_modules/ | 本机 npm 安装的依赖，不入库 |
| serve.py | 本机预览工具，读取书目并提供页面、PDF、封面、文本资源 |
| import_books.py | 将 PDF 或 EPUB 制成书包，提取目录、封面和正文，按内容去重 |
| bookpack.py | 约定书库位置、校验书包和收集书目 |
| test_bookpack.py | 测试导入、重复文件、目录和异常书包处理 |
| _probe.mjs | 命令行检查 PDF 页数并抽取首页文本 |
| README.md | 运行、导书与团队共享说明 |
| CHANGELOG.md | 各版本中用户可见的变化 |
| 开发日志.md | 历次实现方式、验证过程与已知问题 |

本分支移除了原先的 backend/。若向仍含后端的分支交付前端，请只移入前端和导书相关路径，避免一并删除目标分支的后端。
