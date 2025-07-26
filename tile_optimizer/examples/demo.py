#!/usr/bin/env python3
"""
砖/板铺装优化系统演示脚本

展示系统的主要功能和使用方法
"""

import os
import sys
import json
import time
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tileopt import (
    geometry_utils, grid_generator, tiling_algorithms, 
    evaluation, optimizer, cad_interface, presets
)


def demo_basic_functions():
    """演示基础功能"""
    print("=" * 60)
    print("1. 基础功能演示")
    print("=" * 60)
    
    # 创建示例多边形（5m × 4m 矩形房间）
    polygon = [(0, 0), (5000, 0), (5000, 4000), (0, 4000)]
    area = geometry_utils.polygon_area(polygon)
    print(f"多边形面积: {area/1000000:.2f} m²")
    
    # 测试点在多边形内判断
    test_points = [(2500, 2000), (6000, 2000), (0, 0)]
    for i, point in enumerate(test_points):
        inside = geometry_utils.is_point_in_poly(point[0], point[1], polygon)
        print(f"点 {point} 在多边形内: {inside}")
    
    # 生成网格
    print(f"\n生成网格（300×600mm砖块）...")
    grid = grid_generator.generate_regular_grid(
        polygon, tile_width=300, tile_height=600, gap=2
    )
    print(f"生成网格单元数: {len(grid)}")
    
    return polygon


def demo_optimization():
    """演示优化功能"""
    print("\n" + "=" * 60)
    print("2. 优化算法演示")
    print("=" * 60)
    
    # 使用L形房间进行优化
    l_shaped_polygon = [
        (0, 0), (6000, 0), (6000, 3000), 
        (3000, 3000), (3000, 5000), (0, 5000)
    ]
    
    area = geometry_utils.polygon_area(l_shaped_polygon)
    print(f"L形房间面积: {area/1000000:.2f} m²")
    
    # 获取优化参数（快速模式）
    opt_params = presets.get_optimization_params("快速", "300x600")
    print(f"优化参数组合数: {opt_params.get_total_combinations()}")
    
    # 执行快速优化
    print("\n开始快速优化...")
    start_time = time.time()
    
    result = optimizer.grid_search_optimization(
        l_shaped_polygon, opt_params, 
        progress_callback=lambda c, t, s: print(f"进度: {c}/{t}, 最佳评分: {s:.3f}")
    )
    
    optimization_time = time.time() - start_time
    
    print(f"\n优化完成，耗时: {optimization_time:.2f}秒")
    print(f"最佳评分: {result.best_metrics.composite_score:.3f}")
    
    # 显示详细结果
    metrics = result.best_metrics
    print(f"材料浪费率: {metrics.waste_ratio:.1%}")
    print(f"整砖比例: {metrics.full_tile_ratio:.1%}")
    print(f"覆盖率: {metrics.coverage_ratio:.1%}")
    print(f"复杂度评分: {metrics.complexity_score:.3f}")
    
    return l_shaped_polygon, result


def demo_presets():
    """演示预设功能"""
    print("\n" + "=" * 60)
    print("3. 预设配置演示")
    print("=" * 60)
    
    # 列出所有预设
    presets_info = presets.list_available_presets()
    for category, preset_list in presets_info.items():
        print(f"\n{category}:")
        for preset_name in preset_list[:3]:  # 只显示前3个
            desc = presets.get_preset_description(category, preset_name)
            print(f"  {preset_name}: {desc}")
    
    # 演示场景配置
    print(f"\n场景配置演示:")
    scenarios = ["住宅客厅", "商业空间", "卫生间"]
    for scenario in scenarios:
        config = presets.get_scenario_config(scenario)
        print(f"  {scenario}: {config['description']}")
        print(f"    砖块: {config['tile_spec']['name']}")
        print(f"    砖缝: {config['gap']}mm")


def demo_evaluation():
    """演示评估功能"""
    print("\n" + "=" * 60)
    print("4. 评估系统演示")
    print("=" * 60)
    
    # 创建测试布局
    layout = tiling_algorithms.TileLayout()
    
    # 添加一些测试砖块
    for i in range(10):
        tile = {
            'centroid': (i * 300, 0),
            'bounds': [(i*300, 0), (i*300+300, 0), (i*300+300, 600), (i*300, 600)],
            'area': 300 * 600,
            'angle': 0
        }
        layout.add_full_tile(tile)
    
    # 添加一些裁切砖块
    for i in range(3):
        tile = {
            'centroid': (i * 300, 700),
            'bounds': [(i*300, 700), (i*300+300, 700), (i*300+200, 900), (i*300, 900)],
            'area': 300 * 400,  # 裁切后面积
            'angle': 0
        }
        layout.add_cut_tile(tile)
    
    # 评估布局
    test_polygon = [(0, 0), (3000, 0), (3000, 1000), (0, 1000)]
    metrics = evaluation.evaluate_layout_quality(
        layout, test_polygon, 300, 600
    )
    
    # 生成报告
    report = evaluation.generate_evaluation_report(metrics, "测试布局")
    print(report)
    
    # 质量检查
    thresholds = evaluation.check_quality_thresholds(metrics)
    print(f"\n质量检查结果:")
    for check, passed in thresholds.items():
        status = "✅" if passed else "❌"
        print(f"  {check}: {status}")


def demo_comparison():
    """演示方案比较"""
    print("\n" + "=" * 60)
    print("5. 方案比较演示")
    print("=" * 60)
    
    polygon = [(0, 0), (3000, 0), (3000, 2000), (0, 2000)]
    
    # 测试不同砖块规格
    tile_presets = ["300x600", "600x600", "400x800"]
    results = []
    
    for preset in tile_presets:
        print(f"\n测试砖块规格: {preset}")
        
        # 快速优化
        opt_params = presets.get_optimization_params("快速", preset)
        opt_params.angle_steps = 3  # 进一步简化以加快演示
        opt_params.offset_x_steps = 3
        opt_params.offset_y_steps = 3
        
        result = optimizer.grid_search_optimization(polygon, opt_params)
        
        tile_spec = presets.get_tile_preset(preset)
        description = f"{tile_spec['name']} (评分: {result.best_metrics.composite_score:.3f})"
        results.append((result.best_metrics, description))
        
        print(f"  评分: {result.best_metrics.composite_score:.3f}")
        print(f"  浪费率: {result.best_metrics.waste_ratio:.1%}")
        print(f"  整砖比例: {result.best_metrics.full_tile_ratio:.1%}")
    
    # 排序并显示最佳方案
    results.sort(key=lambda x: x[0].composite_score, reverse=True)
    print(f"\n最佳方案: {results[0][1]}")


def demo_file_operations():
    """演示文件操作"""
    print("\n" + "=" * 60)
    print("6. 文件操作演示")
    print("=" * 60)
    
    # 创建输出目录
    output_dir = Path("demo_output")
    output_dir.mkdir(exist_ok=True)
    
    # 保存示例多边形
    polygon = [(0, 0), (4000, 0), (4000, 3000), (0, 3000)]
    polygon_file = output_dir / "demo_polygon.json"
    
    with open(polygon_file, 'w', encoding='utf-8') as f:
        json.dump(polygon, f, indent=2)
    print(f"已保存多边形文件: {polygon_file}")
    
    # 执行优化并保存结果
    opt_params = presets.get_optimization_params("快速", "300x600")
    opt_params.angle_steps = 2  # 简化参数
    opt_params.offset_x_steps = 2
    opt_params.offset_y_steps = 2
    
    result = optimizer.grid_search_optimization(polygon, opt_params)
    
    # 保存结果
    result_file = output_dir / "demo_result.json"
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
    print(f"已保存优化结果: {result_file}")
    
    # 生成报告
    report = evaluation.generate_evaluation_report(result.best_metrics, "演示方案")
    report_file = output_dir / "demo_report.txt"
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"已保存评估报告: {report_file}")
    
    print(f"\n所有演示文件已保存到: {output_dir.absolute()}")


def main():
    """主演示函数"""
    print("砖/板铺装优化系统 - 功能演示")
    print("本演示将展示系统的主要功能和使用方法")
    
    try:
        # 1. 基础功能
        polygon = demo_basic_functions()
        
        # 2. 优化算法
        l_polygon, result = demo_optimization()
        
        # 3. 预设配置
        demo_presets()
        
        # 4. 评估系统
        demo_evaluation()
        
        # 5. 方案比较
        demo_comparison()
        
        # 6. 文件操作
        demo_file_operations()
        
        print("\n" + "=" * 60)
        print("演示完成！")
        print("=" * 60)
        print("系统功能验证:")
        print("✅ 几何计算功能正常")
        print("✅ 网格生成功能正常")
        print("✅ 优化算法功能正常")
        print("✅ 评估系统功能正常")
        print("✅ 预设配置功能正常")
        print("✅ 文件操作功能正常")
        
        print(f"\n要使用命令行工具，请运行:")
        print(f"python bin/tile_optimize_cli.py --sample --report")
        
    except Exception as e:
        print(f"\n❌ 演示过程中出现错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
