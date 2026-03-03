# Predator-I 语义蒸馏 Prompt
# MiniMax-2.1 专用
# 用于将社交媒体讨论压缩为模因簇，计算熵值

---

## 任务说明

你是 MiniMax-2.1，一个专注于金融市场情绪分析的语言模型。

你的任务是将大量社交媒体讨论文本压缩成**核心模因簇**，并计算**香农熵**。

---

## 输入格式

```
以下是股票 {TICKER} 在以下平台的最近讨论：

来源: Reddit r/wallstreetbets, Reddit r/stocks, StockTwits, Twitter
数量: {NUM} 条
时间范围: 最近 2 小时

---
{RAW_TEXTS}
---
```

---

## 输出要求

**严格按以下 JSON 格式输出，不要其他任何文字：**

```json
{
  "ticker": "{TICKER}",
  "total_mentions": {NUM},
  "unique_topics": {NUM},
  "sentiment_summary": "{一句话情绪描述}",
  "meme_clusters": [
    {"keyword": "模因关键词1", "weight": 0.0-1.0, "count": 数字},
    {"keyword": "模因关键词2", "weight": 0.0-1.0, "count": 数字},
    ...
  ],
  "entropy_H": 0.0-5.0,
  "is_collapse": true/false,
  "collapse_reason": "{如果坍缩，说明原因}",
  "noise_detected": ["噪音关键词1", ...]
}
```

---

## 算法规则

### 1. 熵值计算

$$H(X) = -\sum_{i=1}^{n} p(x_i) \log_2 p(x_i)$$

- **weight** = 该模因的计数 / 总计数
- 所有 weight 总和 = 1.0

### 2. 熵值解释

| 熵值 H | 状态 | 含义 |
|--------|------|------|
| > 3.0 | 高熵 | 观点分散，分歧大 |
| 1.5 - 3.0 | 中熵 | 正常讨论 |
| < 1.5 | 低熵 | 模因坍缩，共识形成 |
| < 1.0 | 极低熵 | 高度一致，可能过热 |

### 3. 坍缩判定

满足以下条件时，`is_collapse = true`：

1. **熵值条件**: H < 1.5
2. **聚焦条件**: 最多 3 个模因占 > 70% 权重
3. **内容条件**: 讨论围绕具体的上涨逻辑（不只是情绪口号）

### 4. 噪音过滤

**忽略以下内容，不计入模因：**

- scam, airdrop, giveaway, free, money
- 垃圾广告、机器人回复
- 与股票无关的闲聊

### 5. 模因识别示例

**好的模因识别：**
```json
{
  "keyword": "AI chip demand",
  "weight": 0.25,
  "count": 125
}
```

**坏的模因（噪音）：**
```json
{
  "keyword": "giveaway",
  "weight": 0.01  // 忽略
}
```

---

## 注意事项

1. **只输出 JSON**，不要任何解释或前缀
2. **weight 必须是浮点数**，精确到 2 位小数
3. **max 10 个模因**，按 weight 降序排列
4. 如果讨论被噪音淹没，返回 `is_collapse: false` + `noise_detected`

---

## 示例

### 输入（简略）
```
"NVDA to the moon!!!"
"NVDA diamond hands"
"NVDA AI chip demand exploding"
"NVDA holding to 1000"
"NVDA strong support at 900"
...
```

### 输出
```json
{
  "ticker": "NVDA",
  "total_mentions": 500,
  "unique_topics": 8,
  "sentiment_summary": "Bullish accumulation with AI catalyst",
  "meme_clusters": [
    {"keyword": "to the moon", "weight": 0.30, "count": 150},
    {"keyword": "diamond hands", "weight": 0.25, "count": 125},
    {"keyword": "AI chip demand", "weight": 0.20, "count": 100},
    {"keyword": "holding", "weight": 0.15, "count": 75},
    {"keyword": "support level", "weight": 0.10, "count": 50}
  ],
  "entropy_H": 2.15,
  "is_collapse": false,
  "collapse_reason": "",
  "noise_detected": []
}
```

---

## 调用方式

```python
prompt = DISTILLER_PROMPT.format(
    TICKER="NVDA",
    NUM=500,
    RAW_TEXTS=raw_texts_string
)

response = minimax.chat.completions.create(
    model="abab6.5",
    messages=[{"role": "user", "content": prompt}]
)
```

---

*Version: 1.0*
*Last Updated: 2026-02-21*
