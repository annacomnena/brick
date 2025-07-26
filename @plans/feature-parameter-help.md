# 计划：集成参数帮助说明功能 (InfoTooltip)

## 1. 目标

将已创建的 `InfoTooltip` 组件全面集成到应用前端的各个设置面板中，为用户提供即时、上下文相关的参数说明，以提升应用的整体易用性和用户体验。

## 2. 背景与前置条件

根据用户需求，我们已经完成了此功能的基础建设工作。

*   **[已完成]** **数据模块**: 创建了 [`parameterDescriptions.ts`](tile_optimizer/frontend/src/data/parameterDescriptions.ts:1)，用于集中管理所有参数的帮助文本。
*   **[已完成]** **UI组件**: 创建了 [`InfoTooltip.tsx`](tile_optimizer/frontend/src/components/InfoTooltip.tsx:1)，一个可根据参数ID显示帮助信息的可复用组件。

此计划将专注于执行后续的UI集成工作。

## 3. 执行计划 (TODO List)

这是一个详细的、可执行的任务清单，用于指导后续的开发工作。

- [ ] **集成到 `TileSettingsPanel.tsx`**
    - [ ] 在 [`TileSettingsPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/TileSettingsPanel.tsx:1) 中导入 `InfoTooltip` 组件。
    - [ ] 为 "预设规格" (`preset`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "砖块长度" (`brick_length`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "砖块宽度" (`brick_width`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "砂浆厚度" (`mortar_thickness`) 字段的 `Form.Item` 添加 `InfoTooltip`。

- [ ] **集成到 `AlgorithmSettingsPanel.tsx`**
    - [ ] 在 [`AlgorithmSettingsPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/AlgorithmSettingsPanel.tsx:1) 中导入 `InfoTooltip` 组件。
    - [ ] 为 "优化算法" (`optimize_method`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "遗传算法 - 种群大小" (`genetic_algorithm_population`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "遗传算法 - 迭代代数" (`genetic_algorithm_generations`) 字段的 `Form.Item` 添加 `InfoTooltip`。

- [ ] **集成到 `ObjectiveSettingsPanel.tsx`**
    - [ ] 在 [`ObjectiveSettingsPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/ObjectiveSettingsPanel.tsx:1) 中导入 `InfoTooltip` 组件。
    - [ ] 为 "优化目标权重" (`objective_weights`) 字段的 `Form.Item` 添加 `InfoTooltip`。

- [ ] **集成到 `ConstraintSettingsPanel.tsx`**
    - [ ] 在 [`ConstraintSettingsPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/ConstraintSettingsPanel.tsx:1) 中导入 `InfoTooltip` 组件。
    - [ ] 为 "最小砖块尺寸" (`min_brick_size`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "边界处理" (`boundary_handling`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "铺装模式" (`layout_pattern`) 字段的 `Form.Item` 添加 `InfoTooltip`。
    - [ ] 为 "允许旋转角度" (`allowed_rotation`) 字段的 `Form.Item` 添加 `InfoTooltip`。

- [ ] **最终审查与收尾**
    - [ ] **UI审查**: 全面检查所有集成点，确保图标对齐、间距统一，且在不同屏幕尺寸下表现良好。
    - [ ] **功能测试**: 逐一悬停在每个帮助图标上，验证其显示的标题和描述是否与 `parameterDescriptions.ts` 中的数据一致。
    - [ ] **文档更新**: 在 `codedoc` 中更新相关组件的文档，简要说明 `InfoTooltip` 的集成方式。

## 4. 实施方法

对于每一个 `Form.Item`，其 `label` 属性需要从一个简单的字符串修改为一个 React.Fragment，结构如下：

```jsx
<Form.Item
  label={
    <>
      参数名称
      <InfoTooltip paramId="parameter_id_in_data_file" />
    </>
  }
  name="parameter_id_in_data_file"
>
  {/* ... Input, Select, etc. ... */}
</Form.Item>
```

## 5. 验收标准

1.  所有在计划中列出的参数旁边都成功显示了问号帮助图标。
2.  鼠标悬停在任何一个帮助图标上时，都会弹出一个包含正确标题和描述的浮动提示框。
3.  UI布局整洁，没有因为添加图标而出现错位或拥挤。
4.  代码遵循了上述实施方法，易于理解和维护。