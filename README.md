# 雨课堂与学习通工具集

把长江雨课堂、学习通（超星）学生端的重复操作，沉淀成 **AI 可直接加载的技能包**；另附一个不调用 AI 的本地课程工作台。

课程多、待办散、课件要一页页翻、作业题面还做了字体混淆——这个仓库把这些"怎么点、怎么读、怎么核验"固化成 `SKILL.md`，让 AI 按固定流程执行，而不是每次从零摸索。

## 30 秒看懂

| 你想做的事 | 用哪个 | 要不要 AI |
|---|---|---|
| 看自己有哪些课、哪些作业没交 | [`course-workbench/`](course-workbench/README.md)（本地仪表盘） | 不需要，也不用 API Key |
| 让 AI 扫一遍未完成、按课程归并汇报 | `yuketang-unfinished-watch/` | 需要宿主 AI + 浏览器 |
| 让 AI 逐页读课件、取课堂报告题目 | `yuketang-web-reverse/` | 需要宿主 AI + 浏览器 |
| 让 AI 把主观题答案填进 UEditor | `yuketang-homework-auto-fill/` | 需要，且**只填不提交** |
| 学习通只读巡检（课程、资料、任务点、成绩） | `xuexitong-capabilities/` | 需要宿主 AI + 浏览器 |

## 适用边界

- 只在**本人账号、本人课程**范围内使用，遵守学校与平台规定。
- **只读优先、不代提交**：默认只读取与统计；只有你当轮明确点名，才作答并提交。
- 不存你的数据：账号、Cookie、课程名、班级 ID、成绩、作业原文都不进仓库。
- 不提供代刷、代考、多账号能力。

> **给 AI：首次拉取先读 [AI_START_HERE.md](AI_START_HERE.md)。**
> **给人：想直接看课程，进 [`course-workbench/`](course-workbench/README.md)。**

工作台只覆盖“课程 + 活动/事项”这一层，**不替代技能库**。课件逐页阅读、课堂报告取题、测验/考试题面、作业填写、学习通 15 项只读能力等，仍走技能层。

## 技能层（主体）

| 技能 | 用途 |
|---|---|
| [`yuketang-web-reverse`](yuketang-web-reverse/SKILL.md) | 学生端网页与接口结构拆解：课程清单接口、单门课程未完成扫描、课件逐页阅读推进（PageDown 翻页、每页停留计页、内嵌选择题作答）、课堂报告取题、课件打印导出、客观题选择与提交（作业逐题提交 / PPT 内嵌单选题真实点击法 / 云浏览器下的拖拽翻页与阅读计时）；含运行环境与故障排查 |
| [`yuketang-homework-auto-fill`](yuketang-homework-auto-fill/SKILL.md) | 主观题作业自动填写：定位 UEditor → 官方 API 写入 → 读回校验 → **不提交**，把纯文本答案交给用户自行提交 |
| [`yuketang-unfinished-watch`](yuketang-unfinished-watch/SKILL.md) | 未完成待办巡检与汇报：每轮自动发现全部课程、按课程名归并同名班次报「N 门课（M 个班次）」、只读扫描未完成、剔除已超时/已截止/未签到/上课中等不可做项、与基线比对新增、可选 Qmsg 推送 |
| [`xuexitong-capabilities`](xuexitong-capabilities/SKILL.md) | 学习通（超星）网页版只读能力台：登录检查、课程清单、资料清单与 dataId 下载、章节任务点、作业/考试清单、学习记录与逐次积分、AI实践元数据、自测/非空错题集、PPT→PDF，以及课程/资料/作业/任务点增量巡检；默认不提交、不签到、不改分 |

## 工作台（补充）

`course-workbench/` 是一个单机、单用户、单活跃平台的本地课程工作台：

- **不调用 AI**：启动本地 NiceGUI，用 Playwright + 专用 Edge 配置只读长江雨课堂接口，数据写入本地 SQLite，页面直接展示。
- **只读**：不签到、不答题、不提交作业、不刷课、不进入考试。
- **浅色仪表盘**：左侧课程导航与搜索、顶部来源/上次成功状态、KPI 卡片、课程详情、全部事项列表；窄屏可用。
- **独立运行**：不需要大模型、API Key，也不导入任何 `SKILL.md`。真实长江模式依赖 Windows + Edge + 用户自己的登录态；学习通当前为演示数据。

从仓库根目录启动：

```powershell
cd course-workbench
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe app.py
```

打开 `http://127.0.0.1:8765`。首次使用先运行 `course-workbench\登录雨课堂.bat` 完成登录，再点页面右上角“刷新”。详见 [`course-workbench/README.md`](course-workbench/README.md)。

## 目录结构

```text
AI_START_HERE.md                        # 给执行本仓库的 AI 的启动说明
README.md                               # 本文件
course-workbench/                       # 补充层：不调用 AI 的本地课程工作台
├── app.py
├── core/ · models/ · platforms/ · services/ · ui/ · tools/
├── tests/
└── README.md
yuketang-web-reverse/
├── SKILL.md
└── references/
    ├── dom-and-vue.md
    ├── student-log-unfinished.md
    ├── api-and-request.md
    ├── rpa-tech-notes.md
    ├── print-and-export.md
    ├── courseware-reading-and-report.md
    ├── answer-selection-and-submit.md
    ├── chapter-test-sessions.md
    ├── ppt-reading-and-inline-quiz-bu.md
    ├── ai-companion-and-open-assignment.md
    └── automation-environment-and-pitfalls.md
yuketang-homework-auto-fill/
└── SKILL.md
yuketang-unfinished-watch/
└── SKILL.md
xuexitong-capabilities/
├── SKILL.md
├── capabilities-menu.md
├── capabilities-panel.html
├── references/
├── scripts/
├── track/
└── data/
docs/
└── course-extraction.md
```

## 学习通能力台

学习通部分与雨课堂技能共用同一套“只读优先”约定，但入口与页面结构不同：登录走学习通 App 扫码，课程入口在个人空间，作业/学习记录/考试等 iframe 多数跨域，需要把 iframe 的 `src` 当顶层 URL 打开后再读。

- 能力菜单：`xuexitong-capabilities/capabilities-menu.md`
- 页面结构：`xuexitong-capabilities/references/chaoxing-web-structure-20261123.md`
- 核验摘要：`xuexitong-capabilities/references/verification-20261123.md`
- 巡检脚本：`xuexitong-capabilities/track/README.md`
- 数据目录：`xuexitong-capabilities/data/` 只保留说明；运行数据在仓库外生成，避免个人课程/成绩入库。

## 方法文档

| 文档 | 内容 |
|---|---|
| [`docs/course-extraction.md`](docs/course-extraction.md) | 课程全量提取方法（2026-11 实战沉淀）：三层结构落点、`logs/learn` 分区与类型矩阵、作业两套链路（试卷 type 4 / 作业 type 19）、题面字体混淆与截图取证、课件进度与正文接口、成绩单模块口径、**"未批改 ≠ 0 分"的分数判读顺序**、批量提取的标签页与进程卫生、查重与落盘结构、8 条常见坑、13 项检查清单 |
| [`yuketang-web-reverse/references/chapter-test-sessions.md`](yuketang-web-reverse/references/chapter-test-sessions.md) | 章节测试连续作答实战（2026-11-17 初版 / 2026-11-18 补充实测）：**题面解码方法优先级（P0 浏览器内本卷字体渲染 + 分屏截图，实测 29 题全对拿满 2.308；P1 字体 `cmap` 字形名 / P2 PIL 位图匹配仅兜底，本卷相似度全 <0.62）**、每份试卷一套独立 `exam_font_*.ttf`、加密段必须逐个 span 设字体（漏设/`font-size:0` 都会得到假汉字或空白）、底部「提交」= **逐题提交、提交后自动跳下一题**、`c27/anti-cheat` 安全核验触发规律与压制（放慢到每题 3–5 秒，遇弹必交真人）、合成事件 vs 坐标点击取舍、整卷 overlay 每屏 6 题 + 按题块分屏、13×2.308 分口径与成绩单新标签读法、14 条坑 |
| [`yuketang-web-reverse/references/ppt-reading-and-inline-quiz-bu.md`](yuketang-web-reverse/references/ppt-reading-and-inline-quiz-bu.md) | 云浏览器 `bu` 下的 PPT 阅读计时与内嵌题补完（2026-11-17 初版 / 2026-11-18 传感器四实验补充）：缩略图不切主视图、真实拖拽翻页、**轻量页约 4 秒、密集页 15–45 秒才计页（进度可能批量 +2）**、后台过渡卡住与 z-index 残留处理、0.6 缩放、单选/多选真实点选 + 「提交」回读、已截止作业/视频判断、**按角色/任务类型分栏记录且已截止项复查不重复播报** |
| [`yuketang-web-reverse/references/ai-companion-and-open-assignment.md`](yuketang-web-reverse/references/ai-companion-and-open-assignment.md) | AI 学伴计分与开放型作业写入（2026-11-23 实战）：AI学伴**按对话次数区间计分**（0–24=0 / 25–49=25 / 50–99=50 / ≥100=100，成绩单按 10 分折算；实测 82 次 5/10 → 101 次 10/10）、面板 iframe（`chatbot-window?chat_window_id=…`）定位与计数核对节奏；开放型作业 UEditor **无 `UE.instants`** 时走 `.edui-editor-iframeholder iframe` + `execCommand('insertHTML')` 分段写入 + 字数读回校验、**只写不代提交**、「已完成 0.000」= 待批改而非空交；含成绩单总分/模块正则与读数联动 |
| [`yuketang-web-reverse/references/classroom-exercises-and-courseware-audit.md`](yuketang-web-reverse/references/classroom-exercises-and-courseware-audit.md) | 课堂练习与课件隐藏习题核查（2026-12-17）：平台随堂题藏在 `replay-timeline` 的 `problem` 事件而非活动列表；参考答案汇编与课件正文内页“习题/例题”可能互缺；纯图 PDF 逐页 OCR 关键词筛查、五源对照清单、补录备份规范与常见坑 |

## 使用约定（重要）

- **只读优先**：默认只做读取与统计，不提交作业、不签到、不退出课程；学习通部分同样只读。
- **不代提交（默认）**：未获用户当轮明确点名时，作业填写完成后仍由用户自行核对并提交。
- **提交例外**：仅当用户当轮明确点名要完成某份作业/某个课件题时，才按 [`answer-selection-and-submit.md`](yuketang-web-reverse/references/answer-selection-and-submit.md) 作答并提交；客观题在用户明确要求下可按该文 `bib` 全链路默认自动提交，主观题仍只填不交；逐题核对答案，交付里写清提交了什么；遇验证码/守卫弹窗立即停手交用户。
- **合规使用**：仅在本人账号、本人课程范围内使用，遵守学校与平台规定。
- **数据不入库**：账号、Cookie、Token、二维码 uuid、课程名、班级 ID、成绩、出勤、作业原文与课件原文件都不写入公开仓库；学习通运行数据写到仓库外的 `XT_WATCH_DIR`。
- 文中出现的课程 id、班级 id 仅为格式示例，不代表任何固定课程。

## 安装

技能层：把需要的技能目录复制到 Agent 的 skills 目录即可，例如：

```bash
cp -r yuketang-web-reverse yuketang-homework-auto-fill yuketang-unfinished-watch xuexitong-capabilities ~/.doubao/agent_mode/workspace/.skills/
```

工作台：按上面的 PowerShell 命令在 `course-workbench/` 内创建独立 `.venv`，不影响技能层。

## 测试

工作台测试：

```powershell
cd course-workbench
.\.venv\Scripts\python.exe -m pytest -q
```

仓库根目录的 GitHub Actions 会对 `course-workbench/` 执行同一套测试；工作台目录内也保留独立的 workflow 文件，便于单独复制。

## 许可

MIT，见 [LICENSE](LICENSE)。
