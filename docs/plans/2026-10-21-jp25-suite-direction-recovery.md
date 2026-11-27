# JP25 整套画面安排缺页的修复

日期：2026-10-21
模块：`sku_board/jp25_suite_direction.py`、`sku_board/jp25_continuous.py`

## 报错现象

面板提示：

```
AI 策划尚未完成：线上七层Prompt 0/25 页；
[{"pages":[1,2,3],"details":[{"missingPages":[1,2,3],
  "error":"整套画面安排缺页，需覆盖全部输入页码"}]}]
```

0/25 页、第一批 1–3 页全灭、错误指向「整套画面安排缺页」。

## 根因

`jp25_suite_direction.normalize()` 要求 `pageDirections` **覆盖全部 25 页**，否则抛错。而调用顺序是：

1. `author()` 第一次请求，要求导演在**同一条回复**里既给出 25 条 `pageDirections`，又给出第 1–3 页的完整 `imagePrompt`。
2. 导演节点输出上限 `_maxOutputTokens = 11000`。25 条 composition（每条最多 900 字符）加 3 份完整提示词，很容易被截断。
3. 回复被截断 → `pageDirections` 不全 → `normalize()` 抛 `整套画面安排缺页` → 这个 ValueError 落进 `feedback`，第一批 3 页全部判失败。
4. `if pending: break` 直接终止整套策划，`ready = 0`。
5. 点「继续策划」仍然走同一条路：先要地图、地图再被截断 → 死循环。

触发时机的说明：本次把 `carouselContractVersion` 加进了上下文指纹，旧草稿失效并强制重新策划，所以这个原本潜伏的输出预算问题被暴露出来。单页记录新增 `subtitle`、`sellingPointModules`、`promotionBadge` 后，首批回复更长，截断概率进一步上升。

## 修复

### 1. 地图单独一轮，且可以补

新增 `_ensure_suite_directions()`：在任何页面开始授权之前，先用一个**只返回地图**的小回合把 25 条画面安排拿全。

- 请求体 `suiteDirectionOnly: true`，明确 `No imagePrompt, no approvedCopy, no pages array`
- 只带页码、角色、页面用途、来源编号、原始标题、文字策略，输出量约为原来的 1/5
- 最多 3 轮，每轮只请求**仍缺失**的页码
- 指令里要求 composition 控制在一两句话、240 字符以内，避免再次撑爆

### 2. 部分地图不再整份丢弃

`normalize(..., allow_partial=True)` 跳过无效条目并保留有效条目，返回已覆盖的页；`missing_pages()` 给出还差哪些页。补全后的地图仍然要通过**严格**校验才算锁定，「地图不全 ⇒ 不出 ready」的门禁语义不变。

### 3. 地图拿不全时不再浪费页面授权

地图仍缺页时，`author()` 在开始逐页授权前就返回，并把缺失页码写进错误：

```
整套画面安排仍缺 3 页：2,3,4。已完成的部分已保留；再次继续策划只补这些页，不会重新分析商品或恢复远端图片。
```

点「继续策划」只会重跑这个小回合（约 2.5k 输出 token），不会重复烧完整提示词。

### 4. 兼容旧路径

如果某次页面批次仍然顺手返回了 `pageDirections`，用 partial 合并而不是报错丢弃。

## 代价

- 每次策划多一次小调用（地图回合）
- 地图已锁定时不会重复调用（`missing_pages` 为空即返回）

## 验证

- `test_jp25_suite_direction.py`：8 项通过，新增
  - `test_a_truncated_map_is_completed_by_a_map_only_turn`：首轮只回 1 页时，第二轮只请求 `[2,3]` 并补全
  - `test_an_unfinishable_map_stops_before_spending_page_authoring`：地图永远补不齐时不发起任何页面授权
  - `test_same_author_declares_whole_suite_before_following_batches_and_frees_extension_copy`：改为断言新流程（1 次地图回合 + 3 次页面回合）
- jp25 子集：245 项通过，1 跳过
- 全量 `sku_board/tests`：失败清单与改动前逐行一致，无新增
