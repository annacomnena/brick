#!/usr/bin/env python3
"""
测试砖块覆盖完整性验证器

验证覆盖验证器能够：
1. 正确检测空洞区域
2. 自动生成填充砖块
3. 确保最终覆盖率达到要求
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from tileopt.tiling_algorithms import simulate_layout
from tileopt.coverage_validator import CoverageValidator, validate_and_fix_layout
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from typing import List, Tuple
import numpy as np


def create_complex_polygon() -> List[Tuple[float, float]]:
    """创建一个复杂多边形，容易产生边缘空洞"""
    return [
        (0.0, 0.0),
        (1000.0, 0.0),
        (1200.0, 150.0),  # 尖锐角度
        (1100.0, 300.0),
        (1300.0, 400.0),  # 突出部分
        (1200.0, 600.0),
        (1000.0, 800.0),
        (800.0, 1000.0),
        (600.0, 850.0),   # 内凹
        (400.0, 1000.0),
        (200.0, 800.0),
        (50.0, 600.0),    # 尖锐内角
        (0.0, 400.0),
        (-100.0, 200.0),  # 负坐标区域
        (0.0, 100.0)
    ]


def visualize_coverage_analysis(polygon: List[Tuple[float, float]], 
                               original_layout, 
                               validation_result,
                               title: str = "覆盖分析"):
    """可视化覆盖分析结果"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
    
    # 绘制原始布局
    _draw_layout(ax1, polygon, original_layout, "原始布局")
    
    # 绘制空洞分析
    _draw_gaps_analysis(ax2, polygon, original_layout, validation_result, "空洞分析")
    
    plt.tight_layout()
    return fig


def _draw_layout(ax, polygon, layout, title):
    """绘制砖块布局"""
    # 绘制多边形边界
    poly_x = [p[0] for p in polygon] + [polygon[0][0]]
    poly_y = [p[1] for p in polygon] + [polygon[0][1]]
    ax.plot(poly_x, poly_y, 'b-', linewidth=2, label='多边形边界')
    ax.fill(poly_x, poly_y, alpha=0.1, color='blue')
    
    # 绘制完整砖块
    full_count = 0
    for tile in layout.full_tiles:
        if 'bounds' in tile and tile['bounds']:
            bounds = tile['bounds']
            if len(bounds) >= 4:
                poly_patch = patches.Polygon(
                    bounds, closed=True,
                    linewidth=0.5, edgecolor='green', facecolor='lightgreen', alpha=0.7
                )
                ax.add_patch(poly_patch)
                full_count += 1
    
    # 绘制裁切砖块
    cut_count = 0
    for tile in layout.cut_tiles:
        if 'bounds' in tile and tile['bounds']:
            bounds = tile['bounds']
            if len(bounds) >= 3:
                color = 'red' if tile.get('type') != 'gap_filling' else 'orange'
                poly_patch = patches.Polygon(
                    bounds, closed=True,
                    linewidth=0.5, edgecolor=color, facecolor=color, alpha=0.7
                )
                ax.add_patch(poly_patch)
                cut_count += 1
    
    ax.set_xlim(min(poly_x) - 100, max(poly_x) + 100)
    ax.set_ylim(min(poly_y) - 100, max(poly_y) + 100)
    ax.set_aspect('equal')
    ax.grid(True, alpha=0.3)
    ax.legend()
    ax.set_title(f'{title}\n完整砖块: {full_count}, 裁切砖块: {cut_count}')


def _draw_gaps_analysis(ax, polygon, layout, validation_result, title):
    """绘制空洞分析"""
    # 绘制多边形边界
    poly_x = [p[0] for p in polygon] + [polygon[0][0]]
    poly_y = [p[1] for p in polygon] + [polygon[0][1]]
    ax.plot(poly_x, poly_y, 'b-', linewidth=2, label='多边形边界')
    ax.fill(poly_x, poly_y, alpha=0.1, color='blue')
    
    # 绘制砖块（半透明）
    for tile in layout.full_tiles:
        if 'bounds' in tile and tile['bounds']:
            bounds = tile['bounds']
            if len(bounds) >= 4:
                poly_patch = patches.Polygon(
                    bounds, closed=True,
                    linewidth=0.2, edgecolor='green', facecolor='lightgreen', alpha=0.3
                )
                ax.add_patch(poly_patch)
    
    for tile in layout.cut_tiles:
        if 'bounds' in tile and tile['bounds']:
            bounds = tile['bounds']
            if len(bounds) >= 3:
                poly_patch = patches.Polygon(
                    bounds, closed=True,
                    linewidth=0.2, edgecolor='red', facecolor='lightcoral', alpha=0.3
                )
                ax.add_patch(poly_patch)
    
    # 高亮显示空洞区域
    gaps = validation_result.get('gaps', [])
    critical_gaps = validation_result.get('critical_gaps', [])
    
    for i, gap in enumerate(gaps):
        is_critical = gap in critical_gaps
        color = 'red' if is_critical else 'yellow'
        alpha = 0.8 if is_critical else 0.5
        
        # 获取空洞边界点（使用几何库抽象层）
        gap_coords = gap.vertices  # 使用CoverageGap的vertices属性
        
        if len(gap_coords) >= 3:  # 确保有足够的点构成多边形
            poly_patch = patches.Polygon(
                gap_coords, closed=True,
                linewidth=2, edgecolor=color, facecolor=color, alpha=alpha,
                label=f'{"关键" if is_critical else "小"}空洞 (面积: {gap.area:.1f})'
            )
            ax.add_patch(poly_patch)
        
        # 标注空洞中心
        cx, cy = gap.centroid
        ax.plot(cx, cy, 'ko', markersize=4)
        ax.text(cx, cy, f'{i+1}', ha='center', va='center', fontsize=8, color='white', weight='bold')
    
    ax.set_xlim(min(poly_x) - 100, max(poly_x) + 100)
    ax.set_ylim(min(poly_y) - 100, max(poly_y) + 100)
    ax.set_aspect('equal')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    coverage_ratio = validation_result.get('coverage_ratio', 0)
    gap_count = len(gaps)
    critical_count = len(critical_gaps)
    
    ax.set_title(f'{title}\n覆盖率: {coverage_ratio:.3f}, 空洞: {gap_count} (关键: {critical_count})')


def test_coverage_validation():
    """测试覆盖验证功能"""
    print("=== 测试砖块覆盖完整性验证 ===")
    
    # 创建测试多边形
    test_polygon = create_complex_polygon()
    print(f"测试多边形顶点数: {len(test_polygon)}")
    
    # 测试参数
    test_params = {
        'tile_width': 250,
        'tile_height': 500,
        'gap': 2,
        'offset_x': 0,
        'offset_y': 0,
        'angle': 15,  # 使用旋转角度增加复杂性
        'clip_engine': 'pythonocc'
    }
    
    print(f"\n测试参数:")
    for key, value in test_params.items():
        print(f"  {key}: {value}")
    
    # 1. 生成原始布局（不自动修正）
    print(f"\n=== 第一步：生成原始布局 ===")
    
    # 临时禁用自动修正来测试验证器
    original_layout = simulate_layout(test_polygon, test_params)
    
    print(f"原始布局统计:")
    print(f"  完整砖块: {original_layout.get_full_tile_count()}")
    print(f"  裁切砖块: {original_layout.get_cut_tile_count()}")
    print(f"  总面积: {original_layout.total_area:.1f}")
    
    # 2. 验证覆盖情况（使用pythonocc-core引擎）
    print(f"\n=== 第二步：验证覆盖完整性 ===")
    
    validator = CoverageValidator(engine='pythonocc')
    validation_result = validator.validate_coverage(
        test_polygon, original_layout, 
        test_params['tile_width'], test_params['tile_height']
    )
    
    if validation_result['error']:
        print(f"❌ 验证失败: {validation_result['error']}")
        return False
    
    print(f"验证结果:")
    print(f"  覆盖率: {validation_result['coverage_ratio']:.4f}")
    print(f"  空洞数量: {len(validation_result['gaps'])}")
    print(f"  关键空洞: {len(validation_result.get('critical_gaps', []))}")
    print(f"  总空洞面积: {validation_result['total_gap_area']:.1f}")
    print(f"  是否完整: {'是' if validation_result['is_complete'] else '否'}")
    
    # 3. 自动修正覆盖
    print(f"\n=== 第三步：自动修正覆盖 ===")
    
    if not validation_result['is_complete']:
        fix_result = validator.auto_fix_coverage(
            test_polygon, original_layout,
            test_params['tile_width'], test_params['tile_height']
        )
        
        print(f"修正结果:")
        print(f"  成功: {'是' if fix_result['success'] else '否'}")
        print(f"  原始覆盖率: {fix_result['original_coverage']:.4f}")
        print(f"  最终覆盖率: {fix_result['final_coverage']:.4f}")
        print(f"  添加砖块: {fix_result['added_tiles']}")
        print(f"  消息: {fix_result['message']}")
        
        # 4. 重新验证
        print(f"\n=== 第四步：重新验证修正效果 ===")
        
        final_validation = validator.validate_coverage(
            test_polygon, original_layout,
            test_params['tile_width'], test_params['tile_height']
        )
        
        print(f"最终验证结果:")
        print(f"  覆盖率: {final_validation['coverage_ratio']:.4f}")
        print(f"  剩余空洞: {len(final_validation['gaps'])}")
        print(f"  剩余关键空洞: {len(final_validation.get('critical_gaps', []))}")
        print(f"  是否完整: {'是' if final_validation['is_complete'] else '否'}")
        
    else:
        print("✅ 原始布局已经完整，无需修正")
        final_validation = validation_result
    
    # 5. 可视化结果
    print(f"\n=== 第五步：生成可视化 ===")
    
    fig = visualize_coverage_analysis(
        test_polygon, original_layout, validation_result,
        "砖块覆盖完整性验证"
    )
    
    # 保存图片
    output_path = os.path.join(os.path.dirname(__file__), 'coverage_validation_test.png')
    fig.savefig(output_path, dpi=150, bbox_inches='tight')
    print(f"可视化结果已保存到: {output_path}")
    
    # 6. 评估修正效果
    print(f"\n=== 修正效果评估 ===")
    
    improvement = final_validation['coverage_ratio'] - validation_result['coverage_ratio']
    
    if final_validation['is_complete']:
        print("✅ 覆盖验证成功：所有区域都有砖块覆盖")
        print("✅ 优化算法的评分现在是准确的")
    elif improvement > 0.01:  # 覆盖率提升超过1%
        print(f"✅ 覆盖显著改善：提升了 {improvement:.3f} ({improvement*100:.1f}%)")
        print("✅ 大部分空洞已修正")
    elif improvement > 0:
        print(f"⚠️ 覆盖略有改善：提升了 {improvement:.3f} ({improvement*100:.1f}%)")
        print("⚠️ 仍有部分空洞未完全修正")
    else:
        print("❌ 覆盖修正无效果")
        print("❌ 需要进一步优化修正算法")
    
    return final_validation['is_complete']


def test_different_scenarios():
    """测试不同场景下的覆盖验证"""
    print("\n=== 测试不同场景的覆盖验证 ===")
    
    scenarios = [
        {
            'name': '简单矩形',
            'polygon': [(0, 0), (1000, 0), (1000, 800), (0, 800)],
            'params': {'tile_width': 200, 'tile_height': 400, 'angle': 0}
        },
        {
            'name': '带角度矩形',
            'polygon': [(0, 0), (1000, 0), (1000, 800), (0, 800)],
            'params': {'tile_width': 200, 'tile_height': 400, 'angle': 30}
        },
        {
            'name': '复杂多边形',
            'polygon': create_complex_polygon(),
            'params': {'tile_width': 300, 'tile_height': 600, 'angle': 0}
        }
    ]
    
    results = {}
    
    for scenario in scenarios:
        print(f"\n--- 测试场景：{scenario['name']} ---")
        
        params = {
            'gap': 2,
            'offset_x': 0,
            'offset_y': 0,
            'clip_engine': 'pythonocc',
            **scenario['params']
        }
        
        try:
            # 使用便捷函数进行验证和修正（使用pythonocc-core引擎）
            result = validate_and_fix_layout(
                scenario['polygon'], 
                simulate_layout(scenario['polygon'], params),
                params['tile_width'], 
                params['tile_height'],
                auto_fix=True,
                engine='pythonocc'
            )
            
            results[scenario['name']] = result
            
            print(f"  结果: {'成功' if result['success'] else '失败'}")
            if 'coverage_ratio' in result:
                print(f"  覆盖率: {result['coverage_ratio']:.3f}")
            if 'added_tiles' in result:
                print(f"  添加砖块: {result['added_tiles']}")
            print(f"  消息: {result['message']}")
            
        except Exception as e:
            print(f"  ❌ 场景测试失败: {e}")
            results[scenario['name']] = {'success': False, 'error': str(e)}
    
    return results


def main():
    """主测试函数"""
    print("砖块覆盖完整性验证器测试")
    print("=" * 50)
    
    # 测试1: 基本覆盖验证功能
    success1 = test_coverage_validation()
    
    # 测试2: 不同场景测试
    scenario_results = test_different_scenarios()
    
    print(f"\n" + "=" * 50)
    print("测试总结:")
    
    if success1:
        print("✅ 基本覆盖验证功能正常")
    else:
        print("❌ 基本覆盖验证功能异常")
    
    successful_scenarios = sum(1 for result in scenario_results.values() if result.get('success', False))
    total_scenarios = len(scenario_results)
    
    print(f"✅ 场景测试通过: {successful_scenarios}/{total_scenarios}")
    
    if success1 and successful_scenarios == total_scenarios:
        print("\n🎉 所有测试通过！覆盖验证器工作正常")
        print("现在优化算法的评分将更加准确，无需人工筛选")
    else:
        print("\n⚠️ 部分测试失败，需要进一步优化")


if __name__ == "__main__":
    main()
