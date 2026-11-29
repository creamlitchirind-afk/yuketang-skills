# scripts 使用说明

- `*.js` 是浏览器片段，不是 Node 脚本。云浏览器按既有 `bu` 片段方式执行；内置浏览器 `bib` 执行时要显式返回 IIFE 结果，文件头 `//` 注释不能直接跟在 `return` 后，需先移除。
- `course-list.js`：个人空间“课程”页执行，读课程卡片基础字段。
- `materials-list.js`：课程“资料”页执行，读文件/文件夹行与 `dataId`。
- `chapter-list.js`：课程“章节”页执行，或把 `frame_content-zj` 的 src 当顶层页执行。
- `homework-list.js`：作业列表页执行；跨域时先把 iframe 的 src 当顶层 URL 打开。
- `exam-list.js`：考试列表页执行；空页与非空页均可读，返回标题、状态、时间和客户端限制，不进入考试。
- `study-record.js`：学习记录页执行；跨域时先把 iframe 的 src 当顶层 URL 打开。
- `score-detail.js`：课程原页“学习记录→课程积分→详情”打开的“学生积分详情”页执行；返回分类汇总与逐次积分，不返回姓名、学号或教师姓名。
- `activity-list.js`：课程“任务”页执行；读活动分组、类型、标题、结束时间和学生入口，核对页面声明数量。
- `ai-practice-detail.js`：单个 AI实践页执行；只读任务元数据、任务要求、上传区与代码框是否为空，不返回答案或代码正文。
- `self-test-list.js`：课程“自测”页执行；只读标题/题量，不触发 `goTest()`。
- `wrong-questions.js`：课程“错题集”页执行；空页返回 `rows: []`，非空页读题目、选项、答案与解析，不点删除。
- `iframe-diagnose.js`：任意学习通页面执行，输出 iframe 拓扑与跨域状态。
- `convert-ppt-to-pdf.ps1`：本机 PowerPoint COM 转 PDF；默认输出到模块的 `data/pdf`，不修改原件。

所有片段只读；不包含提交作业、签到、改分、进入答题等写操作。

输出中的 `enc`、`stuenc` 等会话令牌不要写入公开文档或截图台账。
