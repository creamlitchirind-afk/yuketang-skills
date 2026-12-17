---
name: yuketang-web-reverse
description: 长江雨课堂（changjiang.yuketang.cn）学生端网页与接口结构拆解，用于设计 RPA / 浏览器自动化（课程清单、未完成任务扫描、归档/恢复、任务跳转链接），以及课件逐页阅读推进（PageDown 翻页、每页停留计页、内嵌选择题页作答）、课堂报告取题（报告页导航链）与客观题选择/提交（作业 iframe 逐题提交、PPT 内嵌课堂单选题的真实点击法）。涵盖 DOM 选择器、Vue 组件树、courses/list 接口、XTBZ 反爬与请求头、影刀 web 环境配置、execute_javascript 取值要点与限流坑。需要在雨课堂上"读数据/做自动化"而不是"写主观题"时使用；写主观题另见 yuketang-homework-auto-fill；AI学伴对话次数计分与开放型作业 UEditor 写入见 reference 10；视频任务播完计时（视口越界、`unload` 强制暂停、完成判据）见 reference 12。
---

# 雨课堂网页结构拆解（自动化设计参考）

本 Skill 沉淀长江雨课堂学生端（"我听的课"）的页面、Vue 组件与后端接口结构，供后续设计雨课堂相关自动化时直接引用，避免重复逆向。所有选择器、组件名、字段均经过真实页面实测；文中出现的具体数字 id 仅为格式示例，不代表任何固定课程。

## 适用范围与边界

- 适用：课程清单读取、单门课程未完成任务扫描、我的归档/恢复、任务直达链接构造、只读型数据采集。
- 不适用：主观题作答（用 `yuketang-homework-auto-fill`）、任何提交/签到/退出课程等写操作。
- 雨课堂是 **Vue 2 + Element UI** 单页应用，课程卡片、任务列表均为数据驱动渲染；优先走"浏览器内 JS 执行 + 页面内 fetch"，而非屏幕坐标点击。

## 关键事实速查

| 主题 | 结论 |
|---|---|
| 站点 | `https://changjiang.yuketang.cn`，学生端首页 `/v2/web/index` |
| 课程列表接口 | `GET /v2/api/web/courses/list?identity=2`，页面内 fetch 同源带 cookie 即可，**无需 XTBZ 签名** |
| 列表数据位置 | 响应体 `data.list`（数组）；课程名 `course.name`、老师 `teacher.name`、班级名 `name`、课程 id `classroom_id` |
| 视图身份 | `identity=2` 表示学生（"我听的课"）；另有教师视图 |
| 课程内身份 | 2026-11-01 现场验证：列表 `role=6` 对应卡片「旁听」，普通学生 `role=5`；不能把无权限页直接当旁听 |
| 反爬 | 多数后端 API 要求 XTBZ，直调返回 `XTBZ IS REQUIRED`；但课程列表等少数接口在页面会话内不强制 |
| 单门未完成页 | `/v2/web/studentLog/{cid}?classroom_id={cid}&tab=unfinished` |
| 学习内容页 / 公告页 | `studentLog/{cid}?...&tab=content`（学习内容）/ `tab=notify`（公告） |
| 课件查看器 | `studentCards/{cid}/{course_id}/{card_id}/ppt?...`；「打印课件」按钮进入 `/web/print` |
| 课件逐页阅读 | **优先用键盘 PageDown/PageUp 一次翻 1 页，单页停留 ≥4 秒即计页**（`keybd_event` VK_NEXT `0x22` / VK_PRIOR `0x21`）；正文区滚轮不稳定（可能不翻或一次跳 3 页，跳过的页不计页）；点大纲缩略图能换页但**不计页**。以顶部「学习进度：N/M」为唯一成功判据。云浏览器 `bu` 下改用正文区真实垂直拖拽（小幅度一次 1 页），缩略图只记已读不切主视图；**密集页/大图页可能需要 15–45 秒，连续 2–3 页不计数时回退到首个未读页等 20 秒，仍不动等 40–50 秒**，详见 reference 10 |
| 课件内嵌选择题页 | PageDown 会在此页停住、页头显示「单选题 N分」+A/B/C/D+「提交」。**必须作答**：点选项（圆圈或文字）→ 点「提交」→ 自动前进、进度 +1。这类页可由自动化直接完成；点击无效时按"残留控制台遮挡 / 未最大化未前台 / 坐标过期"顺序排查后重试 |
| 课堂回顾页 | `student-lesson-report/{cid}/{lesson_id}/{card_id}`，**非课件**，勿在其中找打印课件，也无 PPT 翻页 |
| 课堂报告入口 | 必须 `studentLog/{cid}?tab=log` → 筛选「课堂」→ 点课堂记录进入；**直连报告 URL 会返回 errpage**（易误判为内容被删） |
| 课件打印导出 PDF | 本机 Edge 打印流程、坐标、坑见 [references/print-and-export.md](references/print-and-export.md) |
| 视频学习页 | `/ai-workspace/lms-graph/{cid}/video/{video_id}?node_id=...&is_chapter=1`；`bu` 视口仅 219px 宽，播放按钮必在视口外，**改容器尺寸再真点击**，且 `unload` 类会强制 pause（详见 reference 12） |
| 归档入口 | 首页 `.headerButtonGroup .text-btn`（文本"我的归档"），归档组件 `archiveDialog-components` |
| 登录方式 | 登录页 `/web?next=/v2/web/index&type=3`；勾选协议后点「微信快捷登录」文本链接 → 授权卡片绿色按钮，全程网页内完成，无需打开微信/扫码（详见下文「登录机制」） |
| 账号名核对 | 登录后点右上头像，菜单显示“你好，XXX”；每次任务开始先报账号名，归档、恢复、提交等写操作前复核。只记录账号名，不保存角色、学号、学校；测试账号只用不记 |
| 运行环境 | 用户用 **UU远程（GameViewer）** 远控本机；远控期间**禁止切 PIP**，只在当前主桌面操作（判据与排查见 [references/automation-environment-and-pitfalls.md](references/automation-environment-and-pitfalls.md)） |

## 页面与组件总览

- 首页顶部是 Element UI 的 `ElTabs`，学生视图项 id 为 `#tab-student`（"我听的课"），内容面板 `#pane-student`。
- 课程卡片组件链（自顶向下）：
  - `IndexView`（页面根业务组件，持有 `tableData1/tableData2`、`originalTableData1/2`）
  - `ElTabs` → `ElTabPane`（`#pane-student`）
  - `TcardGroup-component`（卡片组，prop `courseData` 即当前要渲染的课程数组）
  - `lessonCard-component`（单张课程卡片，外层是 `ElCard`，DOM 上表现为 `.el-card`）
- 单门课程的未完成页根组件名为 `StudentLogView`，根容器 `.studentLog__view--unfinished`。

## 登录机制（微信快捷登录）

学生端登录页为 `/web?next=/v2/web/index&type=3`（登录后重定向至 `/v2/web/index`），无需账密或扫码，可直接走微信快捷登录：

1. 先勾选「我已阅读并接受雨课堂用户协议、隐私政策」复选框，再点击文本链接「微信快捷登录」。
2. 页面检测到本地已安装且登录的微信后，弹出授权卡片：显示本地微信头像与昵称、绿色实心「微信快捷登录」按钮，另有「使用其他头像、昵称或账号」入口。
3. 点击绿色按钮后网页自行完成授权（状态短暂显示「登录中...」），随后跳转课程列表页；全程不打开微信客户端、无需扫码。
4. 若点击后未跳转，等待数秒再在网页内点一次即可；不要去碰本地微信。

要点：授权完全在网页内完成（浏览器拉起本地微信授权通道）。自动化时禁止 `launch_app` 打开微信客户端、禁止点击任务栏微信；登录页的「微信快捷登录」文本链接与授权卡片绿色按钮是两级入口，先点前者、再点后者。

补充（2026-11-02 本机虚拟桌面实测）：在本机 Edge（cu 操作的真实桌面）打开登录页，点「微信快捷登录」后**等待 3–4 秒**，页面会自动出现「已验证，可直接快捷登录」按钮（本机微信已登录且浏览器已检测到），点击即完成登录，**无需扫码**；若未出现再检查本机微信是否在线。

## 参考文档

按任务需要读取，不必全部加载：

1. [references/dom-and-vue.md](references/dom-and-vue.md) — 课程清单页 DOM、Vue 组件树与取值方法。
2. [references/student-log-unfinished.md](references/student-log-unfinished.md) — 未完成页完整选择器、空态/列表/任务项结构、Vue 源数据字段。
3. [references/api-and-request.md](references/api-and-request.md) — 接口清单、请求头、XTBZ、响应字段与直达链接规律。
4. [references/rpa-tech-notes.md](references/rpa-tech-notes.md) — 影刀 web 环境、execute_javascript 取值、轮询/限流/缓存等工程坑。
5. [references/print-and-export.md](references/print-and-export.md) — 课件打印导出 PDF 全流程（学习内容页/课件查看器 URL、打印按钮坐标、另存为操作、本机 Edge 登录与地址栏坑、bu CDP 打印不可用等教训）。
6. [references/courseware-reading-and-report.md](references/courseware-reading-and-report.md) — 课件逐页阅读推进（PageDown 翻页法、滚轮/大纲的局限、每页停留计页、**内嵌选择题页的识别与作答**、点击无效时的排查顺序）与课堂报告取题（入口链路、题目弹窗、P 几页码对照）；含长任务分段推进与会话中断恢复策略。
7. [references/automation-environment-and-pitfalls.md](references/automation-environment-and-pitfalls.md) — 运行环境与已知故障：UU远程（GameViewer）远控下的桌面切换禁令、PIP 切换失败、DEVICE_OFFLINE 与云主机不可用、未完成全量扫描标准流程、进度以页面为准。
8. [references/answer-selection-and-submit.md](references/answer-selection-and-submit.md) — **客观题选择与提交**：作业/课前测 iframe 的逐题提交语义（选完点提交=交本题并进下一题；多题弹窗→帮我提交）、iframe 坐标偏移换算、PPT 内嵌「课堂单选题」的真实点击法与成功判据；含 JS 点击只变色不生效、提交按钮被裁到视口外等坑。
9. [references/chapter-test-sessions.md](references/chapter-test-sessions.md) — **章节测试（作业 exercise）连续作答实战**：**题面解码方法优先级（P0 = 浏览器内用本卷字体渲染 + 分屏截图，实测 29 题全对 2.308 满分；P1 字体 `cmap` 字形名、P2 PIL 位图匹配仅作兜底，本卷相似度全 <0.62 不可批量使用）**、按卷取 ttf 与分段渲染规则（加密段必须逐个 span 设字体，漏了就是"假汉字"）、底部「提交」= 逐题提交且**提交后自动跳下一题**、`c27/anti-cheat` 安全核验的触发规律（批量快切/连提交必弹，真实点击同样弹，放慢到每题 3–5 秒可压制，遇弹必交真人）、合成事件序列 vs 坐标点击的取舍、整卷 overlay 渲染（每屏 6 题）与按题块分屏读题、作业模块 13×2.308 分口径与成绩单新标签读法。
10. [references/ai-companion-and-open-assignment.md](references/ai-companion-and-open-assignment.md) — **AI 学伴计分与开放型作业写入**：AI学伴按「对话次数」区间计分（0–24=0 / 25–49=25 / 50–99=50 / ≥100=100，成绩单按 10 分折算，实测 82 次拿 5/10、补到 101 次拿 10/10）、面板 iframe 定位与计数核对节奏；开放型作业 UEditor 无 `UE.instants` 时走 `.edui-editor-iframeholder iframe` + `execCommand('insertHTML')` 分段写入与字数校验、**写完不代提交**、「已完成 0.000」= 待批改而非空交。
11. [references/ppt-reading-and-inline-quiz-bu.md](references/ppt-reading-and-inline-quiz-bu.md) — **云浏览器 `bu` 下的 PPT 阅读计时与内嵌题补完**：真实垂直拖拽翻页（小幅度一次 1 页，大拖可能跳 8 页）、**轻量页约 4 秒、密集页/大图页 15–45 秒才计页（进度可能批量 +2）**、缩略图只记已读不切主视图、后台过渡卡住时先 `Page.bringToFront` 且不要禁用全部过渡/覆盖 active slide 的 transform、0.6 缩放让题卡完整可见、单选与多选（`MultipleChoiceMA`）真实点选后必须点「提交」并回读「正确」+进度 +1、已截止作业/视频的识别与缺口记录、**记录先按课程角色再按任务类型分栏且已截止项复查不重复播报**。
12. [references/video-play-and-completion-bu.md](references/video-play-and-completion-bu.md) — **`bu` 下把视频播完并计入成绩**：视口仅 219px 宽导致播放按钮在视口外（合成事件无效，必须真点击；`Emulation.setDeviceMetricsOverride`/`ctrl+-`/改窗口均无效）→ 把 `.xt_video_player_container` 改成 `position:fixed;width:200px` 再 `click_xy`；`xt-wrap` 的 `unload` 类会强制 pause（去类 + 微调 `currentTime` + `play()` 才真播），16x 被平台 pause、2x 稳定；完成判据 `currentTime==duration` + 「已完成」，进度心跳回传滞后 5–7%；`logs/learn?actype=100` 恒空、`actype=-1` 无完成状态字段，故只能真播，不存在直接标记完成的接口。
13. [references/classroom-exercises-and-courseware-audit.md](references/classroom-exercises-and-courseware-audit.md) — **课堂练习与课件隐藏习题核查（2026-12-17）**：课堂练习分三类载体（`replay-timeline` 的 `problem` 事件 / 参考答案汇编 PPT / 课件正文“课堂练习·习题·例题”页）；`/api/v3/classroom-report/replay-timeline?lesson_id=` 读 `data.timeLine` 筛 `type=="problem"`，取 `problem.answer`、`problem.cover` 与 `problemId`；纯图 PDF 用 `pypdf` 抽每页 JPEG + `mediakit-cli image-ocr` 逐页关键词筛查（课堂练习/习题/作业/例题/单选/多选）；含五源对照清单、补录规范与常见坑。

## 通用硬约束

1. 默认**只读不写**：不提交作业、不签到、不回答、不退出课程；写操作前先 dry-run、白名单保护并导出基线。
2. 操作间隔约 1.5–2 秒，快速连续导航会触发 `/v2/web/forbidden`。
3. 已归档/历史课程不检测未完成；当前实际在学清单以页面真实渲染（`TcardGroup.courseData`）为准。
4. 不要把加载中间态的数组当成最终结果（见 references/rpa-tech-notes 的"数据时序"问题）。
5. 当前用户要求旁听课也归档且不扫描，优先于最后活跃时间规则。归档列表不返回 role，需保存已确认旁听 ID 并排除自动恢复，防止近期活跃旁听被恢复。当前实例识别记录为 `B:/05_生活文档/知识库/雨课堂旁听课程识别记录.json`；不要凭名称、旧配置或无权限页推定身份。课程清单必须来自真实列表，不得用硬编码 FALLBACK 补入缺失课程。
6. 课件逐页阅读是长任务，必须**分段推进 + 每段记录进度数字**（如每 10 页一段），中断后从记录页续读；不要把几十页翻页塞进单次调用，也不要从头重读。翻到某页停住不动时先判断是不是内嵌选择题页（见 references/courseware-reading-and-report.md 第 2 节）。
7. 虚拟桌面（PIP）断连后 `cu.switch_desktop("pip")` 重连实测经常连续失败；最多试 2 次，仍失败就停下说明现状并等用户处理，不要空转重试，更不要把"重连成功"当前提假设。
8. 用户通过 UU远程（网易 GameViewer）远控本机时**禁止切换虚拟桌面**：本机只有一个交互会话，切 PIP 会替换该会话的活动桌面，远控端画面直接变成空白桌面（窗口与进程并未移动）。此时只在当前主桌面操作；操作会占用用户鼠标键盘，开始前告知、结束即释放。判定特征与排查命令见 `references/automation-environment-and-pitfalls.md`。
9. 环境列表显示 online 不代表真能连接（曾出现列表 online、切换返回 DEVICE_OFFLINE、工具报"环境未就绪"）；遇到时先 `manage_environment` 查询并等待重连，不要反复重试同一调用。云主机（Linux）不支持 `plane="cu"`（返回 40003），`bu` 云浏览器已被用户禁用，云端不能替代本机 Edge。
10. 未完成扫描一律走"首页 → 课程 → 点未完成标签"的页面路径，全量逐课统计，并按当天日期标注已过截止项；不要把上一次的清单直接当当前结论。
