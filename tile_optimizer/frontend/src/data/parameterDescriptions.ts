export interface ParameterDescription {
  title: string;
  description: string;
  details?: string;
}

export const parameterDescriptions: Record<string, ParameterDescription> = {
  // Tile Settings Panel
  preset: {
    title: '预设规格',
    description: '选择常用的标准砖块尺寸预设，或选择“自定义规格”手动输入尺寸。',
    details: '预设可以加快设计流程，确保尺寸标准化。自定义规格提供了最大的灵活性。'
  },
  brick_length: {
    title: '砖块长度 (mm)',
    description: '定义单块砖块的长度。这是计算铺装方案的基础参数之一。',
  },
  brick_width: {
    title: '砖块宽度 (mm)',
    description: '定义单块砖块的宽度。',
  },
  mortar_thickness: {
    title: '砂浆厚度 (mm)',
    description: '定义砖块之间的缝隙（砂浆层）的厚度。',
    details: '这个值会影响总体的砖块消耗量和最终的视觉效果。'
  },

  // Algorithm Settings Panel
  optimize_method: {
    title: '优化算法',
    description: '选择用于生成铺装方案的核心算法。',
    details: '不同的算法在计算速度、方案质量和结果多样性方面各有优劣。网格搜索速度快，适合快速预览；遗传算法可能找到更优的解决方案，但计算时间更长。'
  },
  genetic_algorithm_population: {
    title: '遗传算法 - 种群大小',
    description: '设置遗传算法每一次迭代的候选方案数量。',
    details: '较大的种群可以增加找到全局最优解的概率，但会显著增加计算时间。'
  },
  genetic_algorithm_generations: {
    title: '遗传算法 - 迭代代数',
    description: '设置遗传算法运行的总代数。',
    details: '更多的代数意味着更充分的进化，可能产生更好的结果，但同样会增加计算时间。'
  },

  // Objective Settings Panel
  objective_weights: {
    title: '优化目标权重',
    description: '定义不同优化目标的重要性。算法将根据这些权重来评估每个铺装方案的优劣。',
    details: '所有权重的总和不必是100，系统会自动进行归一化处理。'
  },
  'objective_weights.waste': {
    title: '材料浪费率权重',
    description: '衡量铺装后剩余的、无法使用的砖块碎料所占的比例。',
    details: '提高此权重将使算法优先选择那些能最大限度利用每一块砖的方案，从而减少材料成本。'
  },
  'objective_weights.wholeness': {
    title: '整砖比例权重',
    description: '衡量在铺装方案中使用到的完整砖块（未经切割）的数量比例。',
    details: '提高此权重有助于提升铺装的美观度和结构完整性，并可能降低施工难度。'
  },
  'objective_weights.complexity': {
    title: '施工复杂度权重',
    description: '一个综合指标，用于评估铺装方案的施工难度。通常切割次数越多、角度越复杂，复杂度越高。',
    details: '提高此权重将使算法倾向于生成更简单、更易于施工的方案。'
  },
  'objective_weights.coverage': {
    title: '覆盖率权重',
    description: '衡量铺装区域被砖块覆盖的有效面积比例。',
    details: '在某些允许有较大缝隙或特殊边界处理的场景下，此权重可以确保最大化的表面覆盖。'
  },

  // Constraint Settings Panel
  min_brick_size: {
    title: '最小砖块尺寸 (mm)',
    description: '在切割时，任何小于此尺寸的砖块碎片都将被忽略或丢弃。',
    details: '这个参数有助于避免产生过多无法使用的小碎片，提高施工可行性。'
  },
  boundary_handling: {
    title: '边界处理',
    description: '定义在铺装区域边界如何处理砖块。',
    details: '“允许切割”最灵活；“仅使用整砖”可以减少浪费但可能无法完全填充；“最小化切割”则试图在两者之间找到平衡。'
  },
  layout_pattern: {
    title: '铺装模式',
    description: '选择砖块的基本排列方式。',
    details: '不同的模式会产生截然不同的视觉效果和结构特性。例如，错缝铺装更常见且结构稳定，而人字形铺装则更具装饰性。'
  },
  allowed_rotation: {
    title: '允许旋转角度',
    description: '定义砖块是否可以以及如何旋转以适应铺装区域。',
    details: '允许旋转可以提高材料利用率，但可能会增加施工的复杂性。'
  },
};

export const getParamDescription = (paramId: string): ParameterDescription | undefined => {
    return parameterDescriptions[paramId];
}