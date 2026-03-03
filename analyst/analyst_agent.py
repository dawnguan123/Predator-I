#!/usr/bin/env python3
"""
Predator-I Analyst Agent
分析师 - 语义熵减检测
"""

import os
import sys
import json
import time
import signal
from datetime import datetime
from typing import Dict, List, Optional

# 超时处理
class TimeoutError(Exception):
    pass

def timeout_handler(signum, frame):
    raise TimeoutError("Script timed out")

def set_timeout(seconds):
    """设置超时 (Unix/macOS)"""
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(seconds)

# 解析命令行参数中的超时设置
if len(sys.argv) > 2:
    try:
        TIMEOUT_SEC = int(sys.argv[2])
        set_timeout(TIMEOUT_SEC)
        print(f"[Analyst] 超时设置为 {TIMEOUT_SEC} 秒")
    except ValueError:
        pass

# 兼容 -c 模式和直接运行
def get_script_dir():
    """获取脚本所在目录，兼容 -c 模式"""
    if '__file__' in globals():
        return os.path.dirname(os.path.abspath(__file__))
    else:
        # -c 模式下的备用路径
        return os.path.dirname(os.path.abspath(sys.argv[0]))

# 添加 core 路径
script_dir = get_script_dir()
sys.path.insert(0, os.path.dirname(script_dir))
from core.composio_client import ExaClient
from core.memory_manager import (
    read_candidates, 
    write_entropy, 
    read_entropy,
    write_collapse_candidates
)
from core.entropy_calculator import (
    calculate_weighted_entropy,
    detect_phase_change
)


# API Keys
# TODO: 使用环境变量或 .env 文件存储，不要硬编码
EXA_API_KEY = os.environ.get("EXA_API_KEY", "cdd5c4fa-7eaa-4d07-bb32-a0610c7d7461")
MINIMAX_API_KEY = os.environ.get("MINIMAX_API_KEY", "sk-cp-QgFKvN7TycJIlAxQGaHIMihzqvSw_c4R1fd9qrtlWZBwUKbA9lu9g2ZT9Ldv9bW76kP3tBR_HIm_ENldJTJL04pQaSGH48VtFtDlaAYaOzHUTK1jTttpgdU")


class AnalystAgent:
    """Analyst Agent - 语义熵减检测 + 动量检测"""
    
    def __init__(self, mode: str = "collapse"):
        """
        初始化分析器
        
        Args:
            mode: "collapse" = 做空模式, "momentum" = 做多模式
        """
        self.exa = ExaClient(EXA_API_KEY)
        self.mode = mode  # collapse or momentum
        # 兼容 -c 模式
        if '__file__' in globals():
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        else:
            base_dir = os.path.dirname(os.path.dirname(sys.argv[0]))
        self.prompt_path = os.path.join(base_dir, "prompts", "distiller.md")
    
    def load_prompt(self, ticker: str, raw_texts: str) -> str:
        """加载 prompt 模板 v2.1"""
        # 使用 v2.1 prompt
        prompt_path = self.prompt_path.replace(".md", "_v2.md")
        
        # 如果 v2 不存在，使用原版
        if not os.path.exists(prompt_path):
            prompt_path = self.prompt_path
        
        with open(prompt_path, 'r') as f:
            template = f.read()
        
        # 替换变量
        prompt = template.replace("{TICKER}", ticker)
        prompt = prompt.replace("{NUM}", str(len(raw_texts.split("\n"))))
        prompt = prompt.replace("{RAW_TEXTS}", raw_texts[:6000])  # 限制长度
        
        return prompt
    
    def call_minimax(self, prompt: str) -> Optional[Dict]:
        """
        调用 MiniMax API
        """
        if not MINIMAX_API_KEY:
            print("[Analyst] 警告: 未配置 MiniMax API Key，使用模拟数据")
            return self._mock_minimax_response()
        
        import requests
        
        url = "https://api.minimaxi.com/v1/text/chatcompletion_v2"
        headers = {
            "Authorization": f"Bearer {MINIMAX_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "MiniMax-M2.1",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3
        }
        
        # 添加重试逻辑
        max_retries = 2
        for attempt in range(max_retries):
            try:
                print(f"[Analyst] MiniMax API 调用中... (尝试 {attempt + 1}/{max_retries})")
                response = requests.post(url, headers=headers, json=payload, timeout=60)  # 减少超时时间
                break
            except requests.exceptions.Timeout:
                print(f"[Analyst] MiniMax API 超时 (尝试 {attempt + 1}/{max_retries})")
                if attempt == max_retries - 1:
                    return self._mock_minimax_response()
                time.sleep(2)
            except Exception as e:
                print(f"[Analyst] MiniMax API 错误: {e}")
                return self._mock_minimax_response()
        
        if response.status_code != 200:
            print(f"[Analyst] MiniMax API 错误: {response.status_code}")
            return self._mock_minimax_response()
        
        data = response.json()
        
        # 检查错误
        base_resp = data.get("base_resp", {})
        if base_resp.get("status_code") != 0:
            print(f"[Analyst] MiniMax 错误: {base_resp.get('status_msg')}")
            return self._mock_minimax_response()
        
        # 提取内容
        choices = data.get("choices")
        if not choices or not choices[0]:
            return self._mock_minimax_response()
            
        content = choices[0].get("message", {}).get("content", "")
        
        # 解析 JSON
        try:
            # 尝试提取 JSON
            start = content.find("{")
            end = content.rfind("}") + 1
            if start >= 0 and end > start:
                json_str = content[start:end]
                return json.loads(json_str)
        except json.JSONDecodeError as e:
            print(f"[Analyst] JSON 解析错误: {e}")
        
        return self._mock_minimax_response()
    
    def _mock_minimax_response(self) -> Dict:
        """模拟 MiniMax 响应（用于测试）"""
        import random
        
        # 随机生成一个"坍缩"或"非坍缩"的结果
        is_collapse = random.random() > 0.7
        
        if is_collapse:
            return {
                "meme_clusters": [
                    {"keyword": "to the moon", "weight": 0.40},
                    {"keyword": "diamond hands", "weight": 0.30},
                    {"keyword": "AI catalyst", "weight": 0.20},
                    {"keyword": "short squeeze", "weight": 0.10}
                ],
                "entropy_H": 1.2,
                "is_collapse": True,
                "sentiment_summary": "Bullish meme collapse"
            }
        else:
            return {
                "meme_clusters": [
                    {"keyword": "earnings", "weight": 0.15},
                    {"keyword": "dividend", "weight": 0.12},
                    {"keyword": "analysis", "weight": 0.10},
                    {"keyword": "opinion", "weight": 0.08},
                    {"keyword": "question", "weight": 0.08}
                ],
                "entropy_H": 3.2,
                "is_collapse": False,
                "sentiment_summary": "Mixed opinions, no consensus"
            }
    
    def get_social_discussions(self, ticker: str) -> str:
        """获取社交媒体讨论 - 极速版"""
        print(f"[Analyst] 获取 {ticker} 的社交讨论...")
        
        # 只搜 1 次，减少结果
        query = f"{ticker} stock reddit OR stocktwits"
        
        all_urls = []
        
        try:
            print(f"[Analyst] Exa 搜索: {query}")
            results = self.exa.search(
                query=query,
                num_results=5,  # 减少到 5 个
                category="social"
            )
            print(f"[Analyst] Exa 返回 {len(results) if results else 0} 结果")
        except Exception as e:
            print(f"[Analyst] Exa 搜索错误: {e}")
            return ""
        
        if isinstance(results, dict) and "error" in results:
            print(f"[Analyst] Exa 错误: {results.get('error')}")
            return ""
        
        for r in results:
            url = r.get("url", "")
            if url and url not in all_urls:
                # 过滤：只要是 reddit 或 stocktwits 就加入
                url_lower = url.lower()
                if 'reddit' in url_lower or 'stocktwits' in url_lower:
                    all_urls.append(url)
        
        print(f"[Analyst] 找到 {len(all_urls)} 个讨论链接")
        
        # 获取内容
        if all_urls:
            try:
                print(f"[Analyst] 获取内容中... (最多3个URL)")
                contents = self.exa.get_contents(all_urls[:3])  # 减少到 3 个
                print(f"[Analyst] 获取到 {len(contents)} 个页面内容")
            except Exception as e:
                print(f"[Analyst] 获取内容错误: {e}")
                return ""
            
            texts = []
            for c in contents:
                text = c.get("text", "")
                if text and len(text) > 50:  # 过滤太短的内容
                    # 清理文本
                    cleaned = self._clean_text(text)
                    if cleaned:
                        texts.append(cleaned)
            
            result = "\n".join(texts[:5])  # 限制到 5 条
            result = result[:3000]  # 限制到 3000 字符
            print(f"[Analyst] 获取到 {len(texts)} 条讨论，{len(result)} 字符")
            return result
        
        return ""
    
    def _clean_text(self, text: str) -> str:
        """清理文本"""
        import re
        # 移除 URLs
        text = re.sub(r'http\S+', '', text)
        # 移除多余空白
        text = re.sub(r'\s+', ' ', text)
        # 移除太短的行
        lines = [l.strip() for l in text.split('\n') if len(l.strip()) > 20]
        # 限制返回内容大小（1500 字符）
        result = '\n'.join(lines[:5])
        return result[:1500]
    
    def process_ticker(self, ticker: str) -> Dict:
        """
        处理单个 Ticker - v2.1 增强版
        
        包含：
        1. 语义蒸馏 (MiniMax)
        2. 熵值计算
        3. 动态历史对比 (Delta_H)
        4. 异常拦截 (Sarcasm/有效性检测)
        
        Returns:
            处理结果
        """
        print(f"[Analyst] 处理 {ticker}...")
        
        # Step 1: 获取社交讨论
        raw_texts = self.get_social_discussions(ticker)
        
        if not raw_texts:
            print(f"[Analyst] {ticker} 无讨论数据")
            return {"ticker": ticker, "status": "no_data"}
        
        # Step 2: 语义蒸馏 (MiniMax)
        prompt = self.load_prompt(ticker, raw_texts)
        result = self.call_minimax(prompt)
        
        if not result:
            return {"ticker": ticker, "status": "api_error"}
        
        # Step 3: 提取熵值
        meme_clusters = result.get("meme_clusters", [])
        h_current = calculate_weighted_entropy(meme_clusters)
        
        # Step 4: 动态历史对比 - 关键！
        entropy_data = read_entropy(ticker)
        
        if entropy_data:
            history = entropy_data.get("history", [])
            if history:
                h_previous = history[-1]["H"]
            else:
                h_previous = h_current
        else:
            h_previous = h_current
        
        # 计算 Delta_H
        delta_h = h_current - h_previous if h_previous else 0
        
        # Step 5: 相变检测（根据模式选择阈值）
        if self.mode == "momentum":
            # 做多模式：熵值上升 = 动量
            phase_result = detect_phase_change(h_current, h_previous, threshold=1.5, mode="momentum")
        else:
            # 做空模式：熵值下降 = 坍缩
            phase_result = detect_phase_change(h_current, h_previous, threshold=-1.5, mode="collapse")
        
        # Step 6: 异常拦截检查
        sarcasm_score = result.get("sarcasm_score", 0)
        signal_validity = result.get("signal_validity", "VALID")
        
        # 拦截条件
        is_blocked = False
        block_reason = ""
        
        if sarcasm_score > 0.7:
            is_blocked = True
            block_reason = "sarcasm_high"
        elif signal_validity == "INVALID_SIGNAL":
            is_blocked = True
            block_reason = "invalid_signal"
        elif signal_validity == "NOISY":
            is_blocked = True
            block_reason = "too_noisy"
        
        # Step 7: 写入历史（只在有有效数据时写入，保留历史对比）
        if h_current > 0:
            write_entropy(ticker, h_current)
        else:
            print(f"[Analyst] 警告: {ticker} 无有效熵值，不更新历史")
        
        # Step 8: 判定结果（根据模式）
        if self.mode == "momentum":
            is_momentum = phase_result.get("is_momentum", False) and not is_blocked
            is_collapse = False
            signal_type = "动量" if is_momentum else "无信号"
        else:
            is_collapse = phase_result.get("is_collapse", False) and not is_blocked
            is_momentum = False
            signal_type = "坍缩" if is_collapse else "无信号"
        
        print(f"[Analyst] {ticker}: H={h_current:.2f}, ΔH={delta_h:.2f}, {signal_type}, 拦截={is_blocked}")
        if is_blocked:
            print(f"[Analyst] 拦截原因: {block_reason}")
        
        return {
            "ticker": ticker,
            "H_current": h_current,
            "H_previous": h_previous,
            "delta_H": delta_h,
            "is_collapse": is_collapse,
            "is_momentum": is_momentum,
            "mode": self.mode,
            "is_blocked": is_blocked,
            "block_reason": block_reason,
            "sarcasm_score": sarcasm_score,
            "signal_validity": signal_validity,
            "meme_clusters": meme_clusters,
            "sentiment_summary": result.get("sentiment_summary", "")
        }
    
    def run(self, max_tickers: int = 5) -> Dict:
        """
        执行 Analyst 任务 - v2.1 增强版 (支持做多/做空模式)
        
        Returns:
            分析结果
        """
        print(f"[Analyst] 启动分析 (v2.1) - 模式: {self.mode}")
        
        # Step 1: 读取候选池
        candidates = read_candidates()
        
        if not candidates:
            print("[Analyst] 无候选数据")
            return {"status": "no_candidates"}
        
        # Step 2: 处理每个候选
        collapse_candidates = []
        momentum_candidates = []
        blocked_candidates = []
        
        for candidate in candidates[:max_tickers]:
            ticker = candidate.get("ticker")
            if not ticker:
                continue
            
            result = self.process_ticker(ticker)
            
            if result.get("is_collapse"):
                collapse_candidates.append({
                    "ticker": ticker,
                    "H_current": result.get("H_current"),
                    "delta_H": result.get("delta_H"),
                    "confidence": abs(result.get("delta_H", 0)) / 1.5,
                    "sentiment": result.get("sentiment_summary", "")
                })
            elif result.get("is_momentum"):
                momentum_candidates.append({
                    "ticker": ticker,
                    "H_current": result.get("H_current"),
                    "delta_H": result.get("delta_H"),
                    "confidence": result.get("delta_H", 0) / 1.5,
                    "sentiment": result.get("sentiment_summary", "")
                })
            elif result.get("is_blocked"):
                blocked_candidates.append({
                    "ticker": ticker,
                    "reason": result.get("block_reason"),
                    "sarcasm_score": result.get("sarcasm_score", 0)
                })
            
            # 避免过于频繁调用
            time.sleep(0.5)
        
        # Step 3: 写入候选列表（根据模式）
        if self.mode == "momentum":
            if momentum_candidates:
                from core.memory_manager import write_momentum_candidates
                write_momentum_candidates(momentum_candidates)
                print(f"[Analyst] 发现 {len(momentum_candidates)} 个动量候选")
            else:
                print("[Analyst] 未发现动量候选")
        else:
            if collapse_candidates:
                write_collapse_candidates(collapse_candidates)
                print(f"[Analyst] 发现 {len(collapse_candidates)} 个坍缩候选")
            else:
                print("[Analyst] 未发现坍缩候选")
        
        # Step 4: 输出被拦截的候选
        if blocked_candidates:
            print(f"[Analyst] 拦截了 {len(blocked_candidates)} 个无效信号:")
            for b in blocked_candidates:
                print(f"   - {b['ticker']}: {b['reason']}")
        
        return {
            "timestamp": datetime.now().isoformat(),
            "mode": self.mode,
            "processed": len(candidates[:max_tickers]),
            "collapse_count": len(collapse_candidates),
            "momentum_count": len(momentum_candidates),
            "blocked_count": len(blocked_candidates),
            "collapse_candidates": collapse_candidates,
            "momentum_candidates": momentum_candidates,
            "blocked_candidates": blocked_candidates
        }


def main():
    """CLI 入口"""
    import argparse
    parser = argparse.ArgumentParser(description="Predator-I Analyst")
    parser.add_argument("--mode", "-m", choices=["collapse", "momentum"], default="collapse",
                        help="分析模式: collapse=做空, momentum=做多")
    parser.add_argument("max_tickers", nargs="?", type=int, default=5, help="最大分析候选数")
    args = parser.parse_args()
    
    agent = AnalystAgent(mode=args.mode)
    result = agent.run(max_tickers=args.max_tickers)
    
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
