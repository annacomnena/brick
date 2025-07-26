# 砖块铺装优化系统 - Web应用

## 项目概述

这是一个基于AI算法的智能砖块铺装设计与优化平台，提供Web界面和API接口。

## 技术栈

### 后端 (Web API)
- **Flask** - Python Web框架
- **Flask-CORS** - 跨域支持
- **NumPy** - 数值计算
- **PyWin32** - Windows COM接口（AutoCAD集成）

### 前端
- **React 18** - 用户界面框架
- **TypeScript** - 类型安全的JavaScript
- **Vite** - 现代化构建工具
- **Ant Design** - UI组件库
- **React Konva** - 2D画布绘图
- **Recharts** - 图表可视化
- **Zustand** - 状态管理
- **Axios** - HTTP客户端

## 项目结构

```
tile_optimizer/
├── web_api/                 # Flask API服务器
│   ├── app.py              # 主应用文件
│   └── requirements.txt    # Python依赖
├── frontend/               # React前端应用
│   ├── src/
│   │   ├── components/     # 公共组件
│   │   ├── pages/         # 页面组件
│   │   ├── services/      # API服务
│   │   └── stores/        # 状态管理
│   ├── package.json       # Node.js依赖
│   ├── vite.config.ts     # Vite配置
│   └── tsconfig.json      # TypeScript配置
└── tileopt/               # 核心算法模块
```

## 快速开始

### 1. 启动后端API服务器

```bash
cd web_api
pip install -r requirements.txt
python app.py
```

API服务器将在 `http://localhost:5000` 启动

### 2. 启动前端开发服务器

```bash
cd frontend
pnpm install
pnpm dev
```

前端应用将在 `http://localhost:3000` 启动

## API接口

### 健康检查
```
GET /api/health
```

### 获取预设参数
```
GET /api/presets
```

### 执行优化
```
POST /api/optimize
Content-Type: application/json

{
  "polygon": [[x1,y1], [x2,y2], ...],
  "tile_preset": "长条砖",
  "weight_preset": "平衡",
  "method": "grid",
  "max_iterations": 100
}
```

### 验证多边形
```
POST /api/validate/polygon
Content-Type: application/json

{
  "polygon": [[x1,y1], [x2,y2], ...]
}
```

### 导出CAD文件
```
POST /api/export/cad
Content-Type: application/json

{
  "layout": {...},
  "polygon": [[x1,y1], [x2,y2], ...],
  "format": "dxf"
}
```

### 下载文件
```
GET /api/download/<file_id>
```

## 功能特性

### 🎨 可视化设计
- 交互式多边形绘制
- 实时布局预览
- 响应式界面设计

### 🧠 智能优化
- 多种优化算法（网格搜索、随机搜索、遗传算法）
- 可配置的评估权重
- 实时进度显示

### 📊 结果分析
- 详细的性能指标
- 可视化图表展示
- 完整的优化报告

### 🔧 专业集成
- CAD文件导出（DXF格式）
- 多种砖块规格预设
- 灵活的参数配置

## 开发说明

### 前端开发
- 使用 `pnpm` 作为包管理器
- 支持热重载开发
- TypeScript类型检查
- ESLint代码规范

### 后端开发
- Flask应用支持调试模式
- CORS配置支持跨域请求
- 文件上传和下载功能
- 错误处理和日志记录

### 构建部署
```bash
# 前端构建
cd frontend
pnpm build

# 后端部署
cd web_api
# 配置生产环境变量
# 使用 gunicorn 或其他WSGI服务器
```

## 注意事项

1. **Windows环境**: AutoCAD集成需要Windows环境和已安装的AutoCAD软件
2. **内存使用**: 大型多边形和高迭代次数可能消耗较多内存
3. **文件清理**: 临时导出文件需要定期清理
4. **跨域配置**: 生产环境需要正确配置CORS策略

## 故障排除

### 常见问题

1. **API连接失败**
   - 检查后端服务器是否启动
   - 确认端口配置正确

2. **优化超时**
   - 减少迭代次数
   - 简化多边形复杂度

3. **CAD导出失败**
   - 确认AutoCAD已安装
   - 检查文件权限

4. **前端构建错误**
   - 清除node_modules重新安装
   - 检查Node.js版本兼容性

## 许可证

本项目采用 MIT 许可证。详见 LICENSE 文件。
