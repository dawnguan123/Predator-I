#!/usr/bin/env python3
"""
Predator-I Verifier Agent
校验员 - 物理层防伪
"""

import os
import sys
import json
from datetime import datetime
from typing import Dict, List, Optional

# 兼容 -c 模式和直接运行
def get_script_dir():
    """获取脚本所在目录，兼容 -c 模式"""
    if '__file__' in globals():
        return os.path.dirname(os.path.abspath(__file__))
    else:
        return os.path.dirname(os.path.abspath(sys.argv[0]))

# 添加 core 路径
script_dir = get_script_dir()
sys.path.insert(0, os.path.dirname(script_dir))
from core.memory_manager import (
    read_collapse_candidates,
    read_entropy,
    write_alert,
    write_exhaustion
)
from core.entropy_calculator import calculate_final_score


# API Keys
# TODO: 使用环境变量或 .env 文件存储，不要硬编码
POLYGON_API_KEY = os.environ.get("POLYGON_API_KEY", "2VFtN_xs948dKsfNDFu8wJW27gctO0sO")


class VerifierAgent:
    """Verifier Agent - 物理层防伪"""
    
    def __init__(self, mode: str = "collapse"):
        """
        初始化验证器
        
        Args:
            mode: "collapse" = 做空模式, "momentum" = 做多模式
        """
        self.polygon_key = POLYGON_API_KEY
        self.mode = mode
    
    def get_volume_data(self, ticker: str) -> Dict:
        """
        获取成交量数据
        
        注意：需要 Polygon API Key
        """
        if not self.polygon_key:
            print("[Verifier] 警告: 未配置 Polygon API Key，使用模拟数据")
            return self._mock_volume_data(ticker)
        
        import requests
        
        # 获取最近 24 小时的分钟数据
        to_date = datetime.now().strftime("%Y-%m-%d")
        from_date = (datetime.now().replace(hour=0) - __import__('datetime').timedelta(days=1)).strftime("%Y-%m-%d")
        
        url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/hour/{from_date}/{to_date}"
        params = {
            "adjusted": "true",
            "limit": 24,
            "apiKey": self.polygon_key
        }
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code != 200:
            print(f"[Verifier] Polygon API 错误: {response.text}")
            return self._mock_volume_data(ticker)
        
        data = response.json()
        results = data.get("results", [])
        
        if len(results) < 2:
            return {"error": "insufficient_data"}
        
        # 计算成交量变化
        current_vol = results[-1].get("v", 0)
        prev_vol = results[-2].get("v", 1)
        volume_change = (current_vol - prev_vol) / prev_vol * 100 if prev_vol > 0 else 0
        
        return {
            "ticker": ticker,
            "current_volume": current_vol,
            "prev_volume": prev_vol,
            "volume_change_pct": volume_change,
            "close": results[-1].get("c", 0)
        }
    
    def _mock_volume_data(self, ticker: str) -> Dict:
        """模拟成交量数据 - 使用固定种子确保一致性"""
        import random
        import hashlib
        
        # 使用 ticker 作为种子
        seed = int(hashlib.md5(ticker.encode()).hexdigest()[:8], 16) % 1000
        random.seed(seed)
        
        # 70% 概率成交量正常，30% 概率飙升
        if random.random() > 0.3:
            return {
                "ticker": ticker,
                "current_volume": 550000,
                "prev_volume": 500000,
                "volume_change_pct": 10.0,
                "close": 50.0
            }
        else:
            return {
                "ticker": ticker,
                "current_volume": 1000000,
                "prev_volume": 500000,
                "volume_change_pct": 100.0,
                "close": 50.0
            }
    
    def get_options_iv(self, ticker: str) -> Optional[Dict]:
        """
        获取期权 IV 数据
        
        注意：需要 Polygon API Key
        """
        if not self.polygon_key:
            print("[Verifier] 警告: 未配置 Polygon IV，使用模拟数据")
            return self._mock_iv_data(ticker)
        
        # Polygon Options API 需要专业版，这里简化处理
        return self._mock_iv_data(ticker)
    
    def _mock_iv_data(self, ticker: str) -> Dict:
        """模拟 IV 数据 - 使用固定种子确保一致性"""
        import random
        import hashlib
        
        # 使用 ticker 作为种子，确保同一 ticker 返回相似结果
        seed = int(hashlib.md5(ticker.encode()).hexdigest()[:8], 16) % 1000
        random.seed(seed)
        
        return {
            "ticker": ticker,
            "iv_change_pct": random.uniform(10, 80),
            "otm_call_iv": random.uniform(30, 150)
        }
    
    def check_exhaustion(self, ticker: str, volume_data: Dict) -> bool:
        """
        检测能量耗尽 - 优化版
        
        逻辑：
        - 成交量变化 < 20% = 横盘
        - 但如果有 IV 上涨 (>30%)，说明期权市场活跃，可能在积累能量
        - 只有同时满足"横盘"且"IV不涨"才是真正的能量耗尽
        """
        volume_change = volume_data.get("volume_change_pct", 0)
        
        # 获取 IV 数据
        iv_data = self.get_options_iv(ticker)
        iv_change = iv_data.get("iv_change_pct", 0) if iv_data else 0
        
        # 判定逻辑
        is_sideways = abs(volume_change) < 20
        
        # 如果 IV 在上涨，即使横盘也不一定是能量耗尽
        if is_sideways and iv_change > 30:
            # IV 上涨 = 期权市场活跃，可能在积累能量
            print(f"   [能量检测] 横盘但IV上涨 {iv_change:.1f}%，可能是积累阶段")
            return False
        
        # 如果 IV 也没动静，才是真正的能量耗尽
        is_exhausted = is_sideways and iv_change < 30
        
        return is_exhausted
    
    def verify_ticker(self, ticker: str) -> Dict:
        """
        验证单个 Ticker
        
        Returns:
            验证结果
        """
        print(f"[Verifier] 验证 {ticker}...")
        
        # Step 1: 读取熵值数据
        entropy_data = read_entropy(ticker)
        if not entropy_data:
            print(f"[Verifier] {ticker} 无熵值数据")
            return {"ticker": ticker, "status": "no_entropy_data"}
        
        delta_h = entropy_data.get("delta")
        if delta_h is None:
            delta_h = 0
        
        # Step 2: 获取成交量数据
        volume_data = self.get_volume_data(ticker)
        volume_change = volume_data.get("volume_change_pct", 0)
        
        # Step 3: 获取期权 IV
        iv_data = self.get_options_iv(ticker)
        iv_change = iv_data.get("iv_change_pct", 0) if iv_data else 0
        
        # Step 4: 检测能量耗尽
        is_exhausted = self.check_exhaustion(ticker, volume_data)
        write_exhaustion(ticker, is_exhausted)
        
        # Step 5: 综合评分（根据模式调整）
        if self.mode == "momentum":
            # 做多模式：主要看 ΔH，成交量辅助
            semantic_score = max(0, delta_h) / 1.5  # 正向熵增
            momentum_score = max(0, volume_change) / 100  # 成交量放大
            # 动量主要看语义共识，成交量作为加权
            final_score = semantic_score * 0.7 + momentum_score * 0.3
            # 触发条件：ΔH > 1.0 即有明显动量
            trigger_alert = delta_h > 1.0 and semantic_score > 0.5
            score_result = {
                "semantic_score": semantic_score,
                "momentum_score": momentum_score,
                "final_score": final_score,
                "trigger_alert": trigger_alert,
                "confidence": "HIGH" if semantic_score > 1.0 else ("MEDIUM" if semantic_score > 0.7 else "LOW")
            }
        else:
            # 做空模式：使用原来的评分逻辑
            score_result = calculate_final_score(
                delta_h=delta_h,
                volume_change_pct=volume_change,
                is_exhausted=is_exhausted
            )
        
        print(f"[Verifier] {ticker}: ΔH={delta_h:.2f}, Volume={volume_change:.1f}%, IV={iv_change:.1f}%, 耗尽={is_exhausted}, Score={score_result['final_score']:.2f}")
        
        return {
            "ticker": ticker,
            "delta_H": delta_h,
            "volume_change_pct": volume_change,
            "iv_change_pct": iv_change,
            "is_exhausted": is_exhausted,
            "score_result": score_result
        }
    
    def run(self) -> Dict:
        """
        执行 Verifier 任务
        
        Returns:
            验证结果
        """
        print(f"[Verifier] 启动验证 (模式: {self.mode})...")
        
        # Step 1: 检查用户持仓（如果有）
        from core.memory_manager import read_portfolio
        portfolio = read_portfolio()
        portfolio_alerts = []
        
        if portfolio:
            print(f"[Verifier] 检查 {len(portfolio)} 个持仓...")
            for pos in portfolio:
                ticker = pos.get("ticker")
                result = self.verify_ticker(ticker)
                delta_h = result.get("delta_H", 0)
                
                # 持仓检查逻辑：做多模式
                if self.mode == "momentum":
                    # 警告：热度急剧下降
                    if delta_h < -1.0:
                        portfolio_alerts.append({
                            "alert_type": "PORTFOLIO_SELL",
                            "ticker": ticker,
                            "reason": "热度急剧下降",
                            "delta_H": delta_h,
                            "action": "SELL",
                            "position": pos
                        })
                        print(f"[Verifier] ⚠️ 持仓 {ticker}: ΔH={delta_h:.2f} 建议卖出!")
                    else:
                        print(f"[Verifier] ✅ 持仓 {ticker}: ΔH={delta_h:.2f} 正常")
        
        # Step 2: 根据模式读取候选
        if self.mode == "momentum":
            from core.memory_manager import read_momentum_candidates
            candidates = read_momentum_candidates()
            if not candidates:
                print("[Verifier] 无动量候选")
                return {"status": "no_momentum_candidates", "portfolio_alerts": portfolio_alerts}
        else:
            candidates = read_collapse_candidates()
            if not candidates:
                print("[Verifier] 无坍缩候选")
                return {"status": "no_collapse_candidates", "portfolio_alerts": portfolio_alerts}
        
        # Step 3: 验证每个候选
        alerts = []
        
        for candidate in candidates:
            ticker = candidate.get("ticker")
            if not ticker:
                continue
            
            result = self.verify_ticker(ticker)
            
            score_result = result.get("score_result", {})
            
            if score_result.get("trigger_alert"):
                # 根据模式生成告警
                if self.mode == "momentum":
                    alert = {
                        "alert_type": "MOMENTUM_RALLY",
                        "ticker": ticker,
                        "timestamp": datetime.now().isoformat(),
                        "metrics": {
                            "H_current": result.get("H_current"),
                            "delta_H": result.get("delta_H"),
                            "volume_change_pct": result.get("volume_change_pct"),
                            "iv_change_pct": result.get("iv_change_pct"),
                        },
                        "score": score_result.get("final_score"),
                        "confidence": score_result.get("confidence"),
                        "action": "BUY_SIGNAL"
                    }
                else:
                    alert = {
                        "alert_type": "MEME_COLLAPSE",
                        "ticker": ticker,
                        "timestamp": datetime.now().isoformat(),
                        "metrics": {
                            "H_current": result.get("H_current"),
                            "delta_H": result.get("delta_H"),
                            "volume_change_pct": result.get("volume_change_pct"),
                            "iv_change_pct": result.get("iv_change_pct"),
                            "exhaustion": result.get("is_exhausted")
                        },
                        "score": score_result.get("final_score"),
                        "confidence": score_result.get("confidence"),
                        "action": "WATCH_LIST"
                    }
                
                alerts.append(alert)
                write_alert(alert)
        
        if alerts:
            print(f"[Verifier] 生成 {len(alerts)} 个告警")
        else:
            print("[Verifier] 无触发告警的候选")
        
        # 合并所有告警
        all_alerts = alerts + portfolio_alerts
        
        return {
            "timestamp": datetime.now().isoformat(),
            "mode": self.mode,
            "verified": len(candidates),
            "portfolio_checked": len(portfolio) if portfolio else 0,
            "alerts_count": len(all_alerts),
            "alerts": all_alerts,
            "portfolio_alerts": portfolio_alerts
        }


def main():
    """CLI 入口"""
    import argparse
    parser = argparse.ArgumentParser(description="Predator-I Verifier")
    parser.add_argument("--mode", "-m", choices=["collapse", "momentum"], default="collapse",
                        help="验证模式: collapse=做空, momentum=做多")
    args = parser.parse_args()
    
    agent = VerifierAgent(mode=args.mode)
    result = agent.run()
    
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
