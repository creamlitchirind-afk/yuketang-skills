# 自用课程工作台（P0）

单机、单用户、单活跃平台的课程工作台。P0 只使用合成数据，不连接雨课堂或学习通，不做自动签到、答题、刷课或考试辅助。

## 运行

```powershell
cd B:\03_开发项目\自用课程工作台
.\.venv\Scripts\python.exe app.py
```

打开 `http://127.0.0.1:8765`。首次进入后点右上角“刷新”生成演示数据。

详细验收记录见 `docs/P0_验收记录.md`。

数据默认在 `%LOCALAPPDATA%\自用课程工作台\data\demo.sqlite3`，日志在 `%LOCALAPPDATA%\自用课程工作台\logs\`。可用 `COURSE_WORKBENCH_DATA_DIR` 指定其他目录；端口用 `COURSE_WORKBENCH_PORT`，只允许回环地址。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## P0 范围

- 平台：长江雨课堂、学习通（只保留这两个入口）
- 3 门长江演示课 / 5 个活动 / 3 项待办
- 学习通演示样本带独有标记，并与长江样本复用一个远端课程 id，验证平台隔离
- 手动刷新、重启回读、失败保留缓存、缺采/坏输入不清空基线
- 合成数据与真实数据分库；P0 不接入真实平台

## 目录

- `core/`：配置、SQLite、日志白名单
- `models/`：Account / Course / Activity / Task
- `platforms/`：适配器接口、Mock
- `services/`：会话、归一化、同步
- `ui/`：NiceGUI 页面
- `tests/`：范围、同步、UI 冒烟
