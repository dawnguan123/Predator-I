#!/usr/bin/env python3
"""
Predator-I 核心熵计算引擎
计算文本集合的香农熵，检测模因坍缩
"""

import math
import json
from collections import Counter
from typing import Dict, List, Tuple, Optional


def tokenize(texts: List[str]) -> List[str]:
    """分词 + 清洗"""
    words = []
    for text in texts:
        # 转小写，分词
        tokens = text.lower().split()
        # 清洗：只保留字母数字和常见符号
        cleaned = [t.strip('.,!?;:()[]{}"\'-') for t in tokens if len(t) > 1]
        words.extend(cleaned)
    return words


def calculate_shannon_entropy(texts: List[str]) -> float:
    """
    计算文本集合的香农熵
    
    H(X) = -Σ p(x) log₂ p(x)
    
    Args:
        texts: 文本列表
        
    Returns:
        熵值 (0-5 范围)
    """
    words = tokenize(texts)
    
    if not words:
        return 0.0
    
    counter = Counter(words)
    total = len(words)
    
    entropy = 0.0
    for count in counter.values():
        p = count / total
        if p > 0:
            entropy -= p * math.log2(p)
    
    return entropy


def calculate_weighted_entropy(meme_clusters: List[Dict]) -> float:
    """
    根据 MiniMax 输出的模因权重计算熵
    
    Args:
        meme_clusters: [{"keyword": "...", "weight": 0.35}, ...]
        
    Returns:
        熵值
    """
    entropy = 0.0
    for cluster in meme_clusters:
        weight = cluster.get("weight", 0)
        # 确保 weight 是数值类型
        try:
            weight = float(weight)
        except (TypeError, ValueError):
            weight = 0
        if weight > 0:
            entropy -= weight * math.log2(weight)
    
    return entropy


def detect_phase_change(
    h_current: float, 
    h_previous: float, 
    threshold: float = -1.5,
    mode: str = "collapse"  # "collapse" or "momentum"
) -> Dict:
    """
    检测相变（模因坍缩 or 动量飙升）
    
    Args:
        h_current: 当前熵值
        h_previous: 上一时刻熵值
        threshold: 阈值（坍缩默认 -1.5，动量默认 +1.5）
        mode: "collapse" = 做空模式, "momentum" = 做多模式
        
    Returns:
        判定结果字典
    """
    delta = h_current - h_previous
    
    if mode == "momentum":
        # 做多模式：熵值上升 + 共识增强 = 动量飙升
        return {
            "h_current": h_current,
            "h_previous": h_previous,
            "delta": delta,
            "is_momentum": delta > threshold and h_current > 2.0,
            "is_collapse": False,
            "momentum_threshold": threshold,
            "confidence": delta / threshold if threshold != 0 else 0,
            "entropy_level": "high" if h_current > 3 else ("low" if h_current < 1.5 else "medium")
        }
    else:
        # 做空模式：熵值下降 + 共识崩塌 = 坍缩
        return {
            "h_current": h_current,
            "h_previous": h_previous,
            "delta": delta,
            "is_collapse": delta < threshold and h_current < 1.5,
            "is_momentum": False,
            "collapse_threshold": threshold,
            "confidence": abs(delta) / abs(threshold) if threshold != 0 else 0,
            "entropy_level": "high" if h_current > 3 else ("low" if h_current < 1.5 else "medium")
        }


def calculate_momentum_score(volume_change_pct: float) -> float:
    """
    计算动量分数
    
    Args:
        volume_change_pct: 成交量变化百分比
        
    Returns:
        0-1 的动量分数
    """
    return min(volume_change_pct / 100, 1.0)


def calculate_semantic_score(delta_h: float, threshold: float = 1.5) -> float:
    """
    计算语义坍缩分数
    
    Args:
        delta_h: 熵值变化
        threshold: 阈值
        
    Returns:
        0-1 的语义分数
    """
    return min(abs(delta_h) / threshold, 1.0)


def calculate_final_score(
    delta_h: float,
    volume_change_pct: float,
    is_exhausted: bool = False
) -> Dict:
    """
    计算综合评分
    
    Score = Semantic_Score × Momentum_Score × (1 - Exhaustion_Penalty)
    
    Args:
        delta_h: 熵值变化
        volume_change_pct: 成交量变化
        is_exhausted: 是否能量耗尽
        
    Returns:
        综合评分结果
    """
    semantic_score = calculate_semantic_score(delta_h)
    momentum_score = calculate_momentum_score(volume_change_pct)
    exhaustion_penalty = 1.0 if is_exhausted else 0.0
    
    final_score = semantic_score * momentum_score * (1 - exhaustion_penalty)
    
    return {
        "semantic_score": semantic_score,
        "momentum_score": momentum_score,
        "exhaustion_penalty": exhaustion_penalty,
        "final_score": final_score,
        "trigger_alert": final_score > 0.7 and not is_exhausted,
        "confidence": "HIGH" if final_score > 0.8 else ("MEDIUM" if final_score > 0.5 else "LOW")
    }


# CLI 接口
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: entropy_calculator.py <command> [args]")
        print("Commands:")
        print("  calculate <json_texts>")
        print("  detect_phase <h_current> <h_previous>")
        print("  final_score <delta_h> <volume_change_pct> [is_exhausted]")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "calculate":
        texts = json.loads(sys.argv[2])
        entropy = calculate_shannon_entropy(texts)
        print(json.dumps({"entropy": entropy}))
        
    elif cmd == "detect_phase":
        h_current = float(sys.argv[2])
        h_previous = float(sys.argv[3])
        result = detect_phase_change(h_current, h_previous)
        print(json.dumps(result))
        
    elif cmd == "final_score":
        delta_h = float(sys.argv[2])
        volume_change_pct = float(sys.argv[3])
        is_exhausted = sys.argv[4].lower() == "true" if len(sys.argv) > 4 else False
        result = calculate_final_score(delta_h, volume_change_pct, is_exhausted)
        print(json.dumps(result))
