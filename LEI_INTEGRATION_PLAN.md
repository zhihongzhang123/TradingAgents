# LEI 信号集成方案 - TradingAgents 融合计划

## 概述

将老雷交易体系（破底翻/顶部构造/FOMO 缺口/趋势跟随）集成到 TradingAgents 多智能体框架中，创建自定义 LEI Signal Agent 节点。

## 架构分析

### TradingAgents 现有架构

```
START → [Market/Social/News/Fundamentals Analyst] → Bull Researcher ↔ Bear Researcher
       → Research Manager → Trader → [Aggressive/Neutral/Conservative Debator]
       → Portfolio Manager → END
```

**关键节点**:
- **Analyst Team**: 4 类专业分析师（市场/社交/新闻/基本面）
- **Researcher Team**: 多空研究员辩论
- **Trader**: 综合报告做交易决策
- **Risk Management**: 风险辩论 + 投资组合经理审批

### 集成点设计

#### 方案 A: 新增 LEI Analyst 节点（推荐）

在 Analyst Team 后添加独立的 LEI 信号节点：

```
START → [Market/Social/News/Fundamentals Analyst] → LEI Signal Agent
       → Bull Researcher ↔ Bear Researcher → ...
```

**优势**:
- 最小改动，不破坏现有流程
- LEI 信号作为独立信息源输入辩论环节
- 可配置开关（启用/禁用）

#### 方案 B: 融入 Researcher Team

将 LEI 信号作为辩论的额外维度：

```
Bull Researcher + LEI_Bull_Signal ↔ Bear Researcher + LEI_Bear_Signal
```

**优势**:
- 更深入融合老雷体系
- 多空辩论更充分

**劣势**:
- 需要修改辩论逻辑
- 复杂度较高

## 实施计划（方案 A）

### Phase 1: 创建 LEI Signal Agent

**文件**: `tradingagents/agents/lei/lei_signal_agent.py`

```python
from langchain_core.messages import HumanMessage
from tradingagents.agents.utils.agent_states import AgentState

# 老雷交易信号定义
LEI_SIGNALS = {
    "破底翻": {
        "description": "价格跌破关键支撑后快速反弹，形成假突破",
        "bullish": True,
        "conditions": ["价格跌破前低", "成交量萎缩", "快速反弹收复失地"]
    },
    "顶部构造": {
        "description": "价格在高位形成多重顶或头肩顶形态",
        "bullish": False,
        "conditions": ["多次测试同一阻力位", "成交量递减", "跌破颈线"]
    },
    "FOMO 缺口": {
        "description": "跳空高开/低开后形成的价格缺口，反映情绪极端",
        "bullish": "取决于方向",
        "conditions": ["跳空幅度>2%", "成交量异常放大", "后续回补缺口"]
    },
    "趋势跟随": {
        "description": "确认趋势方向后顺势操作",
        "bullish": "取决于趋势",
        "conditions": ["均线多头/空头排列", "MACD 金叉/死叉", "ADX>25"]
    }
}

def create_lei_signal_agent(llm):
    """创建 LEI 信号分析节点"""
    
    def lei_signal_node(state: AgentState):
        # 1. 获取市场数据（价格、成交量、技术指标）
        # 2. 检测老雷交易信号
        # 3. 生成信号报告
        # 4. 返回分析结果
        
        return {
            "messages": [HumanMessage(content=lei_report)],
            "lei_signals": detected_signals,
            "lei_confidence": confidence_score
        }
    
    return lei_signal_node
```

### Phase 2: 修改 Graph Setup

**文件**: `tradingagents/graph/setup.py`

添加 LEI 节点到工作流：

```python
if "lei" in selected_analysts:
    analyst_nodes["lei"] = create_lei_signal_agent(
        self.quick_thinking_llm
    )
    delete_nodes["lei"] = create_msg_delete()
    tool_nodes["lei"] = self.tool_nodes["lei"]
```

### Phase 3: 创建 LEI 数据连接器

**文件**: `tradingagents/dataflows/lei_data.py`

```python
def get_lei_signals(ticker: str, days: int = 30) -> dict:
    """获取老雷交易信号"""
    # 1. 从 yfinance 获取 OHLCV 数据
    # 2. 计算技术指标（MA, MACD, RSI, ADX）
    # 3. 检测破底翻/顶部构造/FOMO 缺口/趋势跟随
    # 4. 返回信号字典
    
    return {
        "signals": [...],
        "confidence": 0.0-1.0,
        "timestamp": "..."
    }
```

### Phase 4: 集成到现有系统

**与 lei_data_fetch.py 对接**:
- 复用现有数据采集逻辑
- 扩展为多代理路由
- 输出格式对齐 TradingAgents AgentState

## 技术约束

1. **依赖**: LangGraph, LangChain, yfinance
2. **Python 版本**: 3.10+（类型注解兼容）
3. **LLM Provider**: 支持 DeepSeek/Qwen/GLM（已有配置）
4. **数据源**: yfinance（美股），需扩展 A 股（Tushare/AKShare）

## 时间估算

| Phase | 任务 | 周期 |
|-------|------|------|
| 1 | LEI Signal Agent 实现 | 2-3 天 |
| 2 | Graph Setup 修改 | 1 天 |
| 3 | 数据连接器 | 2-3 天 |
| 4 | 集成测试 | 2 天 |
| **总计** | | **7-9 天** |

## 下一步行动

1. [ ] Fork 仓库到 `zhihongzhang123/TradingAgents-LEI`
2. [ ] 创建 `lei` 分支
3. [ ] 实现 Phase 1: LEI Signal Agent
4. [ ] 单元测试信号检测逻辑
5. [ ] 集成到完整工作流
6. [ ] 回测验证

## 参考文档

- TradingAgents 原始架构: `~/TradingAgents/README.md`
- LEI 代理人 v6: `~/.hermes/skills/lei-agent/SKILL.md`
- 老雷交易体系: `~/.hermes/scripts/lei_data_fetch.py`
