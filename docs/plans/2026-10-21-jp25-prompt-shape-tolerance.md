# JP25 提示词形态容错

日期：2026-10-21
模块：`sku_board/jp25_continuous.py`

## 报错现象

```
AI 策划尚未完成：线上七层Prompt 0/25 页；
[{"pages":[1,2,3],"details":[
  {"page":1,"error":"完整生图提示词须以Create开头，且不超过10000字符"},
  {"page":2,"error":"..."},{"page":3,"error":"..."},
  {"missingPages":[1,2,3],"instruction":"Repair these missing/invalid records only..."}]}]
```

画面安排已经通过（上一轮修的就是它），这次卡在逐页提示词的**格式校验**。

## 根因

`jp25_continuous.validate()` 原来是一条复合判断：

```python
if not isinstance(prompt, str) or not prompt.strip().startswith('Create ') or len(prompt) > 10000:
    raise ValueError('完整生图提示词须以Create开头，且不超过10000字符')
```

三种完全不同的情况被压成同一句话，而且**任何一种都直接废掉整页**：

1. `imagePrompt` 不是文本（模型换了键名，比如 `prompt`，或返回了对象）
2. 文本不以 `Create ` 开头（模型直接写画面描述，或包了代码块/引号）
3. 文本超过 10000 字符

导演节点的实际返回没有落盘，无法直接看到是哪一种；但三种都属于「包装不对」，而不是「内容不可用」。用包装问题废掉一页成品描述，是过度严格。

## 修复

### 1. `normalized_prompt()`：先还原，再判断

- 依次尝试 `imagePrompt` / `image_prompt` / `prompt` / `modelPrompt`
- 数组按行拼接；对象取 `text` / `content` / `prompt` / `imagePrompt` 中的文本
- 去掉 ` ``` ` 代码围栏和整体包裹的引号
- 如果整个字段其实是一段 JSON（网关把整条记录塞进了提示词字段），解析后取内层 `imagePrompt`
- 缺少 `Create ` 前缀时补上（保留原文，不改写内容）

### 2. `_fit_prompt()`：超长只在安全处截断

超过 10000 字符时，按 `\n\n` / `。` / `. ` / `\n` 从后往前找断句点，且**截断后的文本必须仍包含全部已批准的日文标题与标签**。找不到安全断点就保留原文，交给下一步报明确的长度错误。

### 3. 错误信息分情况

- 缺提示词：`缺少完整生图提示词：imagePrompt 必须是非空文本，实际为 dict；请把成品画面写进 imagePrompt…`
- 超长且无法安全截断：`完整生图提示词 12,345 字符，超过 10000 上限且无法在不丢日文原文的前提下截断；请压缩画面描述后重试`

这样下一次失败时，错误本身就能指出是「类型不对」还是「太长」。

### 4. 归一化结果写回

`validate()` 把归一化后的文本写回 `visual['imagePrompt']`，因此 `apply()` 存储的记录、`compile_prompt()` 的拼接、前端 `prompt.startsWith("Create ")` 的检查看到的都是同一份规范文本。

## 没有放松的部分

- 日文标题/标签必须逐字出现在提示词里，否则仍然报缺字
- 内部策划标题（`ターゲットの悩み` 等）仍然拒绝
- 用户逐字指定的标题仍然必须原样保留
- 超过 10000 字符且无法安全截断时仍然拒绝，不会静默截断掉关键文案

## 验证

`test_jp25_continuous_director.py` 新增 8 项：

- 无 `Create ` 前缀 → 接受并归一化
- 键名换成 `prompt` → 找回
- 提示词被包在对象里 → 找回
- 回复带代码围栏 → 拆掉
- 整个字段是一段 JSON → 解析出内层提示词
- 缺提示词 → 错误里说明实际类型
- 超长 → 在断句处截断且保留日文原文
- 超长且无法安全截断 → 明确拒绝并给出实际长度

jp25 子集 252 项通过（1 跳过）；全量 `sku_board/tests` 失败清单与改动前一致，无新增。
