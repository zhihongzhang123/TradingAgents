#!/opt/homebrew/bin/python3
# -*- coding: utf-8 -*-
"""LEI Signal Agents 测试脚本。

使用模拟数据测试破底翻和顶部构造 Agent 的输出。
"""

import sys
from pathlib import Path

# 添加 lei_signals 目录到路径
lei_signals_path = Path(__file__).parent.parent
sys.path.insert(0, str(lei_signals_path))

from bottom_reversal_agent import BottomReversalAgent
from top_formation_agent import TopFormationAgent
from schemas import render_lei_signal


def generate_mock_data(pattern: str = "bottom_reversal") -> dict:
    """生成模拟价格数据。
    
    Args:
        pattern: 'bottom_reversal' 或 'top_formation'
    
    Returns:
        price_data 字典
    """
    import math
    
    closes = []
    highs = []
    lows = []
    volumes = []
    
    if pattern == "bottom_reversal":
        # 模拟破底翻形态
        # 阶段 1：下跌
        price = 100
        for i in range(20):
            price *= (1 - 0.015)
            closes.append(price)
            highs.append(price * 1.01)
            lows.append(price * 0.99)
            volumes.append(1000000)
        
        # 阶段 2：破底
        price *= 0.95  # 跌破支撑
        for i in range(5):
            price *= (1 - 0.005)
            closes.append(price)
            highs.append(price * 1.005)
            lows.append(price * 0.995)
            volumes.append(1500000)
        
        # 阶段 3：企稳
        for i in range(8):
            closes.append(price)
            highs.append(price * 1.005)
            lows.append(price * 0.995)
            volumes.append(800000)
        
        # 阶段 4：放量突破
        for i in range(5):
            price *= (1 + 0.02)
            closes.append(price)
            highs.append(price * 1.015)
            lows.append(price * 0.985)
            volumes.append(2000000)
        
        # 阶段 5：回踩
        price *= 0.99
        closes.append(price)
        highs.append(price * 1.01)
        lows.append(price * 0.995)
        volumes.append(600000)
        
        # 阶段 6：开始反弹
        for i in range(5):
            price *= (1 + 0.01)
            closes.append(price)
            highs.append(price * 1.01)
            lows.append(price * 0.99)
            volumes.append(1200000)
    
    elif pattern == "top_formation":
        # 模拟顶部构造形态（双顶）
        price = 100
        
        # 阶段 1：上涨
        for i in range(30):
            price *= (1 + 0.012)
            closes.append(price)
            highs.append(price * 1.01)
            lows.append(price * 0.99)
            volumes.append(1000000)
        
        # 阶段 2：第一个顶
        top1 = price
        for i in range(5):
            price *= (1 - 0.01)
            closes.append(price)
            highs.append(price * 1.02)
            lows.append(price * 0.98)
            volumes.append(1200000)
        
        # 阶段 3：回落后再次上涨
        for i in range(10):
            price *= (1 + 0.015)
            closes.append(price)
            highs.append(price * 1.01)
            lows.append(price * 0.99)
            volumes.append(900000)  # 量价背离
        
        # 阶段 4：第二个顶（略低于第一个）
        top2 = price * 0.98
        for i in range(5):
            price *= (1 - 0.02)
            closes.append(price)
            highs.append(price * 1.01)
            lows.append(price * 0.99)
            volumes.append(1500000)
        
        # 阶段 5：跌破颈线
        neckline = min(closes[-20:]) * 1.02
        for i in range(5):
            price *= (1 - 0.025)
            closes.append(price)
            highs.append(price * 1.01)
            lows.append(price * 0.99)
            volumes.append(1800000)
    
    else:
        raise ValueError(f"Unknown pattern: {pattern}")
    
    # 补齐长度
    n = len(closes)
    opens = [c * 0.998 for c in closes[:n]]
    
    return {
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    }


def test_bottom_reversal():
    """测试破底翻 Agent。"""
    print("=" * 60)
    print("测试：破底翻 Agent")
    print("=" * 60)
    
    agent = BottomReversalAgent()
    price_data = generate_mock_data("bottom_reversal")
    
    indicators = {
        "RSI_14": [45] * 10 + [35, 30, 28, 32, 35, 40, 45, 50, 55, 58],
        "MACD": {
            "macd": [-1] * 10 + [-0.5, -0.3, -0.1, 0.1, 0.3, 0.5, 0.7, 0.8, 0.9, 1.0],
            "signal": [-0.8] * 10 + [-0.6, -0.4, -0.2, 0, 0.2, 0.4, 0.6, 0.7, 0.8, 0.9],
        }
    }
    
    signal = agent.analyze("TEST", price_data, indicators)
    
    print(f"标的: {signal.ticker}")
    print(f"信号类型: {signal.signal_type.value}")
    print(f"方向: {signal.direction.value}")
    print(f"置信度: {signal.confidence}")
    print(f"入场价: {signal.entry_price}")
    print(f"止损: {signal.stop_loss}")
    print(f"目标: {signal.target_price}")
    print(f"风险收益比: {signal.risk_reward_ratio}")
    print(f"成交量确认: {signal.volume_confirmation}")
    print(f"持仓周期: {signal.time_horizon}")
    print()
    print("评分:")
    for dim, score in signal.scores.items():
        print(f"  {dim}: {score}/10")
    print()
    print("推理:")
    print(f"  {signal.reasoning}")
    print()
    print("风险因素:")
    for risk in signal.risk_factors:
        print(f"  - {risk}")
    print()
    
    return signal


def test_top_formation():
    """测试顶部构造 Agent。"""
    print("=" * 60)
    print("测试：顶部构造 Agent")
    print("=" * 60)
    
    agent = TopFormationAgent()
    price_data = generate_mock_data("top_formation")
    
    indicators = {
        "RSI_14": [55] * 10 + [65, 70, 72, 70, 68, 65, 60, 55, 50, 45],
        "MACD": {
            "macd": [1] * 10 + [1.2, 1.1, 1.0, 0.8, 0.5, 0.2, -0.1, -0.3, -0.5, -0.7],
            "signal": [0.8] * 10 + [0.9, 1.0, 1.0, 0.9, 0.7, 0.4, 0.1, -0.2, -0.4, -0.6],
        }
    }
    
    signal = agent.analyze("TEST", price_data, indicators)
    
    print(f"标的: {signal.ticker}")
    print(f"信号类型: {signal.signal_type.value}")
    print(f"方向: {signal.direction.value}")
    print(f"置信度: {signal.confidence}")
    print(f"入场价: {signal.entry_price}")
    print(f"止损: {signal.stop_loss}")
    print(f"目标: {signal.target_price}")
    print(f"风险收益比: {signal.risk_reward_ratio}")
    print(f"成交量确认: {signal.volume_confirmation}")
    print(f"持仓周期: {signal.time_horizon}")
    print()
    print("评分:")
    for dim, score in signal.scores.items():
        print(f"  {dim}: {score}/10")
    print()
    print("推理:")
    print(f"  {signal.reasoning}")
    print()
    print("风险因素:")
    for risk in signal.risk_factors:
        print(f"  - {risk}")
    print()
    
    return signal


def main():
    """运行所有测试。"""
    print()
    print("LEI Signal Agents 测试")
    print("=" * 60)
    print()
    
    try:
        bottom_signal = test_bottom_reversal()
        print()
        print("-" * 60)
        print()
        
        top_signal = test_top_formation()
        print()
        print("-" * 60)
        print()
        
        # 渲染输出
        print("破底翻信号渲染:")
        print(render_lei_signal(bottom_signal))
        print()
        print("顶部构造信号渲染:")
        print(render_lei_signal(top_signal))
        print()
        
        print("=" * 60)
        print("测试通过!")
        return 0
        
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
