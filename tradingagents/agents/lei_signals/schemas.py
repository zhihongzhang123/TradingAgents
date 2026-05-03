"""Pydantic schemas for LEI Signal Agents.

LEI (老雷) 交易体系的结构化输出 schema，定义破底翻、顶部构造、FOMO 缺口、
趋势跟随等信号的标准输出格式。

所有 LEI 信号 Agent 必须输出统一的 LEISignal schema，确保：
- 上层聚合器可统一处理
- 信号可比、可加权、可回溯
- 每个信号附带具体价格位和置信度
"""

from __future__ import annotations

from enum import Enum
from typing import Optional, List

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# LEI 信号类型
# ---------------------------------------------------------------------------


class LEISignalType(str, Enum):
    """LEI 交易体系的信号类型枚举。"""
    
    BOTTOM_REVERSAL = "破底翻"
    TOP_FORMATION = "顶部构造"
    FOMO_GAP = "FOMO 缺口"
    TREND_FOLLOWING = "趋势跟随"


class LEISignalDirection(str, Enum):
    """LEI 信号的方向。"""
    
    BULLISH = "看多"
    BEARISH = "看空"
    NEUTRAL = "中性"


# ---------------------------------------------------------------------------
# 核心 LEI 信号 Schema
# ---------------------------------------------------------------------------


class LEISignal(BaseModel):
    """LEI 信号 Agent 的标准输出格式。
    
    所有 LEI 信号 Agent（破底翻、顶部构造等）都必须输出此 schema，
    确保上层 LEI Agent Manager 可以统一聚合和处理。
    """
    
    signal_type: LEISignalType = Field(
        description="信号类型：破底翻 / 顶部构造 / FOMO 缺口 / 趋势跟随"
    )
    
    direction: LEISignalDirection = Field(
        description="信号方向：看多 / 看空 / 中性"
    )
    
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="信号置信度 (0.0-1.0)。除非是教科书级别的明确信号，否则不应超过 0.85。"
    )
    
    ticker: str = Field(
        description="标的代码（如 AAPL, 000001.SS, BTC-USD）"
    )
    
    entry_price: Optional[float] = Field(
        default=None,
        description="建议入场价格"
    )
    
    stop_loss: Optional[float] = Field(
        default=None,
        description="止损价格"
    )
    
    target_price: Optional[float] = Field(
        default=None,
        description="目标价格"
    )
    
    risk_reward_ratio: Optional[float] = Field(
        default=None,
        description="风险收益比（潜在收益/潜在亏损）"
    )
    
    key_levels: List[float] = Field(
        default_factory=list,
        description="关键价格位列表（支撑/阻力/突破位）"
    )
    
    reasoning: str = Field(
        description="信号的自然语言推理，包含具体的技术形态描述和触发条件。"
    )
    
    risk_factors: List[str] = Field(
        default_factory=list,
        description="可能使信号失效的具体风险因素（2-3 个）"
    )
    
    scores: dict = Field(
        default_factory=dict,
        description="各维度评分字典，key 为维度名，value 为 0-10 分"
    )
    
    time_horizon: Optional[str] = Field(
        default=None,
        description="建议持仓周期（如 '3-5 天', '1-2 周'）"
    )
    
    volume_confirmation: bool = Field(
        default=False,
        description="是否有成交量确认"
    )


def render_lei_signal(signal: LEISignal) -> str:
    """将 LEISignal 渲染为 markdown 格式，用于报告和显示。"""
    parts = [
        f"## {signal.signal_type.value} 信号",
        "",
        f"**标的**: {signal.ticker}",
        f"**方向**: {signal.direction.value}",
        f"**置信度**: {signal.confidence:.2f}",
        "",
    ]
    
    if signal.entry_price is not None:
        parts.append(f"**入场价**: {signal.entry_price}")
    if signal.stop_loss is not None:
        parts.append(f"**止损**: {signal.stop_loss}")
    if signal.target_price is not None:
        parts.append(f"**目标**: {signal.target_price}")
    if signal.risk_reward_ratio is not None:
        parts.append(f"**风险收益比**: {signal.risk_reward_ratio:.1f}")
    
    parts.extend([
        "",
        f"**推理**: {signal.reasoning}",
        "",
    ])
    
    if signal.key_levels:
        parts.append(f"**关键位**: {', '.join(str(l) for l in signal.key_levels)}")
        parts.append("")
    
    if signal.risk_factors:
        parts.append("**风险因素**:")
        for risk in signal.risk_factors:
            parts.append(f"- {risk}")
        parts.append("")
    
    if signal.scores:
        parts.append("**维度评分**:")
        for dim, score in signal.scores.items():
            parts.append(f"- {dim}: {score}/10")
        parts.append("")
    
    if signal.time_horizon:
        parts.append(f"**持仓周期**: {signal.time_horizon}")
    
    return "\n".join(parts)
