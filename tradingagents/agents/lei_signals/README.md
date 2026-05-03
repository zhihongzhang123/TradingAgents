# LEI Signal Agents

老雷交易体系的 LangGraph Agent 实现。

## 概述

LEI (老雷) 交易体系是基于 @TheMarketMemo 的交易方法论，包含以下核心策略：

1. **破底翻** (Bottom Reversal) — 底部反转策略
2. **顶部构造** (Top Formation) — 顶部反转策略
3. **FOMO 缺口** (FOMO Gap) — 跳空缺口策略（待实现）
4. **趋势跟随** (Trend Following) — 趋势跟踪策略（待实现）

## 架构

```
lei_signals/
├── __init__.py
├── schemas.py                          # Pydantic 输出 schema
├── bottom_reversal_agent.py            # 破底翻 Agent
├── top_formation_agent.py              # 顶部构造 Agent
├── configs/
│   ├── bottom_reversal_config.json     # 破底翻配置
│   └── top_formation_config.json       # 顶部构造配置
└── tests/
    └── test_lei_agents.py              # 测试脚本
```

## 使用方式

### 独立使用

```python
from tradingagents.agents.lei_signals import BottomReversalAgent, TopFormationAgent

# 破底翻 Agent
bottom_agent = BottomReversalAgent()
signal = bottom_agent.analyze(
    ticker="AAPL",
    price_data={
        "open": [...],
        "high": [...],
        "low": [...],
        "close": [...],
        "volume": [...]
    },
    indicators={"RSI_14": [...], "MACD": {...}}
)

print(signal.direction)  # 看多 / 看空 / 中性
print(signal.confidence)  # 0.0-1.0
print(signal.entry_price)
print(signal.stop_loss)
print(signal.target_price)
```

### 在 LangGraph 中集成

```python
from langgraph.graph import StateGraph
from tradingagents.agents.lei_signals import BottomReversalAgent

def lei_bottom_reversal_node(state: dict) -> dict:
    """LEI 破底翻信号节点。"""
    agent = BottomReversalAgent()
    signal = agent.analyze(
        ticker=state["ticker"],
        price_data=state["price_data"],
        indicators=state.get("indicators"),
        news_context=state.get("news_context"),
    )
    
    return {
        "lei_signals": [signal.model_dump()],
        "lei_confidence": signal.confidence,
        "lei_direction": signal.direction.value,
    }

# 添加到图
graph.add_node("lei_bottom_reversal", lei_bottom_reversal_node)
graph.add_edge("analyst_team", "lei_bottom_reversal")
graph.add_edge("lei_bottom_reversal", "trader")
```

## 输出 Schema

所有 LEI 信号 Agent 输出统一的 `LEISignal` schema：

| 字段 | 类型 | 说明 |
|------|------|------|
| signal_type | LEISignalType | 信号类型 |
| direction | LEISignalDirection | 方向：看多/看空/中性 |
| confidence | float | 置信度 (0.0-1.0) |
| ticker | str | 标的代码 |
| entry_price | float | 建议入场价 |
| stop_loss | float | 止损价 |
| target_price | float | 目标价 |
| risk_reward_ratio | float | 风险收益比 |
| key_levels | list[float] | 关键价格位 |
| reasoning | str | 推理说明 |
| risk_factors | list[str] | 风险因素 |
| scores | dict | 各维度评分 |
| volume_confirmation | bool | 成交量确认 |
| time_horizon | str | 建议持仓周期 |

## 评分体系

### 破底翻 Agent

| 维度 | 权重 | 说明 |
|------|------|------|
| bottom_confirmation | 35% | 底部确认 |
| reversal_signal | 30% | 反转信号 |
| volume_confirmation | 20% | 量能确认 |
| fundamental_catalyst | 15% | 基本面催化 |

### 顶部构造 Agent

| 维度 | 权重 | 说明 |
|------|------|------|
| top_pattern | 35% | 顶部形态 |
| volume_divergence | 30% | 量价背离 |
| technical_confirmation | 20% | 技术确认 |
| sentiment_indicator | 15% | 情绪指标 |

## 配置文件

每个 Agent 的配置文件位于 `configs/` 目录下，包含：

- 模型参数 (provider, model_id, temperature)
- 分析指令 (instructions)
- 评分权重 (scoring_weights)
- 数据需求 (data_requirements)
- 工具列表 (tools)

配置文件可以被覆盖或扩展，无需修改代码。

## 测试

运行测试脚本：

```bash
cd tradingagents/agents/lei_signals/tests
python test_lei_agents.py
```

## 集成到 LEI Agent Manager

LEI Signal Agent Manager 负责聚合多个 LEI 信号 Agent 的输出：

```python
from tradingagents.agents.lei_signals import BottomReversalAgent, TopFormationAgent

class LEIAgentManager:
    def __init__(self):
        self.agents = [
            BottomReversalAgent(),
            TopFormationAgent(),
        ]
    
    def analyze_all(self, ticker, price_data, indicators):
        signals = []
        for agent in self.agents:
            signal = agent.analyze(ticker, price_data, indicators)
            signals.append(signal)
        return signals
```

## 注意事项

1. 置信度上限为 0.85，除非是教科书级别的明确信号
2. 每个信号必须附带具体价格位（入场/止损/目标）
3. 风险因素必须列出 2-3 个具体风险
4. 所有评分维度都必须在 0-10 分范围内
