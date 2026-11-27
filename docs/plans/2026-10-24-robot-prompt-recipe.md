# 逐图提示词配方 Implementation Plan

**Goal:** 将已批准的公司提示词结构优化接到视觉机器人实际编译与生图流程。
**Architecture:** 新增纯函数配方模块，复用事实/来源及原编号映射，扩展可选构图字段；只在新编译时签入。前台只显示状态和字段。
**Tech Stack:** Python unittest、原生JavaScript、现有签名任务接口。
**Spec:** .scratch/robot-prompt-recipe/spec.md

## Tasks
- [x] RED: 缺少逐图配方、构图存储、白底优先、事实分层、文字断行和上传映射的回归测试。
- [x] GREEN: robot_prompt_recipe.py；design_robot.py编译/模型上下文；现有来源验证补充；保留旧记录。
- [x] RED/GREEN: 前端真实render helper验证版本、字段转义和历史提示；更新静态版本。
- [x] 验证主面板完整Python测试、CJS套件、语法与纯读取无修改；记录限制。

## Constraints / Review focus
不重跑真实AI/生图，不覆盖旧方案；不增加必填字段导致历史数据失败；不伪造事实；真人局部也检查；原图索引与实际上传一致。

Ruling: 沿用当前有未提交功能的工作区，仅编辑目标文件；不创建空白worktree丢失现有机器人代码，不提交混杂变更。用户已明确批准设计并要求执行，无需再次询问方案。
