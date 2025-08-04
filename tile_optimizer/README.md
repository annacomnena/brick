# 砖/板铺装优化系统

一个智能的砖块/石材板铺装优化系统，能够自动计算最优的铺装方案，最小化材料浪费，提高施工效率。

## 功能特点

- **智能优化算法**：支持网格搜索、随机搜索和遗传算法
- **多种砖块规格**：内置常用瓷砖、石材规格预设
- **精确几何计算**：高效的点在多边形判断和边界裁切算法
- **多维度评估**：材料浪费率、整砖比例、覆盖率、施工复杂度
- **AutoCAD集成**：直接输出到AutoCAD或导出DXF文件
- **应用场景预设**：针对不同空间的优化策略

## 系统要求

- Python 3.8+
- Windows系统（AutoCAD集成需要）
- 可选：AutoCAD 2021+（用于CAD输出）

## 砖块铺装优化系统

基于AI算法的智能砖块铺装设计与优化平台，为建筑设计师和施工团队提供专业的砖块铺装优化解决方案。

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![React](https://img.shields.io/badge/react-18.x-blue.svg)
![TypeScript](https://img.shields.io/badge/typescript-5.x-blue.svg)

## ✨ 功能特性

### 🧠 智能优化算法
- **网格搜索**: 穷举式参数优化，确保找到全局最优解
- **随机搜索**: 高效的随机采样优化策略
- **遗传算法**: 进化计算，适用于复杂约束条件
- **多进程并行**: 充分利用多核CPU，提升计算效率
- **GPU 加速**: (可选) 支持 NVIDIA GPU 加速，将计算速度提升数十倍

### 📊 多维度评估体系
- **材料浪费率**: 最小化材料损耗，降低成本
- **整砖比例**: 最大化完整砖块使用，提升美观度
- **覆盖率**: 优化区域覆盖效果
- **施工复杂度**: 评估施工难度，优化工艺流程
- **综合评分**: 加权多目标优化评估

### 🎨 可视化设计界面
- **交互式绘图**: 鼠标绘制任意多边形区域
- **实时预览**: 即时查看优化结果
- **响应式设计**: 支持桌面端和移动端
- **专业图表**: 详细的性能指标可视化

### 🔧 专业集成支持
- **CAD导出**: 支持DXF格式，与主流CAD软件无缝对接
- **AutoCAD集成**: Windows环境下直接操作AutoCAD
- **批量处理**: 支持多个项目批量优化
- **参数预设**: 内置多种砖块规格和应用场景

### 🚀 多种使用方式
- **Web界面**: 现代化的浏览器应用
- **命令行工具**: 适合批处理和自动化
- **API接口**: 支持第三方系统集成
- **Python库**: 可作为模块导入使用

## 🚀 快速开始

### 环境要求

- **Python**: 3.8 或更高版本
- **Node.js**: 16.0 或更高版本（Web界面）
- **操作系统**: Windows（AutoCAD集成需要）
- **内存**: 建议 4GB 以上
- **GPU (可选)**:
  - NVIDIA 显卡
  - CUDA Toolkit 11.x

### 安装步骤

#### 1. 克隆项目
```bash
git clone https://github.com/your-repo/tile-optimizer.git
cd tile-optimizer
```

#### 2. 安装Python依赖
```bash
pip install -r requirements.txt
```

#### 3. 安装前端依赖（可选，仅Web界面需要）
```bash
cd frontend
npm install -g pnpm  # 安装pnpm包管理器
pnpm install
```

### 使用方法

#### 🖥️ 命令行使用

**基础用法**：
```bash
# 使用示例多边形和快速预设
python bin/tile_optimize_cli.py --sample --preset 快速

# 生成详细报告
python bin/tile_optimize_cli.py --sample --preset 平衡 --report

# 导出CAD文件
python bin/tile_optimize_cli.py --sample --preset 节约 --cad
```

**高级用法**：
```bash
# 自定义多边形文件
python bin/tile_optimize_cli.py --polygon polygon.json --preset 平衡 --method genetic

# 指定砖块规格和优化参数
python bin/tile_optimize_cli.py --sample --tile 长条砖 --weight 美观 --method random --iterations 200

# 批量优化多个文件
python bin/tile_optimize_cli.py --batch polygons/ --preset 快速 --output results/
```

**多边形文件格式**：
```json
{
  "vertices": [
    [0, 0],
    [5000, 0],
    [5000, 4000],
    [0, 4000]
  ],
  "description": "5m×4m矩形区域"
}
```

#### 🌐 Web界面使用

**1. 启动后端API服务器**：
result = optimizer.perform_optimization(polygon, opt_params, method='grid')

# 查看结果
print(f"最佳评分: {result.best_metrics.composite_score:.3f}")
print(f"材料浪费率: {result.best_metrics.waste_ratio:.1%}")
print(f"整砖比例: {result.best_metrics.full_tile_ratio:.1%}")
```

## 命令行参数

### 基本参数
- `--polygon, -p`: 多边形文件路径
- `--sample`: 使用示例多边形
- `--output, -o`: 输出目录（默认：output）

### 砖块参数
- `--tile-preset`: 砖块规格预设（如：300x600, 600x600）
- `--tile-width`: 自定义砖块宽度（毫米）
- `--tile-height`: 自定义砖块高度（毫米）
- `--gap`: 砖缝间隙（毫米，默认：2）

### 优化参数
- `--method`: 优化方法（grid/random/genetic/grid_gpu/random_gpu，默认：grid）
- `--preset`: 优化预设（快速/标准/精细/极致）
- `--samples`: 随机搜索采样数量（默认：1000）
- `--workers`: 并行工作进程数

### 输出选项
- `--cad`: 输出到AutoCAD
- `--dxf`: 导出DXF文件
- `--report`: 生成评估报告（默认开启）

### 预设选项
- `--scenario`: 应用场景预设
- `--weight-preset`: 评估权重预设
- `--list-presets`: 列出所有可用预设

## 预设配置

### 砖块规格预设
- `300x600`: 标准瓷砖 300×600mm
- `600x600`: 正方形瓷砖 600×600mm
- `400x800`: 大规格瓷砖 400×800mm
- `200x1000`: 木纹砖 200×1000mm
- 更多规格...

### 应用场景预设
- `住宅客厅`: 注重美观和实用
- `商业空间`: 注重成本控制
- `卫生间`: 注重防水和施工
- `厨房`: 注重清洁和美观
- `外墙`: 注重耐久和美观

### 优化预设
- `快速`: 参数组合少，速度快
- `标准`: 平衡速度和精度
- `精细`: 参数密集，结果更优
- `极致`: 最高精度，耗时较长

## 评估指标

系统提供多维度的评估指标：

1. **材料浪费率**：裁切产生的材料浪费比例（目标：<10%）
2. **整砖比例**：完整砖块占总砖块的比例（目标：≥85%）
3. **覆盖率**：砖块覆盖目标区域的比例（目标：≥95%）
4. **施工复杂度**：基于裁切砖块数量的复杂度评分（目标：≤20%）
5. **综合评分**：加权综合所有指标的总体评分

## 输出文件

优化完成后，系统会在输出目录生成以下文件：

- `optimization_report.txt`: 详细的评估报告
- `optimization_result.json`: 完整的优化结果数据
- `best_parameters.json`: 最佳参数配置
- `best_layout.dwg`: AutoCAD文件（如果启用CAD输出）
- `best_layout.dxf`: DXF文件（如果启用DXF导出）

## 开发和测试

### 运行测试
```bash
pytest tests/ -v
```

### 代码结构
```
tile_optimizer/
├── bin/                    # 可执行脚本
│   └── tile_optimize_cli.py
├── tileopt/               # 核心算法包
│   ├── geometry_utils.py  # 几何工具
│   ├── grid_generator.py  # 网格生成
│   ├── tiling_algorithms.py # 铺砖算法
│   ├── evaluation.py      # 评估指标
│   ├── optimizer.py       # 优化器
│   ├── cad_interface.py   # CAD接口
│   └── presets.py         # 预设参数
├── tests/                 # 测试文件
├── docs/                  # 文档
└── requirements.txt       # 依赖列表
```

## 性能指标

在8核CPU上的性能表现：

| 优化方法 | 参数组合数 | 耗时 | 内存使用 |
|---------|-----------|------|----------|
| 快速网格搜索 | ~400 | <1分钟 | <500MB |
| 标准网格搜索 | ~5,000 | 3-5分钟 | <1GB |
| 精细网格搜索 | ~36,000 | 15-30分钟 | <2GB |
| 随机搜索(1000) | 1,000 | 2-3分钟 | <500MB |

## 常见问题

### Q: AutoCAD连接失败怎么办？
A: 确保已安装pywin32库，并且AutoCAD正在运行。如果仍有问题，可以使用DXF导出功能。

### Q: 优化速度太慢怎么办？
A: 可以使用"快速"预设，或者减少参数步数，或者使用随机搜索方法。

### Q: 如何处理复杂的不规则形状？
A: 系统支持任意多边形，但建议将复杂形状分解为多个简单区域分别优化。

### Q: 支持哪些砖块形状？
A: 目前主要支持矩形砖块，未来版本将支持六角形、菱形等异形砖。

## 许可证

本项目采用MIT许可证。详见LICENSE文件。

## 贡献

欢迎提交Issue和Pull Request来改进项目。

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交GitHub Issue
- 发送邮件至：[your-email@example.com]

---

**注意**：本系统仅用于铺装方案的计算和优化，实际施工时请咨询专业人员。
