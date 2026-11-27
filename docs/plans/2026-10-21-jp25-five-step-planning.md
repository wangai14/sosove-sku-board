# JP25 五步策划：先出分析、卖点表、叙事，再逐页写提示词

日期：2026-10-21
模块：`sku_board/jp25_workbench.py`、`sku_board/jp25_continuous.py`、`sku_board/backend.py`、`sku_board/static/jp25-workbench.js`

## 问题

用户给的是一份五步设计模板：产品视觉分析 → 卖点扩展表 → 轮播叙事规划 → 逐张方案 → 视觉连贯性。之前的实现只把**结论性要求**写成了字段和门槛，导演是直接写每页画面，**那五步的推理过程没有跑**。结果是：

- 卖点扩展表不存在，场景化表达和视觉隐喻散落在字段里，无法核对
- 叙事规划只有角色序列，没有故事线与情绪节奏
- 统一色板只在导演对话里锁定，**没写进每页提示词**

## 改法：在页面授权之前加一轮策划

`author()` 的调用顺序变成：

```
策划摘要（视觉分析 + 卖点扩展表 + 叙事规划 + 色板）
  → 整套画面安排 pageDirections（每页构图类型）
    → 逐页提示词（每批 3 页）
```

### 1. `jp25_workbench.normalize_brief()`

把五步中的前三步收成一个结构化产物：

```json
{"visualAnalysis": "100-150字",
 "visualDetails": ["至少5条可转文案的视觉细节"],
 "sellingPoints": [{"source","scene","metaphor","pages","role"}],
 "narrative": "200-300字故事线与情绪曲线",
 "palette": {"primary","secondary","accent"},
 "typeRules": "字体层级规则"}
```

校验规则：视觉分析不能为空、视觉细节至少 3 条（目标 5 条）、每个卖点行必须同时有 `source`/`scene`/`metaphor`、页码必须落在本套范围内。

### 2. `brief_report()`

对策划摘要本身设门槛：细节数 ≥5、每个卖点都已分配页码、有叙事、色板三档齐全。未分配的卖点会被列出来。

### 3. `brief_prompt_block()`

把**这一页**对应的那部分写进生图提示词：

```
[JP25 CREATIVE BRIEF — page 6]
Confirmed product visual facts: ... | ... | ...
Expanded selling point for this page — source: ...; scene: ...; visual metaphor: ....
Shared palette for the whole suite: primary ..., secondary ..., accent ....
```

每页只带自己那一行卖点，色板整套共享，上限 700 字符。

### 4. `_ensure_creative_brief()`

在页面授权前用一个只返回策划摘要的小回合拿到它，最多 2 次尝试。**拿不到不阻断出图**，只把 `creativeBriefStatus` 记为 `missing`，页面照常授权——避免又一次因为一个格式问题卡死整套。

已经完成的套图不再重复策划：`missing` 为空时直接跳过这一轮。

### 5. 注入页面提示词

`compile_prompt()` 的拼接顺序变成：

```
导演画面描述 → 策划依据（brief block）→ 页面契约 → 参考/构造/人物约束 → 日文与人物质量 → 渲染声明
```

### 6. 面板可见

`director.creativeBrief` + `director.creativeBriefReport` 随方案返回，工作台新增「策划依据」折叠区，直接展示视觉分析、细节清单、卖点扩展表（原始卖点 / 场景化表达 / 视觉隐喻 / 分配图片 / 角色）、叙事、色板与门槛结果。

`jp25CreativeBrief` 存在第 1 页（套级产物），`jp25CreativeDirection` 存在每页（该页切片），都进了方案归一化白名单，保存重载后仍在。

## 代价

- 每套方案多一次小调用（策划摘要），约 2-3k 输出 token
- 页面提示词多约 400-700 字符
- 历史方案要重新做方案才会带上策划摘要

## 验证

- `test_jp25_carousel_contract.py` 新增 8 项：摘要校验、页码过滤、缺场景/隐喻拒绝、未分配卖点报告、单页切片只带本页卖点、空摘要返回空
- `test_jp25_continuous_director.py` 新增 2 项：策划摘要在页面之前被请求并写进每页提示词；摘要缺失不阻断页面授权
- jp25 子集 263 项通过（1 跳过）；全量 `sku_board/tests` 失败清单与改动前一致
- 实测第 1 页最终提示词已包含 `[JP25 CREATIVE BRIEF — page 1]` 段，含视觉事实、场景化卖点与色板
