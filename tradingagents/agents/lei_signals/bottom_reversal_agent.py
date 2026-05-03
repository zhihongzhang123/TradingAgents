"""破底翻信号 Agent — 老雷交易体系实现。

该 Agent 识别价格图表中的底部反转形态：
1. 价格跌破关键支撑位（破底）
2. 在支撑位下方企稳（3-10 根 K 线）
3. 放量突破原支撑位（成交量 > 20 日均量 1.5 倍）
4. 回踩不破支撑位（最佳入场点）

配置文件：configs/bottom_reversal_config.json
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

try:
    from ..schemas import LEISignal, LEISignalType, LEISignalDirection
except ImportError:
    from schemas import LEISignal, LEISignalType, LEISignalDirection

logger = logging.getLogger(__name__)


class BottomReversalAgent:
    """破底翻信号分析器。
    
    该 Agent 可以独立运行（直接调用 analyze()），也可以被 LangGraph
    编排为 LEI Signal Agent 节点。
    
    使用示例：
        agent = BottomReversalAgent()
        signal = agent.analyze("AAPL", price_data, indicators)
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        """初始化破底翻 Agent。
        
        Args:
            config_path: 配置文件路径。默认为同目录下的 configs/bottom_reversal_config.json
        """
        if config_path is None:
            config_path = Path(__file__).parent / "configs" / "bottom_reversal_config.json"
        
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)
        
        self.agent_id = self.config["agent_id"]
        self.signal_type = LEISignalType.BOTTOM_REVERSAL
        self.scoring_weights = self.config["scoring_weights"]
        
        logger.info(f"Initialized {self.agent_id} with weights: {self.scoring_weights}")
    
    def analyze(
        self,
        ticker: str,
        price_data: dict[str, list],
        indicators: Optional[dict[str, Any]] = None,
        news_context: Optional[str] = None,
    ) -> LEISignal:
        """分析标的，输出破底翻信号。
        
        Args:
            ticker: 标的代码
            price_data: 价格数据字典，包含 open/high/low/close/volume 列表
            indicators: 技术指标字典（可选）
            news_context: 新闻/基本面背景（可选）
            
        Returns:
            LEISignal 实例
        """
        # 步骤 1：识别关键支撑位
        support_levels = self._identify_support_levels(price_data)
        
        # 步骤 2：检查破底行为
        bottom_broken = self._check_bottom_break(price_data, support_levels)
        
        # 步骤 3：评估企稳信号
        stabilization = self._check_stabilization(price_data, bottom_broken)
        
        # 步骤 4：确认突破
        breakout = self._check_breakout(price_data, support_levels)
        
        # 步骤 5：寻找回踩机会
        pullback = self._check_pullback(price_data, support_levels, breakout)
        
        # 计算各维度评分
        scores = self._calculate_scores(
            bottom_broken, stabilization, breakout, pullback, indicators
        )
        
        # 计算加权置信度
        confidence = self._calculate_confidence(scores)
        
        # 确定信号方向
        direction = self._determine_direction(confidence, breakout, pullback)
        
        # 计算关键价格位
        key_levels = self._get_key_levels(price_data, support_levels, breakout)
        
        # 生成推理
        reasoning = self._generate_reasoning(
            ticker, bottom_broken, stabilization, breakout, pullback, scores
        )
        
        # 识别风险因素
        risk_factors = self._identify_risks(bottom_broken, stabilization, news_context)
        
        # 构建 LEISignal
        signal = LEISignal(
            signal_type=self.signal_type,
            direction=direction,
            confidence=confidence,
            ticker=ticker,
            entry_price=pullback.get("entry_price") if pullback["found"] else None,
            stop_loss=bottom_broken.get("low") if bottom_broken["found"] else None,
            target_price=breakout.get("target") if breakout["found"] else None,
            risk_reward_ratio=self._calc_risk_reward(
                pullback.get("entry_price"),
                bottom_broken.get("low"),
                breakout.get("target"),
            ),
            key_levels=key_levels,
            reasoning=reasoning,
            risk_factors=risk_factors,
            scores=scores,
            volume_confirmation=breakout.get("volume_confirmed", False),
            time_horizon="1-2 周" if confidence > 0.7 else "3-5 天",
        )
        
        logger.info(
            f"{self.agent_id}: {ticker} -> {direction.value} "
            f"(confidence={confidence:.2f})"
        )
        
        return signal
    
    def _identify_support_levels(self, price_data: dict) -> list[float]:
        """识别关键支撑位。
        
        支撑位来源：
        - 前期低点（局部最低点）
        - 重要均线（如果提供）
        - 心理整数关口
        """
        lows = price_data.get("low", [])
        closes = price_data.get("close", [])
        
        if not lows:
            return []
        
        # 找前期低点（简单实现：找局部最低点）
        support_levels = []
        window = 20
        for i in range(window, len(lows) - window):
            if lows[i] == min(lows[i - window:i + window + 1]):
                support_levels.append(lows[i])
        
        # 去重（相近的支撑位合并）
        support_levels = self._cluster_levels(support_levels, threshold=0.02)
        
        # 添加心理整数关口
        current_price = closes[-1] if closes else 0
        round_number = round(current_price / 10) * 10
        if round_number not in support_levels:
            support_levels.append(round_number)
        
        return sorted(set(support_levels))[:5]  # 最多返回 5 个支撑位
    
    def _check_bottom_break(
        self, price_data: dict, support_levels: list[float]
    ) -> dict:
        """检查是否发生破底行为。
        
        Returns:
            {
                "found": bool,
                "break_level": float,  # 跌破的支撑位
                "low": float,          # 破底最低点
                "volume": float,       # 破底时成交量
                "date_index": int      # 破底位置索引
            }
        """
        lows = price_data.get("low", [])
        volumes = price_data.get("volume", [])
        
        if not lows or not support_levels:
            return {"found": False}
        
        # 从后往前找最近的破底
        for i in range(len(lows) - 1, -1, -1):
            for support in support_levels:
                if lows[i] < support * 0.98:  # 跌破 2% 以上
                    return {
                        "found": True,
                        "break_level": support,
                        "low": lows[i],
                        "volume": volumes[i] if i < len(volumes) else 0,
                        "date_index": i,
                    }
        
        return {"found": False}
    
    def _check_stabilization(
        self, price_data: dict, bottom_broken: dict
    ) -> dict:
        """检查破底后是否企稳。
        
        企稳条件：
        - 破底后 3-10 根 K 线横盘
        - 波动率收窄
        - 成交量萎缩
        """
        if not bottom_broken["found"]:
            return {"found": False}
        
        closes = price_data.get("close", [])
        volumes = price_data.get("volume", [])
        idx = bottom_broken["date_index"]
        
        # 检查破底后的 K 线
        post_bottom = closes[idx + 1:idx + 11] if idx + 1 < len(closes) else []
        post_volumes = volumes[idx + 1:idx + 11] if idx + 1 < len(volumes) else []
        
        if len(post_bottom) < 3:
            return {"found": False}
        
        # 计算波动率（最高价 - 最低价）/ 收盘价
        highs = price_data.get("high", [])
        post_highs = highs[idx + 1:idx + 11]
        post_lows = lows = price_data.get("low", [])[idx + 1:idx + 11]
        
        if len(post_highs) < 3:
            return {"found": False}
        
        volatilities = [(h - l) / c for h, l, c in zip(post_highs, post_lows, post_bottom) if c > 0]
        avg_volatility = sum(volatilities) / len(volatilities) if volatilities else 0
        
        # 计算成交量萎缩
        avg_volume = sum(post_volumes) / len(post_volumes) if post_volumes else 0
        pre_volume = sum(volumes[max(0, idx - 10):idx]) / 10 if idx >= 10 else 0
        volume_shrink = avg_volume < pre_volume * 0.8 if pre_volume > 0 else False
        
        # 企稳判断：波动率收窄 + 成交量萎缩
        stabilized = avg_volatility < 0.03 and volume_shrink
        
        return {
            "found": stabilized,
            "bars": len(post_bottom),
            "avg_volatility": avg_volatility,
            "volume_shrink": volume_shrink,
        }
    
    def _check_breakout(
        self, price_data: dict, support_levels: list[float]
    ) -> dict:
        """检查是否放量突破支撑位。
        
        Returns:
            {
                "found": bool,
                "breakout_level": float,
                "volume_ratio": float,
                "volume_confirmed": bool,
                "target": float,
            }
        """
        closes = price_data.get("close", [])
        volumes = price_data.get("volume", [])
        
        if len(closes) < 25 or not support_levels:
            return {"found": False}
        
        # 计算 20 日均量
        avg_volume = sum(volumes[-21:-1]) / 20 if len(volumes) >= 21 else 0
        
        # 检查最近是否放量突破
        for i in range(len(closes) - 3, len(closes)):
            for support in support_levels:
                if closes[i] > support * 1.03:  # 突破 3% 以上
                    volume_ratio = volumes[i] / avg_volume if avg_volume > 0 else 0
                    volume_confirmed = volume_ratio > 1.5
                    
                    # 目标价：测量目标（支撑位到破底低点的距离，向上投影）
                    # 简化：前高或 10% 上涨
                    target = closes[i] * 1.10
                    
                    return {
                        "found": True,
                        "breakout_level": support,
                        "volume_ratio": volume_ratio,
                        "volume_confirmed": volume_confirmed,
                        "target": target,
                    }
        
        return {"found": False}
    
    def _check_pullback(
        self, price_data: dict, support_levels: list[float], breakout: dict
    ) -> dict:
        """检查回踩确认。
        
        Returns:
            {
                "found": bool,
                "entry_price": float,
                "held_support": bool,
            }
        """
        if not breakout["found"]:
            return {"found": False}
        
        lows = price_data.get("low", [])
        closes = price_data.get("close", [])
        
        # 检查突破后是否回踩支撑位
        breakout_level = breakout["breakout_level"]
        
        for i in range(len(lows) - 5, len(lows)):
            # 回踩到支撑位附近（1% 以内）但不跌破
            if (
                lows[i] <= breakout_level * 1.01
                and closes[i] >= breakout_level * 0.99
            ):
                return {
                    "found": True,
                    "entry_price": closes[i],
                    "held_support": True,
                }
        
        # 如果没有回踩，入场价为突破价
        return {
            "found": False,
            "entry_price": closes[-1] if closes else None,
            "held_support": False,
        }
    
    def _calculate_scores(
        self,
        bottom_broken: dict,
        stabilization: dict,
        breakout: dict,
        pullback: dict,
        indicators: Optional[dict],
    ) -> dict[str, float]:
        """计算各维度评分 (0-10)。"""
        # 底部确认 (35%)
        bottom_score = 0.0
        if bottom_broken["found"]:
            bottom_score += 4.0
        if stabilization["found"]:
            bottom_score += 4.0
        if stabilization.get("bars", 0) >= 5:
            bottom_score += 2.0
        bottom_score = min(bottom_score, 10.0)
        
        # 反转信号 (30%)
        reversal_score = 0.0
        if breakout["found"]:
            reversal_score += 5.0
        if breakout.get("volume_confirmed"):
            reversal_score += 3.0
        if pullback["found"]:
            reversal_score += 2.0
        reversal_score = min(reversal_score, 10.0)
        
        # 量能确认 (20%)
        volume_score = 0.0
        if breakout.get("volume_ratio", 0) > 1.5:
            volume_score += 6.0
        if breakout.get("volume_ratio", 0) > 2.0:
            volume_score += 4.0
        volume_score = min(volume_score, 10.0)
        
        # 基本面催化 (15%)
        fundamental_score = 5.0  # 默认中性
        if indicators:
            # 可以根据 RSI、MACD 等调整
            rsi = indicators.get("RSI_14", [50])[-1] if indicators.get("RSI_14") else 50
            if rsi < 30:
                fundamental_score += 3.0  # 超卖
            elif rsi > 70:
                fundamental_score -= 2.0  # 超买
        fundamental_score = max(0.0, min(fundamental_score, 10.0))
        
        return {
            "bottom_confirmation": round(bottom_score, 1),
            "reversal_signal": round(reversal_score, 1),
            "volume_confirmation": round(volume_score, 1),
            "fundamental_catalyst": round(fundamental_score, 1),
        }
    
    def _calculate_confidence(self, scores: dict[str, float]) -> float:
        """计算加权置信度。"""
        weights = self.scoring_weights
        confidence = sum(scores.get(k, 0) / 10.0 * v for k, v in weights.items())
        
        # 置信度上限 0.85（除非是教科书级别）
        confidence = min(confidence, 0.85)
        
        return round(confidence, 2)
    
    def _determine_direction(
        self, confidence: float, breakout: dict, pullback: dict
    ) -> LEISignalDirection:
        """确定信号方向。"""
        if confidence < 0.4:
            return LEISignalDirection.NEUTRAL
        if breakout["found"] or pullback["found"]:
            return LEISignalDirection.BULLISH
        return LEISignalDirection.NEUTRAL
    
    def _get_key_levels(
        self, price_data: dict, support_levels: list, breakout: dict
    ) -> list[float]:
        """获取关键价格位。"""
        levels = []
        
        if breakout["found"]:
            levels.append(breakout["breakout_level"])
        
        levels.extend(support_levels[:2])
        
        return sorted(set(levels))
    
    def _generate_reasoning(
        self,
        ticker: str,
        bottom_broken: dict,
        stabilization: dict,
        breakout: dict,
        pullback: dict,
        scores: dict,
    ) -> str:
        """生成自然语言推理。"""
        parts = []
        
        if bottom_broken["found"]:
            parts.append(
                f"价格跌破支撑位 {bottom_broken['break_level']:.2f}，"
                f"最低触及 {bottom_broken['low']:.2f}。"
            )
        
        if stabilization["found"]:
            parts.append(
                f"破底后企稳 {stabilization['bars']} 根 K 线，"
                f"波动率 {'收窄' if stabilization.get('volume_shrink') else '未明显变化'}。"
            )
        
        if breakout["found"]:
            vol_status = "放量" if breakout.get("volume_confirmed") else "缩量"
            parts.append(
                f"{vol_status}突破支撑位（量比 {breakout.get('volume_ratio', 0):.1f}x）。"
            )
        
        if pullback["found"]:
            parts.append(
                f"回踩确认支撑位，入场价 {pullback['entry_price']:.2f}。"
            )
        
        if not parts:
            return f"{ticker} 未出现明确的破底翻形态。"
        
        return " ".join(parts)
    
    def _identify_risks(
        self,
        bottom_broken: dict,
        stabilization: dict,
        news_context: Optional[str],
    ) -> list[str]:
        """识别风险因素。"""
        risks = []
        
        if not stabilization["found"]:
            risks.append("破底后未出现明确企稳信号，可能继续下跌")
        
        if bottom_broken["found"] and bottom_broken.get("volume", 0) == 0:
            risks.append("破底时成交量数据缺失，无法确认恐慌盘是否出清")
        
        if news_context and any(word in news_context for word in ["利空", "风险", "下行"]):
            risks.append("基本面存在利空因素，可能压制反弹")
        
        if not risks:
            risks.append("整体市场情绪转弱可能拖累个股")
            risks.append("突破后无量跟进可能导致假突破")
        
        return risks[:3]
    
    def _calc_risk_reward(
        self, entry: Optional[float], stop: Optional[float], target: Optional[float]
    ) -> Optional[float]:
        """计算风险收益比。"""
        if entry and stop and target and entry > 0:
            risk = abs(entry - stop)
            reward = abs(target - entry)
            if risk > 0:
                return round(reward / risk, 1)
        return None
    
    def _cluster_levels(self, levels: list[float], threshold: float = 0.02) -> list[float]:
        """合并相近的价格位。"""
        if not levels:
            return []
        
        levels = sorted(set(levels))
        clustered = [levels[0]]
        
        for level in levels[1:]:
            if level > clustered[-1] * (1 + threshold):
                clustered.append(level)
        
        return clustered
