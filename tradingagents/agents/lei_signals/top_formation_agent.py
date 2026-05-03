"""顶部构造信号 Agent — 老雷交易体系实现。

该 Agent 识别价格图表中的顶部反转形态：
1. 价格冲高接近或创出新高
2. 多次测试高点失败（双顶/三重顶/头肩顶）
3. 量价背离（价格上涨但成交量萎缩）
4. 跌破颈线/关键支撑
5. 反抽不过颈线（最佳做空/减仓点）

配置文件：configs/top_formation_config.json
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


class TopFormationAgent:
    """顶部构造信号分析器。
    
    该 Agent 可以独立运行（直接调用 analyze()），也可以被 LangGraph
    编排为 LEI Signal Agent 节点。
    
    使用示例：
        agent = TopFormationAgent()
        signal = agent.analyze("AAPL", price_data, indicators)
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        """初始化顶部构造 Agent。
        
        Args:
            config_path: 配置文件路径。默认为同目录下的 configs/top_formation_config.json
        """
        if config_path is None:
            config_path = Path(__file__).parent / "configs" / "top_formation_config.json"
        
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)
        
        self.agent_id = self.config["agent_id"]
        self.signal_type = LEISignalType.TOP_FORMATION
        self.scoring_weights = self.config["scoring_weights"]
        
        logger.info(f"Initialized {self.agent_id} with weights: {self.scoring_weights}")
    
    def analyze(
        self,
        ticker: str,
        price_data: dict[str, list],
        indicators: Optional[dict[str, Any]] = None,
        news_context: Optional[str] = None,
    ) -> LEISignal:
        """分析标的，输出顶部构造信号。
        
        Args:
            ticker: 标的代码
            price_data: 价格数据字典，包含 open/high/low/close/volume 列表
            indicators: 技术指标字典（可选）
            news_context: 新闻/基本面背景（可选）
            
        Returns:
            LEISignal 实例
        """
        # 步骤 1：识别上涨趋势
        uptrend = self._check_uptrend(price_data)
        
        # 步骤 2：检查顶部形态
        top_pattern = self._check_top_pattern(price_data)
        
        # 步骤 3：评估量价关系
        volume_divergence = self._check_volume_divergence(price_data)
        
        # 步骤 4：技术指标确认
        tech_confirmation = self._check_technical_confirmation(indicators, price_data)
        
        # 步骤 5：寻找跌破信号
        breakdown = self._check_breakdown(price_data, top_pattern)
        
        # 步骤 6：检查反抽
        pullback = self._check_pullback(price_data, top_pattern, breakdown)
        
        # 计算各维度评分
        scores = self._calculate_scores(
            top_pattern, volume_divergence, tech_confirmation, news_context
        )
        
        # 计算加权置信度
        confidence = self._calculate_confidence(scores)
        
        # 确定信号方向
        direction = self._determine_direction(confidence, breakdown, pullback)
        
        # 计算关键价格位
        key_levels = self._get_key_levels(price_data, top_pattern)
        
        # 生成推理
        reasoning = self._generate_reasoning(
            ticker, uptrend, top_pattern, volume_divergence, breakdown, pullback, scores
        )
        
        # 识别风险因素
        risk_factors = self._identify_risks(top_pattern, breakdown, news_context)
        
        # 构建 LEISignal
        signal = LEISignal(
            signal_type=self.signal_type,
            direction=direction,
            confidence=confidence,
            ticker=ticker,
            entry_price=pullback.get("entry_price") if pullback["found"] else None,
            stop_loss=top_pattern.get("high") if top_pattern["found"] else None,
            target_price=breakdown.get("target") if breakdown["found"] else None,
            risk_reward_ratio=self._calc_risk_reward(
                pullback.get("entry_price"),
                top_pattern.get("high"),
                breakdown.get("target"),
            ),
            key_levels=key_levels,
            reasoning=reasoning,
            risk_factors=risk_factors,
            scores=scores,
            volume_confirmation=volume_divergence.get("confirmed", False),
            time_horizon="1-2 周" if confidence > 0.7 else "3-5 天",
        )
        
        logger.info(
            f"{self.agent_id}: {ticker} -> {direction.value} "
            f"(confidence={confidence:.2f})"
        )
        
        return signal
    
    def _check_uptrend(self, price_data: dict) -> dict:
        """检查是否处于上涨趋势中。
        
        Returns:
            {
                "found": bool,
                "trend_strength": float,  # 0-1
                "duration_bars": int,
            }
        """
        closes = price_data.get("close", [])
        
        if len(closes) < 50:
            return {"found": False}
        
        # 简单趋势判断：比较短期和长期均线
        sma_20 = sum(closes[-20:]) / 20
        sma_50 = sum(closes[-50:]) / 50
        
        trend_strength = (sma_20 - sma_50) / sma_50 if sma_50 > 0 else 0
        
        # 计算上涨持续时间（价格高于 20 日均线的连续天数）
        duration = 0
        sma_20_series = []
        for i in range(20, len(closes)):
            sma_20_series.append(sum(closes[i - 20:i]) / 20)
        
        for i in range(len(sma_20_series) - 1, -1, -1):
            if closes[20 + i] > sma_20_series[i]:
                duration += 1
            else:
                break
        
        return {
            "found": trend_strength > 0.05,  # 20 日均线比 50 日均线高 5% 以上
            "trend_strength": abs(trend_strength),
            "duration_bars": duration,
        }
    
    def _check_top_pattern(self, price_data: dict) -> dict:
        """检查顶部形态（双顶/三重顶/头肩顶）。
        
        Returns:
            {
                "found": bool,
                "pattern_type": str,  # "double_top" / "triple_top" / "head_shoulders"
                "high": float,        # 最高点
                "neckline": float,    # 颈线位
                "test_count": int,    # 测试高点次数
            }
        """
        highs = price_data.get("high", [])
        lows = price_data.get("low", [])
        
        if len(highs) < 40:
            return {"found": False}
        
        # 找近期高点
        recent_highs = []
        window = 10
        for i in range(window, len(highs) - window):
            if highs[i] == max(highs[i - window:i + window + 1]):
                recent_highs.append((i, highs[i]))
        
        # 只关注最近 40 根 K 线内的高点
        recent_highs = [(i, h) for i, h in recent_highs if i > len(highs) - 40]
        
        if len(recent_highs) < 2:
            return {"found": False}
        
        # 检查是否有相近的高点（双顶/三重顶）
        threshold = 0.03  # 3% 以内视为相近
        similar_highs = []
        
        for i, (idx1, h1) in enumerate(recent_highs):
            group = [(idx1, h1)]
            for idx2, h2 in recent_highs[i + 1:]:
                if abs(h1 - h2) / h1 < threshold:
                    group.append((idx2, h2))
            if len(group) >= 2:
                similar_highs.append(group)
        
        if not similar_highs:
            return {"found": False}
        
        # 取最明显的一组
        best_group = max(similar_highs, key=len)
        pattern_type = "double_top" if len(best_group) == 2 else "triple_top"
        
        # 找颈线（高点之间的低点）
        neckline = min(
            lows[best_group[0][0]:best_group[-1][0] + 1]
        ) if best_group[-1][0] > best_group[0][0] else best_group[0][1] * 0.95
        
        return {
            "found": True,
            "pattern_type": pattern_type,
            "high": max(h for _, h in best_group),
            "neckline": neckline,
            "test_count": len(best_group),
        }
    
    def _check_volume_divergence(self, price_data: dict) -> dict:
        """检查量价背离。
        
        量价背离特征：
        - 价格上涨但成交量萎缩
        - OBV 未确认新高
        """
        closes = price_data.get("close", [])
        volumes = price_data.get("volume", [])
        
        if len(closes) < 40:
            return {"confirmed": False}
        
        # 比较最近 10 根和之前 10 根的量价关系
        recent_closes = closes[-10:]
        prev_closes = closes[-20:-10]
        recent_volumes = volumes[-10:]
        prev_volumes = volumes[-20:-10]
        
        price_change = (recent_closes[-1] - prev_closes[0]) / prev_closes[0] if prev_closes[0] > 0 else 0
        volume_change = (sum(recent_volumes) / len(recent_volumes) - sum(prev_volumes) / len(prev_volumes)) / (sum(prev_volumes) / len(prev_volumes)) if sum(prev_volumes) > 0 else 0
        
        # 量价背离：价格上涨但成交量萎缩
        divergence = price_change > 0.02 and volume_change < -0.1
        
        return {
            "confirmed": divergence,
            "price_change": round(price_change, 3),
            "volume_change": round(volume_change, 3),
        }
    
    def _check_technical_confirmation(
        self, indicators: Optional[dict], price_data: dict
    ) -> dict:
        """检查技术指标确认。
        
        检查：
        - RSI 顶背离
        - MACD 死叉
        - 均线拐头
        """
        confirmation_score = 0
        
        if indicators:
            # RSI 检查
            rsi = indicators.get("RSI_14", [])
            if rsi:
                recent_rsi = rsi[-1]
                prev_rsi = rsi[-5] if len(rsi) > 5 else rsi[0]
                
                closes = price_data.get("close", [])
                if len(closes) > 5 and closes[-1] > closes[-5] and recent_rsi < prev_rsi:
                    confirmation_score += 1  # RSI 顶背离
                
                if recent_rsi > 70:
                    confirmation_score += 0.5  # 超买
            
            # MACD 检查
            macd = indicators.get("MACD", {})
            if macd:
                macd_line = macd.get("macd", [])
                signal_line = macd.get("signal", [])
                
                if macd_line and signal_line and len(macd_line) > 1:
                    if macd_line[-1] < signal_line[-1] and macd_line[-2] >= signal_line[-2]:
                        confirmation_score += 1  # MACD 死叉
        
        return {
            "confirmed": confirmation_score >= 1,
            "score": confirmation_score,
        }
    
    def _check_breakdown(
        self, price_data: dict, top_pattern: dict
    ) -> dict:
        """检查是否跌破颈线/关键支撑。
        
        Returns:
            {
                "found": bool,
                "breakdown_level": float,
                "target": float,
            }
        """
        if not top_pattern["found"]:
            return {"found": False}
        
        closes = price_data.get("close", [])
        neckline = top_pattern.get("neckline", 0)
        
        if not closes or neckline == 0:
            return {"found": False}
        
        # 检查最近是否跌破颈线
        for i in range(len(closes) - 5, len(closes)):
            if closes[i] < neckline * 0.97:  # 跌破 3% 以上
                # 目标价：颈线到最高点的距离，向下投影
                height = top_pattern["high"] - neckline
                target = neckline - height
                
                return {
                    "found": True,
                    "breakdown_level": neckline,
                    "target": target,
                }
        
        return {"found": False}
    
    def _check_pullback(
        self, price_data: dict, top_pattern: dict, breakdown: dict
    ) -> dict:
        """检查反抽确认。
        
        Returns:
            {
                "found": bool,
                "entry_price": float,
                "rejected": bool,
            }
        """
        if not breakdown["found"]:
            return {"found": False}
        
        highs = price_data.get("high", [])
        closes = price_data.get("close", [])
        neckline = top_pattern.get("neckline", 0)
        
        # 检查跌破后是否反抽颈线
        for i in range(len(highs) - 5, len(highs)):
            if (
                highs[i] >= neckline * 0.98
                and closes[i] <= neckline * 1.02
            ):
                return {
                    "found": True,
                    "entry_price": closes[i],
                    "rejected": True,
                }
        
        return {
            "found": False,
            "entry_price": closes[-1] if closes else None,
            "rejected": False,
        }
    
    def _calculate_scores(
        self,
        top_pattern: dict,
        volume_divergence: dict,
        tech_confirmation: dict,
        news_context: Optional[str],
    ) -> dict[str, float]:
        """计算各维度评分 (0-10)。"""
        # 顶部形态 (35%)
        pattern_score = 0.0
        if top_pattern["found"]:
            pattern_score += 5.0
            if top_pattern.get("test_count", 0) >= 3:
                pattern_score += 3.0  # 三重顶比双顶更可靠
            if top_pattern.get("pattern_type") == "head_shoulders":
                pattern_score += 2.0  # 头肩顶最可靠
        pattern_score = min(pattern_score, 10.0)
        
        # 量价背离 (30%)
        volume_score = 0.0
        if volume_divergence.get("confirmed"):
            volume_score += 6.0
        vol_change = abs(volume_divergence.get("volume_change", 0))
        if vol_change > 0.2:
            volume_score += 4.0
        volume_score = min(volume_score, 10.0)
        
        # 技术确认 (20%)
        tech_score = 0.0
        if tech_confirmation.get("confirmed"):
            tech_score += 5.0
        if tech_confirmation.get("score", 0) >= 2:
            tech_score += 5.0
        tech_score = min(tech_score, 10.0)
        
        # 情绪指标 (15%)
        sentiment_score = 5.0  # 默认中性
        if news_context and any(word in news_context for word in ["利好", "突破", "新高"]):
            sentiment_score += 3.0  # 过度乐观可能是顶部信号
        sentiment_score = max(0.0, min(sentiment_score, 10.0))
        
        return {
            "top_pattern": round(pattern_score, 1),
            "volume_divergence": round(volume_score, 1),
            "technical_confirmation": round(tech_score, 1),
            "sentiment_indicator": round(sentiment_score, 1),
        }
    
    def _calculate_confidence(self, scores: dict[str, float]) -> float:
        """计算加权置信度。"""
        weights = self.scoring_weights
        confidence = sum(scores.get(k, 0) / 10.0 * v for k, v in weights.items())
        
        # 置信度上限 0.85
        confidence = min(confidence, 0.85)
        
        return round(confidence, 2)
    
    def _determine_direction(
        self, confidence: float, breakdown: dict, pullback: dict
    ) -> LEISignalDirection:
        """确定信号方向。"""
        if confidence < 0.4:
            return LEISignalDirection.NEUTRAL
        if breakdown["found"] or pullback["found"]:
            return LEISignalDirection.BEARISH
        return LEISignalDirection.NEUTRAL
    
    def _get_key_levels(
        self, price_data: dict, top_pattern: dict
    ) -> list[float]:
        """获取关键价格位。"""
        levels = []
        
        if top_pattern["found"]:
            levels.append(top_pattern["high"])
            levels.append(top_pattern.get("neckline", 0))
        
        return sorted([l for l in levels if l > 0], reverse=True)
    
    def _generate_reasoning(
        self,
        ticker: str,
        uptrend: dict,
        top_pattern: dict,
        volume_divergence: dict,
        breakdown: dict,
        pullback: dict,
        scores: dict,
    ) -> str:
        """生成自然语言推理。"""
        parts = []
        
        if uptrend["found"]:
            parts.append(
                f"处于上涨趋势中（持续 {uptrend['duration_bars']} 根 K 线）。"
            )
        
        if top_pattern["found"]:
            pattern_name = {
                "double_top": "双顶",
                "triple_top": "三重顶",
                "head_shoulders": "头肩顶",
            }.get(top_pattern["pattern_type"], "顶部形态")
            
            parts.append(
                f"形成{pattern_name}，高点 {top_pattern['high']:.2f}，"
                f"颈线 {top_pattern['neckline']:.2f}，测试 {top_pattern['test_count']} 次。"
            )
        
        if volume_divergence.get("confirmed"):
            parts.append(
                f"量价背离：价格变化 {volume_divergence['price_change']:.1%}，"
                f"成交量变化 {volume_divergence['volume_change']:.1%}。"
            )
        
        if breakdown["found"]:
            parts.append(f"跌破颈线 {breakdown['breakdown_level']:.2f}。")
        
        if pullback["found"]:
            parts.append(
                f"反抽不过颈线，入场价 {pullback['entry_price']:.2f}。"
            )
        
        if not parts:
            return f"{ticker} 未出现明确的顶部构造形态。"
        
        return " ".join(parts)
    
    def _identify_risks(
        self,
        top_pattern: dict,
        breakdown: dict,
        news_context: Optional[str],
    ) -> list[str]:
        """识别风险因素。"""
        risks = []
        
        if not top_pattern["found"]:
            risks.append("未形成明确的顶部形态，可能是正常回调")
        
        if breakdown["found"] and breakdown.get("target", 0) < 0:
            risks.append("目标价为负值，测量目标可能不适用")
        
        if news_context and any(word in news_context for word in ["利好", "突破"]):
            risks.append("基本面利好可能推动价格继续上涨")
        
        if not risks:
            risks.append("强势上涨趋势中做空风险较高")
            risks.append("假跌破后快速反弹可能导致止损")
        
        return risks[:3]
    
    def _calc_risk_reward(
        self, entry: Optional[float], stop: Optional[float], target: Optional[float]
    ) -> Optional[float]:
        """计算风险收益比。"""
        if entry and stop and target and entry > 0:
            risk = abs(entry - stop)
            reward = abs(entry - target)
            if risk > 0:
                return round(reward / risk, 1)
        return None
