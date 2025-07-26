# 砖块铺装优化系统 Benchmark 测试指南

## 概述

Benchmark测试用于验证系统性能和确保整个系统能够正常运行。包含以下测试类型：

1. **系统健康检查** - 验证依赖库、核心模块和数据完整性
2. **算法性能测试** - 测试核心优化算法的执行时间和准确性
3. **API接口测试** - 验证Web API各端点的功能
4. **压力测试** - 测试系统在并发负载下的表现

## 使用方法

### 1. 命令行方式

#### 完整测试（推荐）
```bash
python benchmark.py
```

#### 跳过API测试（仅测试核心算法）
```bash
python benchmark.py --skip-api
```

#### 自定义API服务器地址
```bash
python benchmark.py --api-url http://localhost:5000
```

### 2. API方式

#### 通过HTTP请求运行测试

**快速测试**（推荐用于开发环境）：
```bash
curl -X POST http://localhost:5000/api/benchmark \
  -H "Content-Type: application/json" \
  -d '{"quick_mode": true, "skip_stress": true}'
```

**完整测试**：
```bash
curl -X POST http://localhost:5000/api/benchmark \
  -H "Content-Type: application/json" \
  -d '{}'
```

**仅跳过压力测试**：
```bash
curl -X POST http://localhost:5000/api/benchmark \
  -H "Content-Type: application/json" \
  -d '{"skip_stress": true}'
```

#### 通过GET请求（默认配置）
```bash
curl http://localhost:5000/api/benchmark
```

### 3. Python代码方式

```python
from benchmark import BenchmarkRunner

# 创建测试运行器
runner = BenchmarkRunner(api_base_url="http://localhost:5000")

# 运行完整测试
results = runner.run_all_tests()

# 或者运行单独的测试
health = runner.check_system_health()
algorithm = runner.test_algorithm_performance()
```

## 测试参数说明

### API测试参数

- `quick_mode`: 布尔值，启用快速模式（仅运行简化的算法测试）
- `skip_stress`: 布尔值，跳过压力测试（推荐在生产环境使用）

### 命令行参数

- `--api-url`: 指定API服务器地址（默认: http://localhost:5000）
- `--skip-api`: 跳过API测试，仅运行核心算法测试

## 测试结果解读

### 系统健康状态

- `HEALTHY`: 所有依赖和模块正常
- `UNHEALTHY`: 存在缺失的依赖或模块错误

### 算法测试结果

- `success_rate`: 成功率（1.0表示100%成功）
- `avg_execution_time`: 平均执行时间（秒）
- `performance_ratio`: 性能比率（实际时间/预期时间）

### API测试状态

- `ALL_PASS`: 所有API端点测试通过
- `PARTIAL_FAIL`: 部分API端点测试失败

### 压力测试状态

- `PASS`: 压力测试通过（成功率≥80%）
- `FAIL`: 压力测试失败

## 性能基准

### 预期执行时间

| 测试用例 | 预期时间 | 说明 |
|---------|---------|------|
| 小型矩形区域 | ≤2秒 | 1000×800mm矩形 |
| 中型L形区域 | ≤5秒 | 复杂L形多边形 |
| 复杂多边形 | ≤8秒 | 多个凹角的复杂形状 |

### 并发性能

- 单并发：基准性能
- 3并发：成功率应≥90%
- 5并发：成功率应≥80%

## 故障排除

### 常见问题

1. **依赖库缺失**
   ```
   解决方案: pip install -r requirements.txt
   ```

2. **API服务器未启动**
   ```
   解决方案: python web_api/app.py
   ```

3. **端口被占用**
   ```
   解决方案: 更改API服务器端口或使用 --api-url 指定其他地址
   ```

4. **内存不足**
   ```
   解决方案: 使用 quick_mode 或 skip_stress 参数
   ```

### 调试模式

启用详细日志输出：
```python
import logging
logging.basicConfig(level=logging.DEBUG)

runner = BenchmarkRunner()
results = runner.run_all_tests()
```

## 报告输出

### 控制台输出

测试运行时会在控制台显示实时进度和结果摘要。

### JSON报告文件

完整测试会生成详细的JSON报告文件：
- 文件名格式：`benchmark_report_YYYYMMDD_HHMMSS.json`
- 包含所有测试的详细结果和性能指标

### API响应格式

```json
{
  "success": true,
  "data": {
    "timestamp": "2024-01-01T12:00:00",
    "health": { ... },
    "algorithm": { ... },
    "stress": { ... },
    "summary": {
      "overall_status": "PASS",
      "issues": []
    }
  }
}
```

## 最佳实践

1. **开发环境**：使用快速模式进行日常测试
   ```bash
   curl -X POST http://localhost:5000/api/benchmark -H "Content-Type: application/json" -d '{"quick_mode": true}'
   ```

2. **CI/CD集成**：在持续集成中使用命令行方式
   ```bash
   python benchmark.py --skip-api
   ```

3. **生产环境**：定期运行完整测试，但跳过压力测试
   ```bash
   python benchmark.py
   ```

4. **性能监控**：保存测试报告用于性能趋势分析

## 注意事项

- 压力测试可能对系统造成较高负载，建议在非生产时间运行
- API测试需要Web服务器正在运行
- 某些测试可能需要较长时间，请耐心等待
- 建议定期运行benchmark以确保系统健康
