# 育苗温室值守台

温室技术员围绕育苗批次安排灌溉、巡检与病害处置，移栽和出圃都要凭确认过的记录交接。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 育苗批次 | `batch` | 育苗批次 | 批次编号、作物名称、播种日期 |
| 苗床分区 | `bed` | 苗床 | 苗床编号、温室名称、面积平米 |
| 穴盘登记 | `tray` | 穴盘 | 穴盘编号、规格孔数、所在苗床 |
| 播种作业 | `sowing` | 播种单 | 播种单号、批次编号、穴盘编号 |
| 灌溉计划 | `irrigation` | 灌溉单 | 灌溉单号、苗床编号、用水量升 |
| 施肥记录 | `fert` | 施肥单 | 施肥单号、批次编号、肥料名称 |
| 环境读数 | `climate` | 环境读数 | 读数编号、苗床编号、温度数值 |
| 环境告警 | `alarm` | 告警单 | 告警编号、读数编号、告警类型 |
| 巡检记录 | `patrol` | 巡检单 | 巡检单号、苗床编号、巡检人 |
| 病害上报 | `disease` | 病害单 | 病害单号、批次编号、病害名称 |
| 嫁接记录 | `graft` | 嫁接单 | 嫁接单号、批次编号、砧木品种 |
| 移栽任务 | `transplant` | 移栽单 | 移栽单号、批次编号、目标苗床 |
| 炼苗安排 | `harden` | 炼苗单 | 炼苗单号、批次编号、炼苗天数 |
| 抽样检测 | `sample` | 检测样 | 样品编号、批次编号、检测项目 |
| 分级定等 | `grade` | 分级单 | 分级单号、批次编号、等级标准 |
| 包装规格 | `pack` | 包装规格 | 规格编号、包装形式、每箱数量 |
| 出圃交接 | `ship` | 出圃单 | 出圃单号、批次编号、规格编号 |
| 值班交接 | `duty` | 值班单 | 值班单号、班次名称、值守人 |
| 种植计划 | `plan` | 种植计划 | 计划编号、作物名称、计划面积 |
| 追溯码 | `trace` | 追溯码 | 追溯码、批次编号、出圃单号 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
