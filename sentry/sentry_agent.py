#!/usr/bin/env python3
"""
Predator-I Sentry Agent
哨兵 - 广域寻猎，发现热度加速度最大的美股标的
"""

import os
import sys
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Set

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
from core.composio_client import ExaClient
from core.memory_manager import write_candidates, read_candidates


# API Keys
# TODO: 使用环境变量或 .env 文件存储，不要硬编码
EXA_API_KEY = os.environ.get("EXA_API_KEY", "cdd5c4fa-7eaa-4d07-bb32-a0610c7d7461")


class SentryAgent:
    """Sentry Agent - 广域寻猎"""
    
    # 常见的股票论坛和社交媒体
    SOURCES = [
        "reddit.com/r/wallstreetbets",
        "reddit.com/r/stocks",
        "reddit.com/r/investing",
        "stocktwits.com",
        "twitter.com",
        "x.com"
    ]
    
    # 需要剔除的词（常见误报 + 常驻老票）
    BLOCKLIST = [
        # 非股票
        "etf", "fund", "reit", "trust",
        # 诈骗
        "airdrop", "giveaway", "scam", "free",
        # 常见误报
        "WHY", "IS", "GO", "ARE", "THE", "AND", "FOR", "YOU", 
        "BUT", "NOT", "ALL", "CAN", "HAS", "HAD", "WAS", "WHO",
        "WILL", "BE", "TO", "IN", "ON", "AT", "BY", "IF", "OR",
        "CNN", "USA", "FDA", "IPO", "CEO", "SEC", "NOW", "NEW",
        "GET", "ONE", "TWO", "JAN", "FEB", "MAR", "APR", "MAY",
        "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
        "GOING", "UP", "DOWN", "LIVE", "WSB", "ALL", "TOP", "NEW",
        # 新闻网站
        "REUTERS", "CNBC", "BLOOMBERG", "WSJ"
    ]
    
    # 常驻老票 - 需要过滤（热度太高，已无弹性）+ ETF
    LEGACY_TICKERS = {"TSLA", "GME", "NVDA", "AAPL", "MSFT", "AMD", "AMZN", "META", 
                      "SPY", "QQQ", "IWM", "DIA",  # ETFs
                      "WMT", "KO", "PEP", "JNJ",  # 低波动物
                      "GOOG", "GOOGL", "MARA", "RIOT"}  # 矿业股
    
    def __init__(self):
        self.exa = ExaClient(EXA_API_KEY)
    
    def build_query(self) -> str:
        """
        构建搜索查询 - v3.0 实时版
        
        改进：
        1. 更精确的时间过滤
        2. 更多来源
        3. 排除新闻网站
        """
        # 核心：寻找正在发生的股票讨论
        base = "stock ticker reddit OR stocktwits"
        
        # 更短的时间窗口
        time_filter = "last 1 hour"
        
        # 来源：排除新闻网站，只看散户讨论
        sources = "site:reddit.com OR site:stocktwits.com"
        
        # 排除新闻源
        exclude = "-site:reuters.com -site:cnbc.com -site:bloomberg.com -site:wsj.com"
        
        return f"({base}) ({time_filter}) ({sources}) ({exclude})"
    
    def extract_tickers(self, results: List[Dict]) -> List[Dict]:
        """
        从搜索结果中提取 Ticker - v2.0 改进版
        
        增加常驻老票过滤
        """
        ticker_pattern = r'\b([A-Z]{1,5})\b'
        seen: Set[str] = set()
        extracted = []
        
        for item in results:
            title = item.get("title", "")
            url = item.get("url", "")
            text = f"{title} {url}"
            
            # 匹配 Ticker
            matches = re.findall(ticker_pattern, text)
            
            for ticker in matches:
                # 过滤
                if ticker in seen:
                    continue
                if ticker in self.BLOCKLIST:
                    continue
                if len(ticker) < 2:
                    continue
                # 过滤常驻老票（这是关键！）
                if ticker in self.LEGACY_TICKERS:
                    print(f"   [过滤] {ticker} (常驻老票)")
                    continue
                # 常见误报
                if ticker in ["USD", "CEO", "CNN", "USA", "FDA", "IPO"]:
                    continue
                
                seen.add(ticker)
                extracted.append({
                    "ticker": ticker,
                    "title": title,
                    "url": url,
                    "score": item.get("score", 0)
                })
        
        return extracted
    
    def calculate_acceleration(
        self, 
        current: List[Dict], 
        previous: List[Dict]
    ) -> List[Dict]:
        """
        计算热度加速度
        
        对比当前结果和历史结果，计算加速度
        """
        # 构建历史 Ticker 映射
        prev_scores = {}
        for p in previous:
            ticker = p.get("ticker")
            if ticker:
                prev_scores[ticker] = p.get("score", 0)
        
        # 计算加速度
        result = []
        for c in current:
            ticker = c.get("ticker")
            current_score = c.get("score", 0)
            prev_score = prev_scores.get(ticker, 0.01)  # 避免除零
            
            # 加速度 = (当前分数 - 历史分数) / 历史分数
            if prev_score > 0:
                acceleration = (current_score - prev_score) / prev_score
            else:
                acceleration = current_score
            
            c["acceleration"] = acceleration
            c["sources"] = 1  # 简化
            result.append(c)
        
        # 按加速度排序
        result.sort(key=lambda x: x.get("acceleration", 0), reverse=True)
        return result
    
    def run(self, max_results: int = 20) -> Dict:
        """
        执行 Sentry 任务 - v3.0 多维度搜索版
        
        改进：多组搜索词，综合评分
        """
        print(f"[Sentry v3.0] 启动扫描...")
        
        all_candidates = []
        
        # 多组搜索词
        search_queries = [
            "stock ticker trending reddit",
            "stock discussion viral reddit today", 
            "stock buy OR hold OR squeeze reddit",
            "penny stock reddit rising"
        ]
        
        for query in search_queries:
            print(f"   搜索: {query}")
            
            raw_results = self.exa.search(
                query=query,
                num_results=30,
                category="social"
            )
            
            if isinstance(raw_results, dict) and "error" in raw_results:
                print(f"   错误: {raw_results['error']}")
                continue
            
            # 提取 Ticker
            candidates = self.extract_tickers(raw_results)
            all_candidates.extend(candidates)
        
        # 去重
        seen = {}
        unique = []
        for c in all_candidates:
            ticker = c['ticker']
            if ticker not in seen:
                seen[ticker] = c
                unique.append(c)
        
        # 按 score 排序
        unique.sort(key=lambda x: x.get('score', 0), reverse=True)
        
        # 取 TOP N
        top_candidates = unique[:max_results]
        
        # 写入状态
        write_candidates(top_candidates, ttl_hours=2)
        
        print(f"[Sentry v3.0] 完成！发现 {len(top_candidates)} 个候选")
        
        return {
            "timestamp": datetime.now().isoformat(),
            "count": len(top_candidates),
            "candidates": top_candidates
        }


def main():
    """CLI 入口"""
    agent = SentryAgent()
    
    max_results = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    result = agent.run(max_results=max_results)
    
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
