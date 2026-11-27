# JP25 全页轮播规范落地

日期：2026-10-21
模块：`sku_board/jp25_workbench.py`、`sku_board/jp25_continuous.py`、`sku_board/static/jp25-workbench.js`

## 目标

用户要求「日本产品落地页 25 图」每一张都按同一套轮播图规范生成：每张图有叙事角色、1–2 个核心卖点、多层文案体系、绑定卖点的视觉特效，整套覆盖 Hook / Before-After / 三场景矩阵 / ≥2 处量化数据 / ≥3 张商品名 / 最后 1–2 张促销。

## 改造前的问题

1. **约定只覆盖前 10 页**。`carousel_report()` 用 `1 <= page <= 10` 过滤，系统提示词写死「Pages 1-10 are the carousel; pages 11-25 are detail-page extensions」。11–25 页只有 15 个 `Enrich` 角色，等于没有叙事分工。
2. **约定不进提示词**。`carouselPlan` 只被 `carousel_report()` 用来出验收报告；`jp25_continuous.compile_prompt()` 从不渲染它。导演返回的字段即使填了，也不会出现在真正提交给生图接口的提示词里——这是「规范写了但生成时不生效」的根因。
3. **文案层字段缺失**。只有 `headline` 和 `supportingInfo`，没有副标题、卖点模块（标题+一句话+图标类型）、促销标签。
4. **促销位置与规范相反**。规范要求最后 1–2 张承载促销，代码把促销锁在 9/10 页，并明确禁止 25 页。
5. **特效只校验不落地**。`effectsBound` 只检查 `effectTarget`/`physicalAnchor` 是否有值，提示词里没有对应句子。

## 本次改动

### 1. 角色表覆盖 25 页

`_ROLE_BY_PAGE` 保持 1–10 已复核的开场弧线不变，11–25 按页面职责重新分配（规格/细节/面料 → Prove，场景 → Enrich，尺码/信任 → Trust，白底/海报 → Enrich）。新增 `PROMOTION_PAGES = (24, 25)` 与 `PRODUCT_TRUTH_PAGES`。

### 2. 补齐文案层字段

`PAGE_FIELDS` 新增 `subtitle`、`sellingPointModules`、`promotionBadge`。`sellingPointModules` 采用 `标题 | 一句话描述 | 图标类型` 每行一条的写法，最多 3 条。

### 3. 新增 `contract_prompt_block()`——让约定真正进入生图提示词

`jp25_continuous.compile_prompt()` 在导演画面描述之后、渲染约束之前插入该块，逐项写入：

- 页码 + 叙事角色 + 该角色的创作职责
- 单一核心卖点、痛点 → 解决后状态、镜头必须证明的证据
- 多层文案：`headline` / `subtitle` / `sellingPointModules` / `supportingInfo`，并要求「只印这些」
- 量化数据 + 来源；来源为 `unsupported/inferred` 时直接改写为「omit this number」
- 信任元素
- 特效：类型 + 服务的卖点 + 产品物理锚点 + 强度，并声明「特效只为此卖点服务，其他位置不得有装饰性特效」
- Before/After 同机位同主体
- 三场景矩阵（≥3 个必须同时出现在画面里）
- 商品名展示
- 促销：只作为价签/徽章/横幅，明确禁止矩形按钮和 CTA 文案

纯文字页（`textPolicy=none`）跳过文案层，改为「no lettering, headline, label, badge, price or pseudo-glyph」。块有 1500 字符预算，超长截断，避免挤爆生图接口。

`sellingPointModules` 的第三段是图标类型，不当作文字：渲染为 `and a 水滴アイコン icon`，并注明 `the icon type names a symbol, never printed as text`。

### 4. 促销移到尾部

- `page_carousel_contract()`：仅在 settings 显式给出 `promotionEnabled` 时才增删促销，避免授权阶段（无 settings）把导演已放置的促销擦掉
- 尾部页角色为 `Promotion`；旧方案里被移到 9/10 页的促销会被拉回，反之不成立
- 尾部页的 `promotionBadge` 未填时自动取 `promotionCopy` 原文，避免渲染时重打错字

### 5. 验收报告覆盖 25 页

`carousel_report()` 改为审计 1–25 页，新增 `missingLayerPages`（缺文案层的页码）、`unboundEffectPages`（特效未绑定的页码）、`promotionPages`、`narrativeArc`。检查项文案从「主图信息三层」改为「全页三层信息」。

新增 `narrative_plan()`：输出整套故事弧（每页角色/卖点/特效/促销）、促销页、对比页、矩阵页与角色分布，注入 `planning_brief()` 与导演上下文，对应规范第 3 步「轮播叙事规划」。

### 6. 前端同步

`jp25-workbench.js` 的 `pageFields`、`pageDefaults`、`pageContract`、`carouselReport` 同步：审计 1–25 页、促销页改 24/25、商品名勾选对所有页开放、新增三个文案字段与促销标签输入框。

### 7. 缓存失效

`jp25_continuous._context()` 增加 `carouselContractVersion`，使旧草稿的指纹失效并重新授权，避免复用「按旧规则生成」的记录。页面版本号 `jp25AuthoringVersion` 不变，历史任务仍走 `active()` 的 v1 路径，不会掉回旧渲染分支。

## 验证

- `python -m unittest sku_board.tests.test_jp25_carousel_contract`：17 项通过（含新增 12 项）
- `python -m unittest discover -s sku_board/tests -p "test_jp25*.py"`：243 项通过，1 项跳过
- `node sku_board/tests/test_jp25_workbench_frontend.cjs`：通过
- 全量 `sku_board/tests`：与改动前相同的 10 项既有失败（`cgi` 在 Python 3.13 被移除、`amazon-aplus-v9` 未提交改动、Node 版本差异导致的 app.js 前端契约），无新增

## 已知边界

- 只改「生成前的策划与提示词」，不改变图像模型能力。特效是否真的画出来仍取决于节点
- 验收报告是门槛检查，不是画质评分
- 11–25 页的历史任务重新做方案后才会带上新字段，不会自动回填
