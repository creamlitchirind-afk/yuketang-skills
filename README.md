# 自用课程工作台（P1）

单机、单用户、单活跃平台的课程工作台。P1 已接入长江雨课堂真实只读数据；学习通仍为 P2 入口，当前只使用演示数据。不做自动签到、答题、刷课或考试辅助。

## 运行

```powershell
cd B:\03_开发项目\自用课程工作台
.\.venv\Scripts\python.exe app.py
```

打开 `http://127.0.0.1:8765`，点右上角“刷新”。默认读取长江雨课堂；如果提示需要登录，先运行：

```powershell
.\登录雨课堂.bat
```

登录脚本会打开专用的 Edge 持久化窗口；登录成功后自动退出。登录态保存在：

```text
%LOCALAPPDATA%\自用课程工作台\browser-profile\edge
```

工作台每次刷新都用 Playwright 启动同一份配置，只读请求课程、课程日志和截止事项，刷新结束后关闭浏览器，不占用窗口。

数据目录默认在 `%LOCALAPPDATA%\自用课程工作台\data\`：

- 真实模式：`real.sqlite3`
- 演示模式：`demo_mock.sqlite3`

两者独立，不共用账号表和数据表。旧版留下的 `demo.sqlite3` 保留原样，不自动迁移，也不在演示模式中读取。真实模式下切换到学习通演示入口时，模拟数据只写入 `demo_mock.sqlite3`，不写入真实库。日志在 `%LOCALAPPDATA%\自用课程工作台\logs\`。可用 `COURSE_WORKBENCH_DATA_DIR` 指定其他目录；端口用 `COURSE_WORKBENCH_PORT`，只允许回环地址。

账号键不直接存平台用户 ID。刷新时从已登录浏览器读取 `UserID` 与学校字段，生成 `changjiang:<hash>` 形式的稳定键；如果读不到身份，按需要登录处理，不写入缓存。切换到另一账号会生成另一账号键，不覆盖旧账号数据。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

当前结果：45 passed。2026-12-03 真实只读复跑：13 门课程/班次、195 个活动、9 项待办，无读取错误。较 2026-12-02 的 194 个活动多 1 条，以平台当时返回为准。

## P1 范围

- 平台：长江雨课堂（真实只读）、学习通（演示占位）
- 真实课程清单来自 `GET /v2/api/web/courses/list?identity=2`
- 活动来自 `GET /v2/api/web/logs/learn/{classroom_id}?actype=-1&page=0&offset=20&sort=-1`
- 日志分页默认最多读取 50 页；只有布尔型 `has_more` 才能作为继续/结束依据，缺失、null、错误类型、达到上限仍有下一页或分页请求失败时按部分失败处理，不替换旧缓存
- 同一课程日志先统一校验；活动缺标题或稳定 id 时，活动和待办两个分区都保留旧快照；与该日志无关的课程仍可更新
- 平台切换或识别账号变化会使旧刷新代号失效；同步层在提交前、UI 在接收前都核对，迟到结果不写库、不回填页面
- 分页测试样本已统一为虚构编号；测试目录回扫旧编号为 0
- 只生成带截止时间的待办；活动/任务状态按接口字段映射
- 同一课程多班次分别保留，不合并
- 登录失效时保留上次成功数据，提示重新登录
- 当前课堂 `on-lesson-upcoming-exam` 尚无真实上课样本，暂列待实机验证

## 目录

- `core/`：配置、SQLite、日志白名单
- `models/`：Account / Course / Activity / Task
- `platforms/`：适配器接口、Mock、长江 Playwright 适配器
- `services/`：会话、归一化、同步
- `ui/`：NiceGUI 页面
- `tools/`：长江登录脚本
- `tests/`：范围、同步、UI 冒烟、归一化
- `docs/P1_验收记录.md`：真实只读验收记录
