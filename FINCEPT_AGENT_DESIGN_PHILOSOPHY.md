# FinceptTerminal 代理设计哲学提取报告

> 为 LEI 代理人系统提供架构参考与分析框架灵感
> 来源: Fincept-Corporation/FinceptTerminal (19.3k stars, AGPL-3.0)
> 提取日期: 2026-05-03

---

## 一、核心设计原则

### 1.1 投资哲学代理化 (Philosophy-as-Agent)

Fincept 的核心理念是将**经典投资/地缘理论**封装为独立 Agent，而非通用分析器：

| 理论来源 | Agent 类别 | 设计哲学 |
|----------|------------|----------|
| 巴菲特/格雷厄姆 | TraderInvestorsAgent | 价值投资的规则化：护城河、安全边际、能力圈 |
| 地缘政治经典 | GeopoliticsAgents | 地理决定论的结构化分析 |
| 对冲基金策略 | HedgeFundAgents | 量化+主观的混合决策 |
| 宏观经济 | EconomicAgents | 指标驱动的政策解读 |

**LEI 启示**: 老雷的交易体系（破底翻/顶部构造/FOMO 缺口/趋势跟随）应各自封装为独立 Agent Node，每个节点有自己的：
- 输入数据要求
- 判断规则
- 信号输出格式
- 置信度评分

### 1.2 严格分离：框架 vs 配置

Fincept 使用 **FinAgent Core** 作为通用框架，Agent 的具体行为通过 JSON 配置定义：

```
finagent_core/
├── agent_factory.py    # 通用 Agent 创建器
├── agent_loader.py     # 从 JSON 加载 Agent 定义
├── config_loader.py    # 配置解析
└── configs/
    ├── warren_buffett_agent.json
    ├── benjamin_graham_agent.json
    └── ... (30+ agent configs)
```

**关键设计**:
- Agent 的行为规则写在 `instructions` 字段（自然语言 prompt）
- 评分权重写在 `scoring_weights` 字段
- 数据源写在 `data_sources` 字段
- 输出 schema 写在 `output_schema` 字段

**LEI 启示**: LEI 代理不应硬编码分析逻辑，而应通过配置文件定义每个信号节点的规则。这样可以在不修改代码的情况下调整策略。

---

## 二、代理架构模式

### 2.1 三层架构

```
┌─────────────────────────────────────────────────────────┐
│                    Agent Manager                         │
│           (路由、编排、多 Agent 协调)                     │
├─────────────────────────────────────────────────────────┤
│  TraderInvestorsAgent  │  Geopolitics  │  EconomicAgent  │
│  (投资哲学)            │  (地缘政治)    │  (宏观经济)      │
├─────────────────────────────────────────────────────────┤
│              FinAgent Core Framework                     │
│  AgentFactory → LLMExecutor → ToolRegistry → DBManager  │
└─────────────────────────────────────────────────────────┘
```

### 2.2 Agent 生命周期

```
1. Load Config (JSON) → 解析 Agent 定义
2. Create Model → 选择 LLM provider + model
3. Attach Tools → 注册数据源工具 (yfinance, tavily, etc.)
4. Enable Memory → SQLite 持久化对话历史
5. Execute → 运行分析，返回结构化输出
6. Store → 保存分析结果到数据库
```

### 2.3 输出标准化

每个 Agent 必须输出统一的 `InvestmentSignal` schema：

```json
{
  "signal": "bullish | bearish | neutral",
  "confidence": 0.0-1.0,
  "reasoning": "string",
  "moat_score": 0-10,
  "earnings_predictability": 0-10,
  "financial_strength": 0-10,
  "management_quality": 0-10,
  "valuation_score": 0-10
}
```

**LEI 启示**: LEI 的每个信号节点（破底翻/顶部构造等）也应输出统一 schema，方便上层聚合。

---

## 三、数据源连接器设计

### 3.1 连接器分类 (100+)

| 类别 | 数据源 | 用途 |
|------|--------|------|
| 宏观经济 | FRED, IMF, World Bank, DBnomics | 宏观指标 |
| 市场数据 | Polygon, Yahoo Finance, Kraken | 价格/成交量 |
| 替代数据 | Adanos 市场情绪 | 情绪指标 |
| 加密货币 | Kraken/HyperLiquid WebSocket | 实时交易 |
| 地缘政治 | 政府 API, 卫星数据 | 地缘分析 |
| A 股 | AKShare | 中国市场 |

### 3.2 连接器接入模式

```python
# Fincept 的数据接入模式
Service 层 → HttpClient / PythonRunner → 解析 JSON → 发射信号 → UI 更新

# Python 脚本模式
C++ 调用 Python 脚本 → 脚本输出 JSON 到 stdout → C++ 解析
```

**LEI 启示**: 现有 LEI 系统的 `lei_data_fetch.py` 已经实现了类似模式（Python 脚本输出 JSON），可以继续扩展数据源。

---

## 四、多 Agent 辩论系统

Fincept 实现了 Agent Debate System：

```python
# 多 Agent 辩论流程
1. 多个 Agent 独立分析同一问题
2. Debate Orchestrator 收集各方观点
3. 共识构建 (Consensus Building)
4. 逆向分析 (Contrarian Analysis)
5. 风险魔鬼代言 (Devil's Advocate)
6. 群体智慧聚合 (Crowd Wisdom Aggregation)
```

**LEI 启示**: 老雷的不同交易策略（破底翻 vs 趋势跟随）可能对同一标的给出不同信号。可以引入辩论机制来：
- 识别策略冲突
- 量化共识程度
- 输出综合建议

---

## 五、评分权重设计

### 5.1 巴菲特 Agent 评分权重

```json
"scoring_weights": {
  "earnings_predictability": 0.25,
  "financial_strength": 0.20,
  "management_quality": 0.15,
  "moat_analysis": 0.30,
  "valuation": 0.10
}
```

### 5.2 设计哲学

- **护城河最重要** (30%)：没有护河的业务不值得长期持有
- **盈利可预测性** (25%)：稳定盈利 > 高增长但不稳定
- **财务强度** (20%)：低负债、高利息覆盖率
- **管理层质量** (15%)：资本配置能力
- **估值** (10%)：好公司比好价格更重要

**LEI 启示**: 老雷的交易体系也应有明确的评分权重。例如：
- 趋势跟随：趋势强度 (40%) + 成交量 (30%) + 支撑/阻力 (20%) + 情绪 (10%)
- 破底翻：底部确认 (35%) + 反转信号 (30%) + 量能 (20%) + 基本面 (15%)

---

## 六、可复用的设计模式

### 6.1 能力圈检查 (Circle of Competence)

```
IF 业务不在能力圈内 → 输出 "Outside circle of competence" → STOP
```

**LEI 应用**: 老雷的体系应定义"可分析的市场/品种"边界，超出范围不强行给出信号。

### 6.2 信号置信度上限

```
IF 护城河不是教科书级别 AND 估值不便宜 → confidence <= 0.9
```

**LEI 应用**: 避免过度自信的信号输出，设置合理的置信度上限。

### 6.3 风险命名化

```
"2-3 named risks that would break the moat or the earnings stream"
```

**LEI 应用**: 每个信号必须附带具体的风险因素，而非泛泛而谈。

---

## 七、对 LEI 系统的具体改进建议

### 7.1 架构升级

```
当前 LEI:
  lei_data_fetch.py → generate_v3.py → 推送

建议升级:
  ┌─────────────────────────────────────────────┐
  │              LEI Agent Manager               │
  │     (信号路由、冲突检测、共识构建)            │
  ├─────────────────────────────────────────────┤
  │ 破底翻Agent │ 顶部构造Agent │ FOMO缺口Agent │ 趋势跟随Agent │
  ├─────────────────────────────────────────────┤
  │         LEI Core Framework                   │
  │  SignalFactory → DataFetcher → SignalStore  │
  └─────────────────────────────────────────────┘
```

### 7.2 配置文件示例 (破底翻 Agent)

```json
{
  "id": "bottom_reversal_agent",
  "name": "破底翻信号 Agent",
  "description": "识别底部反转形态：破底 → 企稳 → 放量突破",
  "category": "LEISignalAgent",
  "config": {
    "instructions": "你是老雷交易体系的破底翻专家。寻找以下形态：\n1. 价格跌破关键支撑位\n2. 在支撑位下方企稳（3-5 根 K 线）\n3. 放量突破支撑位（成交量 > 20 日均量 1.5 倍）\n4. 回踩不破支撑位\n\n输出信号：bullish/neutral/bearish，附带置信度和具体价格位。",
    "scoring_weights": {
      "bottom_confirmation": 0.35,
      "reversal_signal": 0.30,
      "volume_confirmation": 0.20,
      "fundamental_catalyst": 0.15
    },
    "output_schema": {
      "signal": "bullish | bearish | neutral",
      "confidence": "0.0-1.0",
      "entry_price": "float",
      "stop_loss": "float",
      "target": "float",
      "reasoning": "string"
    }
  }
}
```

### 7.3 数据源扩展优先级

| 优先级 | 数据源 | 用途 |
|--------|--------|------|
| P0 | yfinance (已有) | 价格/成交量/技术指标 |
| P1 | FRED (已有) | 宏观经济指标 |
| P2 | AKShare | A 股数据 |
| P3 | Polymarket | 预测市场情绪 |
| P4 | 新闻情绪分析 | 市场情绪 |

---

## 八、关键教训

### 8.1 Fincept 的成功要素

1. **理论驱动**: 每个 Agent 都有明确的理论基础（巴菲特/格雷厄姆/地缘政治经典）
2. **规则明确**: instructions 字段包含具体的分析规则，不是模糊的指导
3. **输出标准化**: 统一的 schema 确保结果可比、可聚合
4. **可配置**: 通过 JSON 配置而非硬编码，易于调整
5. **记忆持久化**: SQLite 存储分析历史，支持连续推理

### 8.2 LEI 应避免的陷阱

1. ❌ 不要做通用分析器 → ✅ 做特定交易哲学的执行者
2. ❌ 不要硬编码逻辑 → ✅ 用配置文件定义规则
3. ❌ 不要输出模糊建议 → ✅ 输出具体价格位、止损、目标
4. ❌ 不要忽略置信度 → ✅ 每个信号必须有置信度评分
5. ❌ 不要单一视角 → ✅ 多 Agent 辩论，识别冲突

---

## 九、实施路线图

| 阶段 | 任务 | 预期周期 |
|------|------|----------|
| Phase 1 | 创建 LEI Signal Agent 配置文件模板 | 1 天 |
| Phase 2 | 实现破底翻/顶部构造 Agent | 3 天 |
| Phase 3 | 实现 FOMO 缺口/趋势跟随 Agent | 3 天 |
| Phase 4 | 实现 Agent Manager (路由 + 辩论) | 5 天 |
| Phase 5 | 集成到现有简报系统 | 2 天 |
| Phase 6 | 回测验证 + 参数调优 | 持续 |

---

*本报告提取自 FinceptTerminal 的代理架构设计，为 LEI 代理人系统提供可落地的工程参考。*
*FinceptTerminal 采用 AGPL-3.0 授权，本报告仅作架构学习参考，不涉及代码复制。*
