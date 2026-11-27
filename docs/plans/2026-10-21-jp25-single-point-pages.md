# JP25 一页一点、禁止重复页

日期：2026-10-21
模块：`sku_board/jp25_workbench.py`、`sku_board/jp25_continuous.py`、`sku_board/static/jp25-workbench.js`

## 问题

用户看到页面列表里出现 `核心卖点图 2（副本）`、`局部结构解析图（副本）（副本）`、`场景穿搭图 3（副本）` 这类条目，以及 `面料展示图 / 面料展示图1 / 面料展示图2` 这种只差序号的页。

说明两件事都没被约束：

1. **一页可能塞多个卖点**（`速乾・軽量・防臭` 这种堆叠写法），画面里同时讲几件事
2. **两页可能职责重复**（同标题、同卖点、同证据），只是换了个序号或直接是副本

之前的验收只统计「卖点覆盖 ≥5 个编号」，重复页反而能蒙混过去。

## 改法

### 1. 单点判定

`jp25_workbench` 新增：

- `_point_key()`：去掉空格、标点、括号后归一化，用于比较两个卖点是不是同一个
- `_looks_multi_point()`：按 `・、,，+＋&＆/／|｜；;` 切分，若有两段以上各 ≥2 字，判定为「一页塞多点」

### 2. 报告新增两道门槛

`carousel_report()` 增加：

| 门槛 | 判定 |
| --- | --- |
| `一页一点` | 每张带文字的页都必须有且只有一个 `coreSellingPoint`，且不是堆叠写法 |
| `无重复页` | 没有两页共用「同一卖点 + 同一证据」，也没有重复标题 |

返回值新增 `missingPointPages`、`multiPointPages`、`duplicatePagePairs`，面板能直接列出是哪几页。

注意：**同一个卖点配不同证据是允许的**。第 11 页「通気性 / 背中のメッシュ拡大」和第 12 页「通気性 / 脇の縫い目と通気孔」不算重复——这正是一页一点下拆分卖点的正确做法。

### 3. 策划摘要也查一页一点

`brief_report()` 新增 `onePointPerPage`：卖点扩展表里同一个页码出现在两行以上就报错，并返回 `sharedPages`。

策划请求的指令同步改成「一个页码只能出现在一行；若一个卖点需要多页，拆成真正不同的证据角度，各自成行」。

### 4. 提示词层面写死

- 契约块把「One point this page owns」改为「The single selling point this page owns… Do not add a second claim, and do not repeat another page's point or composition」
- 导演系统提示词增加：一页一个卖点、禁止两页同标题同证据、禁止副本页；一个卖点跨多页时必须换证据角度、换裁切、换构图
- 策划阶段 `planning_brief` 增加 `pageDistinctness` 注记，让规划器在生成页面列表时就不产出重复页

## 验证

`test_jp25_carousel_contract.py` 新增 6 项：

- 缺核心卖点 → `missingPointPages` 命中
- `速乾・軽量・防臭` → `multiPointPages` 命中
- 同卖点同证据两页 → `duplicatePagePairs` = `[[3, 7]]`
- 重复标题 → 判重复
- 同卖点不同证据 → 放行
- 卖点表把同一页分给两个卖点 → `sharedPages` 命中

jp25 子集 269 项通过（1 跳过）；前端契约脚本通过；全量 `sku_board/tests` 失败清单与改动前一致。

## 已知边界

- 「重复」按归一化后的字符串判断，模型换个说法描述同一件事不会被识别
- 标题重复只在有 `title`/`focusTitle`/`headline` 时检查
- 门槛是提示不是拦截，仍可带着问题出图
