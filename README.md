# IoT Digital Twin AI

> AI Agent 的物理世界仿真环境 — 让 AI 在虚拟设备世界中学会感知、推理、行动

## 项目定位

这不是一个设备管理工具，而是一个 **AI 与物理世界交互的实验平台**。

数字孪生为 AI 提供了一个安全的、可重复的、可加速的虚拟物理世界。AI Agent 在这个世界中学习理解设备状态、做出决策、执行操作、观察反馈——所有试错都发生在虚拟环境中，不会对真实设备造成任何影响。

```
                    真实世界
                       ↑
                       │ 验证通过才部署
                       │
  ┌────────────────────┴────────────────────┐
  │            数字孪生（AI 的练习场）        │
  │                                         │
  │   AI 在这里：                           │
  │     • 感知 — 理解设备状态和环境          │
  │     • 推理 — 根据规则和约束做判断        │
  │     • 行动 — 发出指令改变世界状态        │
  │     • 反馈 — 观察结果，修正策略          │
  └─────────────────────────────────────────┘
```

## 核心价值

### 对企业内部

| 场景 | 价值 |
|------|------|
| 固件发版决策 | AI 自动分析影响范围，告诉你"这次发版影响 2000 台设备，其中 300 台不兼容" |
| 测试覆盖 | AI 根据型号能力自动生成测试矩阵，不再靠人记忆 |
| 设备运维 | 自然语言查询设备状态，新人 5 分钟上手 |
| 售后支持 | 客服输入设备 ID，AI 自动诊断问题并给出建议 |

### 对 AI 智能化探索

| 能力 | 说明 |
|------|------|
| AI 安全沙箱 | AI 指令先在孪生中预演，确认安全后再下发真实设备 |
| 策略训练 | 在虚拟环境中生成 1000 种场景，评估 AI 决策质量 |
| 自动化测试 | 100 种型号 × 10 种固件的兼容性测试，无需真实硬件 |
| 时间加速 | 30 天的设备运行压缩到 3 分钟，验证 AI 长期策略 |
| 多 Agent 协作 | 多个 AI Agent 在孪生中协同工作，验证协作逻辑 |

## 功能演示

```
用户：把客厅的灯调成暖白光，亮度50%
AI：已对客厅 8 台在线设备执行操作。
    成功：6 台（LB200/LB300，已调整色温和亮度）
    跳过：2 台（LB100 不支持色温调节，仅调整了亮度）

用户：发固件 3.0 有什么风险？
AI：固件 3.0 仅兼容 LB300 型号（需 v2 以上硬件）。
    当前在网：兼容 10 台，不兼容 40 台（LB100×20、LB200×20）
    建议：仅对 LB300 设备推送，排除其他型号。

用户：检查一下设备健康状态
AI：发现 3 台设备异常：
    - lb100-0005 离线超过 30 分钟
    - lb200-0022 固件版本 2.0.0 过旧，存在已知内存泄漏
    建议：对离线设备排查网络，对旧固件设备推送升级。
```

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                    前端（Three.js）                      │
│         3D 虚拟房间 + 设备实时渲染 + AI 对话            │
└───────────────────────────┬─────────────────────────────┘
                            │ HTTP + WebSocket
┌───────────────────────────▼─────────────────────────────┐
│                    后端（Python FastAPI）                │
│                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │ AI Agent │  │ 孪生状态 │  │ 事件总线 │              │
│  │ (LLM +   │  │ (SQLite) │  │ (解耦)   │              │
│  │  Tools)  │  │          │  │          │              │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘              │
│       │              │              │                    │
│  ┌────▼──────────────▼──────────────▼────┐              │
│  │           适配器层（可插拔）            │              │
│  │  模拟器 │ EMQX Webhook │ MQTT │ ...  │              │
│  └───────────────────────────────────────┘              │
│                                                          │
│  ┌───────────────────────────────────────┐              │
│  │           插件系统（可扩展）            │              │
│  │  设备健康 │ 固件分析 │ 自定义工具 ... │              │
│  └───────────────────────────────────────┘              │
└──────────────────────────────────────────────────────────┘
```

## 设计理念

### Capabilities 驱动

AI 不硬编码任何设备逻辑。每个型号声明自己的能力集合（capabilities），AI 读取后自动适配。新增设备类型只需定义 capabilities，AI 自动理解它能做什么、不能做什么。

```python
LB100: capabilities = ["brightness"]           # AI 知道只能调亮度
LB200: capabilities = ["brightness", "color_temp", "rgb"]  # AI 知道能调色
LB300: capabilities = ["brightness", "color_temp", "rgb", "scene", "linkage"]
```

### 产品类型可扩展

预定义了照明、传感器、网关、开关四种产品类型，每种类型定义了状态字段模板和控制指令模板。扩展新产品类型无需修改核心代码。

### 事件驱动解耦

模块间通过事件总线通信，新增功能（告警、日志分析、自动化规则）只需订阅事件，不需要修改现有代码。

## 路线图

```
Phase 0 ✅ 基础 Demo
  虚拟照明设备 + AI 对话 + 3D 可视化 + 模块化架构

Phase 1 🔲 场景引擎
  可编程场景脚本 → AI 在场景中自主决策 → 决策评估机制

Phase 2 🔲 规则冲突检测
  安全约束定义 → AI 指令预检 → 冲突报告和学习

Phase 3 🔲 时间加速仿真
  时间轴可控 → 长周期策略验证 → 历史数据回放

Phase 4 🔲 多 Agent 协作
  多个专职 Agent → 协作协议 → 冲突仲裁
```

## 快速启动

### 环境要求

- Python 3.9+
- Node.js 18+
- DeepSeek API Key（或 OpenAI / Ollama 本地模型）

### 后端

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e .

# 设置环境变量
export DEEPSEEK_API_KEY=sk-xxx
export DEEPSEEK_BASE_URL=https://api.deepseek.com

.venv/bin/uvicorn app.main:app --port 8000
```

### 前端

```bash
cd frontend
npm install
npm run dev        # 开发模式 http://localhost:5173
# 或
npm run build      # 构建后通过后端 http://localhost:8000 访问
```

### 使用 Ollama（免费本地模型）

```bash
ollama pull qwen2.5:7b
export LLM_PROVIDER=ollama
export OLLAMA_MODEL=qwen2.5:7b
```

## 项目结构

```
iot-digital-twin-ai/
├── backend/
│   └── app/
│       ├── main.py              # 应用入口
│       ├── config.py            # 配置（环境变量驱动）
│       ├── logger.py            # 日志（控制台彩色 + JSON 文件）
│       ├── core/                # 核心基础设施
│       │   ├── event_bus.py     # 事件总线
│       │   └── protocols.py    # 抽象协议
│       ├── models/              # 数据模型
│       │   ├── product_type.py  # 产品类型定义（可扩展）
│       │   ├── device.py        # 设备孪生模型
│       │   ├── firmware.py      # 固件兼容性
│       │   └── registry.py     # 型号注册表
│       ├── services/            # 业务服务
│       │   ├── twin_store.py    # 孪生状态存储
│       │   ├── capability_checker.py  # 能力约束校验
│       │   └── simulator.py    # 设备模拟器
│       ├── adapters/            # 设备接入（可插拔）
│       │   ├── base.py          # 适配器基类
│       │   ├── manager.py       # 适配器管理器
│       │   ├── simulator_adapter.py
│       │   └── emqx_adapter.py
│       ├── plugins/             # AI 工具插件（可扩展）
│       │   ├── base.py          # 插件基类
│       │   ├── registry.py      # 插件注册表
│       │   └── device_health.py # 示例：设备健康检查
│       ├── agent/               # AI Agent
│       │   ├── agent.py         # 核心逻辑
│       │   └── tools.py        # Function 定义
│       └── routers/             # API 路由
├── frontend/
│   └── src/
│       ├── main.js              # 入口
│       ├── scene.js             # Three.js 3D 场景
│       ├── ws.js                # WebSocket（断线重连）
│       └── ui.js               # UI 交互
└── .env.example
```

## API

启动后访问 http://localhost:8000/docs 查看完整 API 文档。

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/agent/chat | AI 自然语言指令 |
| GET | /api/twins | 查询设备列表 |
| GET | /api/twins/{id} | 查询单台设备 |
| PUT | /api/twins/{id}/state | 更新设备状态 |
| GET | /api/twins/stats/firmware-distribution | 固件分布统计 |
| GET | /api/firmware/{version}/impact | 固件发版影响分析 |
| POST | /api/device-report | 设备上报（EMQX Webhook） |
| POST | /api/simulator/upgrade | 触发虚拟固件升级 |
| WS | /ws/twins | 实时状态推送 |

## 技术栈

| 层 | 技术 |
|---|---|
| AI | DeepSeek / OpenAI / Ollama — Function Calling |
| 后端 | Python + FastAPI + SQLAlchemy + SQLite |
| 实时 | WebSocket 双向通信 |
| 前端 | Three.js + Vite |
| 日志 | Rich（控制台）+ TimedRotatingFileHandler（JSON 文件） |

## License

MIT
