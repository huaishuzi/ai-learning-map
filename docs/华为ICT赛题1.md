# 赛题 1 · 从看不懂的一步回到原书

[华为 ICT 大赛中国区创新赛官方页面](https://e.huawei.com/cn/talent/#/ict/innovation-details?zoneCode=027425&zoneId=98269700&compId=85132021&divisionName=中国区&type=C002&isCollectGender=N&enrollmentDeadline=2026-11-30%2023%3A59%3A59&compTotalApplicantCount=15819)

## 演示顺序

在已按根目录 README 安装依赖并导入微积分书包的环境中运行 `python tools/preview/serve.py`，打开终端输出的网址。在探索页选择微积分案例。

1. PDF 第 228 页，学生问为什么积分上限函数的导数等于被积函数。第一题故意选 A，把差商的定义和积分中值定理混淆。
2. 进入「积分估值与中值」第 225 页。若还不懂为什么能取到平均高度，进一步回到「介值与零点」第 83 页。
3. 在第 83 页选 C，返回第 225 页选 B，再回第 228 页选 C。返回时题目会变化。展示个人地图和档案，刷新后继续查看本次探索。
4. 联网演示另开一次探索，选中原文后点「看不懂这里」，连接 AI，登录后选择对应教材，点击「用 AI 分析卡点」。只有收到通过校验的模型响应才显示「华为云 MaaS · AI 引导」。模型题没有固定选项顺序。

## 体验知识断点诊断

在微积分第 228 页点「帮我找出卡在哪一步」，选择「不明白 ξ 从哪里来」。如果平均高度选 12，系统会提示检查区间长度。如果选 3，下一问会检查能否用介值定理解释平均高度为什么能取到。展开判断依据，试着手动更正为「导数与切线」，检查能否跳转到 PDF 第 88 页并返回。C 语言数组案例在本机支持填写 int *。

登录后，普通问答可附带一条诊断追问。可直接回复，也可以跳过。独立入口支持主动诊断。每次最多三轮，问题、候选摘要、近期状态、原题作答及诊断回复会发给 MaaS。后端核对回答引文及前置编号，不能保证解释正确。只有主动进入建议的补学步骤才会标为待补学。答题验证单独记录，用户可以更正路线。完整轨迹保存在浏览器。

未连接模型时，教材自查使用预设分支和精确填空匹配。其他主题提供前置自选，仅有阅读顺序的教材保留原文回看。题目与判断逻辑在 frontend/js/diagnosis.js，登录接口为 POST /api/v1/qa/diagnose，处理逻辑在 backend/app/routers/guide.py。

## 当前能力

- 教材引导使用指定版本的精选题。其他主题有足够的摘要时提供概念匹配练习，否则支持回读并自行确认。仅有阅读顺序的书包会标为回看上文。
- 浏览器按书保存问题、回溯位置、作答状态和地图。更换设备不会同步。答对一次代表通过这道题。
- 登录后的 `POST /api/v1/qa/guide` 接收问题、当前概念、最多八个前置候选和上次选择。后端调用 MaaS 并检查返回格式、选项和候选编号，页码由浏览器按书包定位。候选由客户端提供，校验无法保证模型解释的学术准确性。
- 服务器模式会加载 backend/app/contest.py 列出的四种书包中实际提供的文件。书包资源无需登录，部署前请确认导出目录及镜像中仅有获准分发的书包。普通问答和账户使用数据库，学习轨迹仍保存在本机。只向受控演示人员提供账号。

## 三人分工与上云

**组长** 负责赛题要求、开通权限、费用确认与材料。按官方页面核对模板 1、上传截止、演示地址及开源要求。留存华为云码道代码智能体的真实开发、测试、部署操作和结果。只提交实际使用过的产品和记录。

**后端同学** 负责 `backend/app/routers/guide.py`、`backend/app/contest.py` 和 Dockerfile。在华为云码道中使用智能体和 Skills 规划并开通专用 RDS MySQL 数据库、部署应用，按赛题核对 Redis 等资源要求。当前代码未接 Redis。先核对资源、地区、权限和费用再开通。RDS 仅内网可达，使用独立空库和受限账号。使用真实 MaaS 模型完成联调。

**前端同学** 负责 `frontend/js/navigator.js`、`frontend/data/lessons.js`、`frontend/css/navigator.css`。分别录制教材引导和真实模型引导，检查手机布局、跨页返回和断网后的操作。更新教材时用新书包 ID 核对页码、前置关系和题目。

## 同域部署参考

在仓库根目录构建镜像。将下列变量通过云端密钥管理或仓库外仅本人可读的环境文件注入。不要提交真实密钥。

```dotenv
DEBUG=false
SECRET_KEY=<高强度随机串，至少32字符>
DATABASE_URL=mysql+pymysql://<用户>:<编码后的密码>@<RDS内网地址>:3306/<数据库>?charset=utf8mb4
MAAS_BASE_URL=<华为云控制台中兼容OpenAI的基础地址，含版本路径>
MAAS_MODEL=<已开通的模型名>
MAAS_API_KEY=<服务端密钥>
MAX_TOKENS=1600
# 生产保持 false；仅离线演示且无 MaaS Key 时才设为 true
ALLOW_MOCK=false
# 可选：图片选区整理使用的视觉模型名
# MAAS_VISION_MODEL=<视觉模型名>
```

生产推荐使用华为云 RDS for MySQL 8.0，数据库字符集使用 `utf8mb4`，并在 RDS 安全组中仅允许演示 ECS 的内网地址访问。初始化容器与运行容器必须使用**同一个 `DATABASE_URL`**（同一 RDS 库）。初始化前通过安全方式将 12 至 72 字节的临时密码放入当前终端的 `DEMO_PASSWORD` 环境变量；该密码只在初始化步骤提供，不写入部署文档、镜像或仓库文件。初始化只会新建缺失的 navigator 账号，重复运行不会改密码。

```sh
docker build -t learning-navigator .
docker run --rm --env-file /secure/ict.env -e DEMO_PASSWORD learning-navigator python -m app.contest
docker run --rm --env-file /secure/ict.env -p 127.0.0.1:8000:8000 learning-navigator
```

若暂时用 SQLite 代替 RDS，必须把目录持久化到 volume 并挂载到 `/opt/map/.demo-library`，初始化与运行两个容器挂载**同一个 volume**，并使用同一 `DATABASE_URL`（镜像默认 `sqlite:////opt/map/.demo-library/demo.db`）。SQLite 场景只运行单个 worker，不要追加 `--workers 2`，否则并发写入容易锁库。示例：

```sh
docker volume create learning-navigator-data
docker run --rm --env-file /secure/ict.env -v learning-navigator-data:/opt/map/.demo-library -e DEMO_PASSWORD learning-navigator python -m app.contest
docker run --rm --env-file /secure/ict.env -v learning-navigator-data:/opt/map/.demo-library -p 127.0.0.1:8000:8000 learning-navigator
```

`backend/app/contest.py` 启动时会校验 `SECRET_KEY`、`DEBUG=false` 以及 `MAAS_BASE_URL` / `MAAS_MODEL` / `MAAS_API_KEY`；配置缺失或仍是占位值会直接报错退出，不会静默进入 Mock。无 Key 的离线演示必须显式设置 `ALLOW_MOCK=true`（默认 `false`），上线环境禁止开启。`DEMO_PASSWORD` 只在初始化命令提供，见上。

同域反向代理通过 HTTPS 转发到 `127.0.0.1:8000`，可参考 `deploy/nginx.conf.example`（包含 80→443 跳转、安全响应头、请求体上限、登录与推理接口限流和 429、SSE 关闭缓冲、静态资源缓存、gzip 排除 `text/event-stream`、`/api` 与 `/books` 的 Range 透传）。代理读/写超时至少 **180 秒**；`/api/v1/qa/ask/stream` 为 SSE 长连接，必须关闭代理缓冲。检查 `/api/v1/health`：数据库正常时返回 200 且 `db=ok`，数据库不可用时返回 503；`model` 为 `configured` / `unconfigured` 仅表示 MaaS 配置是否完整（不调用真实模型、不返回密钥）。再实际登录并尝试 AI 引导；健康检查无法证明模型可用。演示结束后撤销临时访问并清理计费资源。公开演示前请确认 `/docs`、`/openapi.json` 是否需要对公网开放；当前服务默认暴露，如不公开请在 Nginx 层限制或仅内网开放。

本地测试可在安装前后端依赖后运行 `python backend/test_navigator.py` 和 `python -m unittest discover -s tools/importer`。前者使用临时 SQLite 和模拟模型，不能替代镜像构建、码道实践、云资源开通和线上验收。
