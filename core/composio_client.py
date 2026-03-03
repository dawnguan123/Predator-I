#!/usr/bin/env python3
"""
Predator-I Composio MCP 客户端
通过 Composio API 调用 Exa 和 Polygon 服务
"""

import os
import json
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta


# API Keys（从环境变量或配置读取）
COMPOSIO_API_KEY = os.environ.get("COMPOSIO_API_KEY", "ak_mGMTvVjjqN8OxkW-rtjI")
EXA_API_KEY = os.environ.get("EXA_API_KEY", "4a2d6498-0a35-4667-bd8a-8c338f757a74")
POLYGON_API_KEY = os.environ.get("POLYGON_API_KEY", "M8hcqVh_i6F7pKH2I13jI6nDf7l40LH7")

COMPOSIO_BASE_URL = "https://api.composio.sh"


class ExaClient:
    """Exa 语义搜索客户端"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.exa.ai"
    
    def search(
        self,
        query: str,
        num_results: int = 50,
        category: str = "social",
        language: str = "en",
        time_filter: str = "2h"
    ) -> List[Dict]:
        """
        语义搜索
        
        Args:
            query: 搜索查询
            num_results: 返回数量
            category: 内容类别
            language: 语言
            time_filter: 时间过滤
            
        Returns:
            搜索结果列表
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # 计算时间戳
        if time_filter.endswith("h"):
            hours = int(time_filter[:-1])
            from_timestamp = (datetime.now() - timedelta(hours=hours)).isoformat()
        else:
            from_timestamp = None
        
        payload = {
            "query": query,
            "numResults": num_results,
            "category": category,
            "language": language,
            "type": "auto"
        }
        
        if from_timestamp:
            payload["fromPublishedDate"] = from_timestamp
        
        response = requests.post(
            f"{self.base_url}/search",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            return {"error": response.text, "status": response.status_code}
        
        results = response.json()
        
        # 提取 Ticker
        extracted = []
        for item in results.get("results", []):
            title = item.get("title", "")
            url = item.get("url", "")
            
            # 简单 Ticker 提取（实际应该更复杂）
            extracted.append({
                "title": title,
                "url": url,
                "published_at": item.get("publishedDate"),
                "score": item.get("score", 0)
            })
        
        return extracted
    
    def get_contents(self, urls: List[str], text: bool = True) -> List[Dict]:
        """
        获取页面内容
        
        Args:
            urls: URL 列表
            text: 是否只返回文本
            
        Returns:
            内容列表
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "urls": urls,
            "text": text
        }
        
        response = requests.post(
            f"{self.base_url}/contents",
            headers=headers,
            json=payload,
            timeout=60
        )
        
        if response.status_code != 200:
            return [{"error": response.text}]
        
        results = response.json()
        return results.get("results", [])


class PolygonClient:
    """Polygon 股票数据客户端"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.polygon.io/v2"
    
    def get_agg(
        self,
        ticker: str,
        timespan: str = "hour",
        from_date: str = None,
        to_date: str = None,
        limit: int = 24
    ) -> Dict:
        """
        获取聚合 K 线数据
        
        Args:
            ticker: 股票代码
            timespan: 时间周期 (minute, hour, day)
            from_date: 开始日期 (YYYY-MM-DD)
            to_date: 结束日期 (YYYY-MM-DD)
            limit: 数据条数
            
        Returns:
            K 线数据
        """
        if not to_date:
            to_date = datetime.now().strftime("%Y-%m-%d")
        if not from_date:
            from_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        
        url = f"{self.base_url}/aggs/ticker/{ticker}/range/1/{timespan}/{from_date}/{to_date}"
        params = {
            "adjusted": "true",
            "limit": limit,
            "apiKey": self.api_key
        }
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code != 200:
            return {"error": response.text, "status": response.status_code}
        
        data = response.json()
        
        # 计算成交量变化
        results = data.get("results", [])
        if len(results) >= 2:
            current_vol = results[-1].get("v", 0)
            prev_vol = results[-2].get("v", 1)
            volume_change = (current_vol - prev_vol) / prev_vol * 100 if prev_vol > 0 else 0
        else:
            volume_change = 0
        
        return {
            "ticker": ticker,
            "results": results,
            "volume_change_pct": volume_change,
            "count": len(results)
        }
    
    def get_previous_close(self, ticker: str) -> Dict:
        """获取前一交易日收盘价"""
        url = f"{self.base_url}/aggs/ticker/{ticker}/prev"
        params = {"apiKey": self.api_key}
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code != 200:
            return {"error": response.text}
        
        data = response.json()
        return data.get("results", [{}])[0]


def exa_search(query: str, num_results: int = 50) -> str:
    """CLI: Exa 搜索"""
    client = ExaClient(EXA_API_KEY)
    results = client.search(query, num_results)
    return json.dumps(results, indent=2)


def exa_get_contents(urls: str) -> str:
    """CLI: Exa 获取内容"""
    client = ExaClient(EXA_API_KEY)
    url_list = json.loads(urls)
    results = client.get_contents(url_list)
    return json.dumps(results, indent=2)


def polygon_agg(ticker: str, timespan: str = "hour", limit: int = 24) -> str:
    """CLI: Polygon K 线"""
    client = PolygonClient(POLYGON_API_KEY)
    results = client.get_agg(ticker, timespan, limit=limit)
    return json.dumps(results, indent=2)


# CLI 接口
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: composio_client.py <command> [args]")
        print("Commands:")
        print("  exa_search <query> [num_results]")
        print("  exa_get_contents <json_urls>")
        print("  polygon_agg <ticker> [timespan] [limit]")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "exa_search":
        query = sys.argv[2] if len(sys.argv) > 2 else "stock"
        num_results = int(sys.argv[3]) if len(sys.argv) > 3 else 50
        print(exa_search(query, num_results))
        
    elif cmd == "exa_get_contents":
        urls = sys.argv[2] if len(sys.argv) > 2 else "[]"
        print(exa_get_contents(urls))
        
    elif cmd == "polygon_agg":
        ticker = sys.argv[2] if len(sys.argv) > 2 else "NVDA"
        timespan = sys.argv[3] if len(sys.argv) > 3 else "hour"
        limit = int(sys.argv[4]) if len(sys.argv) > 4 else 24
        print(polygon_agg(ticker, timespan, limit))
