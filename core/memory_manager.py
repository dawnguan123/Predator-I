#!/usr/bin/env python3
"""
Predator-I 状态管理模块
管理 OpenClaw Memory 中的状态读写
"""

import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path


# 状态存储路径
STATE_DIR = Path(os.path.expanduser("~/.openclaw/predator-i/state"))
STATE_DIR.mkdir(parents=True, exist_ok=True)


def _get_state_path(key: str) -> Path:
    """获取状态文件路径"""
    return STATE_DIR / f"{key}.json"


def _read_state(key: str) -> Optional[Dict]:
    """读取状态"""
    path = _get_state_path(key)
    if path.exists():
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except:
            return None
    return None


def _write_state(key: str, data: Dict, ttl_hours: int = 24) -> None:
    """写入状态"""
    path = _get_state_path(key)
    data_with_meta = {
        "data": data,
        "updated_at": datetime.now().isoformat(),
        "ttl_hours": ttl_hours,
        "expires_at": (datetime.now() + timedelta(hours=ttl_hours)).isoformat()
    }
    with open(path, 'w') as f:
        json.dump(data_with_meta, f, indent=2)


def _is_expired(state: Dict) -> bool:
    """检查是否过期"""
    if not state:
        return True
    expires_at = state.get("expires_at")
    if not expires_at:
        return False
    return datetime.now() > datetime.fromisoformat(expires_at)


# ============ Sentry 候选池 ============

def write_candidates(candidates: List[Dict], ttl_hours: int = 2) -> None:
    """
    写入候选池
    
    Args:
        candidates: [{"ticker": "NVDA", "acceleration": 2.3, "sources": 5}, ...]
        ttl_hours: 有效期（小时）
    """
    data = {
        "timestamp": datetime.now().isoformat(),
        "candidates": candidates
    }
    _write_state("sentry_candidates", data, ttl_hours)


def read_candidates() -> Optional[List[Dict]]:
    """读取候选池"""
    state = _read_state("sentry_candidates")
    if state and not _is_expired(state):
        return state.get("data", {}).get("candidates", [])
    return None


# ============ 熵值历史 ============

def write_entropy(ticker: str, h_current: float, max_history: int = 3) -> Dict:
    """
    写入熵值历史
    
    Args:
        ticker: 股票代码
        h_current: 当前熵值
        max_history: 最大历史记录数
        
    Returns:
        完整的熵值历史
    """
    key = f"entropy_{ticker}"
    state = _read_state(key)
    
    history = []
    if state and not _is_expired(state):
        history = state.get("data", {}).get("history", [])
    
    # 添加新记录
    history.append({
        "timestamp": datetime.now().isoformat(),
        "H": h_current
    })
    
    # 保留最近 max_history 条
    history = history[-max_history:]
    
    # 计算 delta
    delta = None
    if len(history) >= 2:
        delta = history[-1]["H"] - history[-2]["H"]
    
    data = {
        "ticker": ticker,
        "history": history,
        "delta": delta,
        "H_current": h_current
    }
    
    _write_state(key, data, ttl_hours=24)
    return data


def read_entropy(ticker: str) -> Optional[Dict]:
    """读取熵值历史"""
    key = f"entropy_{ticker}"
    state = _read_state(key)
    if state and not _is_expired(state):
        return state.get("data", {})
    return None


# ============ 坍缩候选 ============

def write_collapse_candidates(collapse_list: List[Dict], ttl_hours: int = 1) -> None:
    """写入坍缩候选列表"""
    data = {
        "timestamp": datetime.now().isoformat(),
        "candidates": collapse_list
    }
    _write_state("collapse_candidates", data, ttl_hours)


def read_collapse_candidates() -> Optional[List[Dict]]:
    """读取坍缩候选列表"""
    state = _read_state("collapse_candidates")
    if state and not _is_expired(state):
        return state.get("data", {}).get("candidates", [])
    return None


def write_momentum_candidates(momentum_list: List[Dict], ttl_hours: int = 1) -> None:
    """写入动量候选列表（做多模式）"""
    data = {
        "timestamp": datetime.now().isoformat(),
        "candidates": momentum_list
    }
    _write_state("momentum_candidates", data, ttl_hours)


def read_momentum_candidates() -> Optional[List[Dict]]:
    """读取动量候选列表"""
    state = _read_state("momentum_candidates")
    if state and not _is_expired(state):
        return state.get("data", {}).get("candidates", [])
    return None


# ============ 用户持仓 ============

def write_portfolio(positions: List[Dict]) -> None:
    """写入用户持仓"""
    data = {
        "timestamp": datetime.now().isoformat(),
        "positions": positions
    }
    _write_state("portfolio", data, ttl_hours=24 * 365)  # 长期有效


def read_portfolio() -> Optional[List[Dict]]:
    """读取用户持仓"""
    state = _read_state("portfolio")
    if state:
        return state.get("data", {}).get("positions", [])
    return []


def add_position(ticker: str, quantity: float, entry_price: float, notes: str = "") -> None:
    """添加持仓"""
    positions = read_portfolio() or []
    
    # 检查是否已存在
    for p in positions:
        if p.get("ticker") == ticker:
            p["quantity"] = p.get("quantity", 0) + quantity
            p["entry_price"] = entry_price  # 更新最新价格
            p["updated_at"] = datetime.now().isoformat()
            break
    else:
        positions.append({
            "ticker": ticker,
            "quantity": quantity,
            "entry_price": entry_price,
            "notes": notes,
            "added_at": datetime.now().isoformat()
        })
    
    write_portfolio(positions)
    print(f"[Portfolio] 已添加持仓: {ticker} x {quantity} @ ${entry_price}")


def remove_position(ticker: str) -> None:
    """移除持仓"""
    positions = read_portfolio() or []
    positions = [p for p in positions if p.get("ticker") != ticker]
    write_portfolio(positions)
    print(f"[Portfolio] 已移除持仓: {ticker}")


# ============ 告警 ============

def write_alert(alert: Dict) -> None:
    """写入告警"""
    alerts = read_alerts()
    alerts.append(alert)
    
    # 保留最近 100 条
    alerts = alerts[-100:]
    
    _write_state("alerts", {"alerts": alerts}, ttl_hours=24 * 30)  # 30天


def read_alerts(limit: int = 10) -> List[Dict]:
    """读取告警列表"""
    state = _read_state("alerts")
    if state:
        alerts = state.get("data", {}).get("alerts", [])
        return alerts[-limit:]
    return []


# ============ 能量耗尽标记 ============

def write_exhaustion(ticker: str, is_exhausted: bool) -> None:
    """写入能量耗尽标记"""
    key = f"exhaustion_{ticker}"
    _write_state(key, {"ticker": ticker, "is_exhausted": is_exhausted}, ttl_hours=6)


def read_exhaustion(ticker: str) -> Optional[bool]:
    """读取能量耗尽标记"""
    key = f"exhaustion_{ticker}"
    state = _read_state(key)
    if state and not _is_expired(state):
        return state.get("data", {}).get("is_exhausted")
    return None


# ============ 工具函数 ============

def get_all_tickers() -> List[str]:
    """获取所有已跟踪的股票代码"""
    tickers = set()
    for f in STATE_DIR.glob("entropy_*.json"):
        ticker = f.stem.replace("entropy_", "")
        tickers.add(ticker)
    return list(tickers)


def cleanup_expired() -> int:
    """清理过期状态文件"""
    count = 0
    for f in STATE_DIR.glob("*.json"):
        try:
            with open(f, 'r') as fp:
                data = json.load(fp)
            if _is_expired(data):
                f.unlink()
                count += 1
        except:
            pass
    return count


# CLI 接口
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: memory_manager.py <command> [args]")
        print("Commands:")
        print("  write_candidates <json>")
        print("  read_candidates")
        print("  write_entropy <ticker> <H>")
        print("  read_entropy <ticker>")
        print("  write_collapse <json>")
        print("  read_collapse")
        print("  read_alerts")
        print("  get_all_tickers")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "write_candidates":
        candidates = json.loads(sys.argv[2])
        write_candidates(candidates)
        print("OK")
        
    elif cmd == "read_candidates":
        print(json.dumps(read_candidates()))
        
    elif cmd == "write_entropy":
        ticker = sys.argv[2]
        h = float(sys.argv[3])
        result = write_entropy(ticker, h)
        print(json.dumps(result))
        
    elif cmd == "read_entropy":
        ticker = sys.argv[2]
        print(json.dumps(read_entropy(ticker)))
        
    elif cmd == "write_collapse":
        collapse_list = json.loads(sys.argv[2])
        write_collapse_candidates(collapse_list)
        print("OK")
        
    elif cmd == "read_collapse":
        print(json.dumps(read_collapse_candidates()))
        
    elif cmd == "read_alerts":
        print(json.dumps(read_alerts()))
        
    elif cmd == "get_all_tickers":
        print(json.dumps(get_all_tickers()))
