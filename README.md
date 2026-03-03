# Predator-I (掠食者一号)

基于语言熵减（Linguistic Entropy）的美股情绪发现系统

## 两种模式

### 1. 坍缩模式 (Collapse) - 做空
- **原理**: ΔH < -1.5 → 热度骤降 → 做空信号
- **用途**: 抓 meme 股崩盘

### 2. 追涨模式 (Momentum) - 做多 ⚡️
- **原理**: ΔH > +1.5 → 热度上升 + 共识增强 → 做多信号
- **用途**: 追涨强势股
- **状态**: 当前默认模式

## 核心概念

| 指标 | 说明 |
|------|------|
| **H (熵值)** | 社交媒体讨论的共识程度，0-5 之间 |
| **ΔH** | 熵值变化，>0 热度上升，<0 热度下降 |
| **MOMENTUM_RALLY** | 动量飙升信号，建议买入 |
| **PORTFOLIO_SELL** | 持仓热度下降，建议卖出 |

## 架构

```
Sentry (哨兵)     → Exa 搜索 Reddit/Stocktwits 热点股票
     ↓
Analyst (分析师)  → MiniMax 语义蒸馏 + 熵计算 + 拦截噪音
     ↓
Verifier (校验员) → Polygon 行情验证 + 持仓检查 + 告警
```

## 快速开始

```bash
cd ~/.openclaw/predator-i

# 1. Sentry 扫描热门股票
python3 sentry/sentry_agent.py 10

# 2. Analyst 分析 (支持两种模式)
python3 analyst/analyst_agent.py --mode momentum 3    # 做多
python3 analyst/analyst_agent.py --mode collapse 3    # 做空

# 3. Verifier 验证
python3 verifier/verifier_agent.py --mode momentum    # 做多
python3 verifier/verifier_agent.py --mode collapse    # 做空
```

## 持仓管理

### 添加持仓
```python
from core.memory_manager import add_position
add_position('WULF', 382, 15.32, 'Momentum rally')
```

### 查看持仓
```python
from core.memory_manager import read_portfolio
print(read_portfolio())
```

### 移除持仓
```python
from core.memory_manager import remove_position
remove_position('WULF')
```

## 告警规则

### 做多模式 (Momentum)
| 条件 | 信号 |
|------|------|
| ΔH > +1.0 | BUY_SIGNAL |
| ΔH < -1.0 (持仓) | SELL 信号 |
| -1.0 < ΔH < +1.0 | 持有观察 |

### 做空模式 (Collapse)
| 条件 | 信号 |
|------|------|
| ΔH < -1.5 且 H < 1.5 | WATCH_LIST |

## API Keys

需要以下环境变量或代码中配置:

| API | 用途 | 状态 |
|-----|------|------|
| Exa | 搜索社交媒体 | ✅ 已配置 |
| MiniMax | 语义分析 | ✅ 已配置 |
| Polygon | 行情数据 | ✅ 已配置 |

## Cron 定时任务

每 2 小时运行一次:
- 17:00, 19:00, 21:00, 23:00 (美股时段)
- 01:00, 03:00, 05:00, 07:00 (亚洲早晨)

## 状态文件

```
~/.openclaw/predator-i/state/
├── entropy_{TICKER}.json   # 熵值历史
├── sentry_candidates.json # 候选池
├── momentum_candidates.json # 动量候选
├── collapse_candidates.json # 坍缩候选
└── portfolio.json          # 用户持仓
```

## 版本

- v1.0: 基础架构
- v2.0: 优化搜索 + Sarcasm 检测
- v3.0: 多维度搜索 + 能量检测优化
- v4.0: **追涨模式 + 持仓追踪 + Polygon 真实数据**
