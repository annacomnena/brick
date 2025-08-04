#!/usr/bin/env python3
"""
测试边缘砖块覆盖问题的修复效果

验证以下修改是否能解决边缘砖块缺失问题：
1. 降低最小面积阈值（1% → 0.1%）
2. 增加网格边界扩展（0.5 → 1.0倍砖块尺寸）
3. 改进点在多边形内的判断逻辑
4. 使用Shapely的contains方法进行更精确的完整性判断
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from tileopt.tiling_algorithms import simulate_layout
from tileopt.geometry_utils import polygon_bounds
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from typing import List, Tuple
import numpy as np


def create_test_polygon() -> List[Tuple[float, float]]:
    """创建一个测试多边形，包含一些尖锐的边缘"""
    return [
        (0.0, 0.0),
        (1000.0, 0.0),
        (1200.0, 200.0),
        (1000.0, 400.0),
        (1200.0, 600.0),
        (1000.0, 800.0),
        (800.0, 1000.0),
        (600.0, 800.0),
        (400.0, 1000.0),
        (200.0, 800.0),
        (0.0, 600.0),
        (-200.0, 400.0),
        (0.0, 200.0)
    ]


def visualize_layout(polygon: List[Tuple[float, float]], layout, title: str = "砖块布局"):
    """可视化砖块布局"""
    fig, ax = plt.subplots(1, 1, figsize=(12, 10))
    
    # 绘制多边形边界
    poly_x = [p[0] for p in polygon] + [polygon[0][0]]
    poly_y = [p[1] for p in polygon] + [polygon[0][1]]
    ax.plot(poly_x, poly_y, 'b-', linewidth=2, label='多边形边界')
    ax.fill(poly_x, poly_y, alpha=0.1, color='blue')
    
    # 绘制完整砖块
    full_count = 0
    for tile in layout.full_tiles:
        centroid = tile['centroid']
        angle = tile.get('angle', 0)
        
        # 创建矩形砖块
        width = layout.tile_width
        height = layout.tile_height
        
        # 简化：不考虑旋转，只绘制矩形
        rect = patches.Rectangle(
            (centroid[0] - width/2, centroid[1] - height/2),
            width, height,
            linewidth=1, edgecolor='green', facecolor='lightgreen', alpha=0.7
        )
        ax.add_patch(rect)
        full_count += 1
    
    # 绘制裁切砖块
    cut_count = 0
    for tile in layout.cut_tiles:
        if 'bounds' in tile and tile['bounds']:
            bounds = tile['bounds']
            if len(bounds) >= 3:
                # 绘制裁切后的多边形
                poly_patch = patches.Polygon(
                    bounds, closed=True,
                    linewidth=1, edgecolor='red', facecolor='lightcoral', alpha=0.7
                )
                ax.add_patch(poly_patch)
                cut_count += 1
    
    ax.set_xlim(min(poly_x) - 100, max(poly_x) + 100)
    ax.set_ylim(min(poly_y) - 100, max(poly_y) + 100)
    ax.set_aspect('equal')
    ax.grid(True, alpha=0.3)
    ax.legend()
    ax.set_title(f'{title}\n完整砖块: {full_count}, 裁切砖块: {cut_count}')
    
    return fig, full_count, cut_count


def test_edge_coverage():
    """测试边缘覆盖效果"""
    print("=== 测试边缘砖块覆盖修复效果 ===")
    
    # 创建测试多边形
    test_polygon = create_test_polygon()
    print(f"测试多边形顶点数: {len(test_polygon)}")
    
    # 计算多边形边界
    min_x, min_y, max_x, max_y = polygon_bounds(test_polygon)
    poly_area = abs((max_x - min_x) * (max_y - min_y))  # 近似面积
    print(f"多边形边界框: ({min_x:.1f}, {min_y:.1f}) - ({max_x:.1f}, {max_y:.1f})")
    print(f"边界框面积: {poly_area:.1f}")
    
    # 测试参数
    test_params = {
        'tile_width': 300,
        'tile_height': 600,
        'gap': 2,
        'offset_x': 0,
        'offset_y': 0,
        'angle': 0,
        'clip_engine': 'pythonocc'
    }
    
    print(f"\n测试参数:")
    for key, value in test_params.items():
        print(f"  {key}: {value}")
    
    # 执行布局模拟
    print(f"\n执行布局模拟...")
    try:
        layout = simulate_layout(test_polygon, test_params)
        
        # 统计结果
        full_tile_count = layout.get_full_tile_count()
        cut_tile_count = layout.get_cut_tile_count()
        total_area = layout.total_area
        
        print(f"\n=== 布局结果 ===")
        print(f"完整砖块数量: {full_tile_count}")
        print(f"裁切砖块数量: {cut_tile_count}")
        print(f"总砖块数量: {full_tile_count + cut_tile_count}")
        print(f"总覆盖面积: {total_area:.1f}")
        print(f"面积利用率: {(total_area / poly_area * 100):.2f}%")
        
        # 分析裁切砖块的面积分布
        if cut_tile_count > 0:
            cut_areas = [tile.get('area', 0) for tile in layout.cut_tiles if tile.get('area', 0) > 0]
            if cut_areas:
                min_cut_area = min(cut_areas)
                max_cut_area = max(cut_areas)
                avg_cut_area = sum(cut_areas) / len(cut_areas)
                full_tile_area = test_params['tile_width'] * test_params['tile_height']
                
                print(f"\n=== 裁切砖块分析 ===")
                print(f"最小裁切面积: {min_cut_area:.1f} ({min_cut_area/full_tile_area*100:.2f}%)")
                print(f"最大裁切面积: {max_cut_area:.1f} ({max_cut_area/full_tile_area*100:.2f}%)")
                print(f"平均裁切面积: {avg_cut_area:.1f} ({avg_cut_area/full_tile_area*100:.2f}%)")
                
                # 统计小面积砖块数量
                small_tiles = [area for area in cut_areas if area < full_tile_area * 0.01]  # <1%
                tiny_tiles = [area for area in cut_areas if area < full_tile_area * 0.001]  # <0.1%
                
                print(f"面积<1%的砖块: {len(small_tiles)}")
                print(f"面积<0.1%的砖块: {len(tiny_tiles)}")
        
        # 可视化结果
        print(f"\n生成可视化图表...")
        fig, full_count, cut_count = visualize_layout(
            test_polygon, layout, 
            "边缘覆盖修复测试"
        )
        
        # 保存图片
        output_path = os.path.join(os.path.dirname(__file__), 'edge_coverage_test.png')
        fig.savefig(output_path, dpi=150, bbox_inches='tight')
        print(f"可视化结果已保存到: {output_path}")
        
        # 检查是否有改善
        expected_min_tiles = poly_area / (test_params['tile_width'] * test_params['tile_height']) * 0.8
        actual_tiles = full_tile_count + cut_tile_count
        
        print(f"\n=== 覆盖评估 ===")
        print(f"期望最少砖块数: {expected_min_tiles:.1f}")
        print(f"实际砖块数: {actual_tiles}")
        
        if actual_tiles >= expected_min_tiles:
            print("✅ 边缘覆盖良好")
        else:
            print("⚠️  边缘覆盖可能不足")
        
        return True
        
    except Exception as e:
        print(f"❌ 布局模拟失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_different_engines():
    """测试不同引擎的边缘覆盖效果"""
    print("\n=== 对比不同引擎的边缘覆盖效果 ===")
    
    test_polygon = create_test_polygon()
    base_params = {
        'tile_width': 300,
        'tile_height': 600,
        'gap': 2,
        'offset_x': 0,
        'offset_y': 0,
        'angle': 0
    }
    
    engines = ['pythonocc', 'shapely', 'precise']
    results = {}
    
    for engine in engines:
        print(f"\n--- 测试 {engine} 引擎 ---")
        params = base_params.copy()
        params['clip_engine'] = engine
        
        try:
            layout = simulate_layout(test_polygon, params)
            full_count = layout.get_full_tile_count()
            cut_count = layout.get_cut_tile_count()
            total_area = layout.total_area
            
            results[engine] = {
                'full_tiles': full_count,
                'cut_tiles': cut_count,
                'total_tiles': full_count + cut_count,
                'total_area': total_area,
                'success': True
            }
            
            print(f"  完整砖块: {full_count}")
            print(f"  裁切砖块: {cut_count}")
            print(f"  总面积: {total_area:.1f}")
            
        except Exception as e:
            print(f"  ❌ {engine} 引擎失败: {e}")
            results[engine] = {'success': False, 'error': str(e)}
    
    # 对比结果
    print(f"\n=== 引擎对比结果 ===")
    successful_engines = [eng for eng, res in results.items() if res.get('success')]
    
    if len(successful_engines) > 1:
        for metric in ['total_tiles', 'cut_tiles', 'total_area']:
            print(f"\n{metric}:")
            for engine in successful_engines:
                value = results[engine][metric]
                print(f"  {engine}: {value}")
    
    return results


def main():
    """主测试函数"""
    print("边缘砖块覆盖修复效果测试")
    print("=" * 50)
    
    # 测试1: 基本边缘覆盖
    success1 = test_edge_coverage()
    
    # 测试2: 不同引擎对比
    results = test_different_engines()
    
    print(f"\n" + "=" * 50)
    if success1:
        print("✅ 边缘覆盖测试完成")
    else:
        print("❌ 边缘覆盖测试失败")
    
    print("请检查生成的可视化图片以验证边缘砖块是否正确生成")


if __name__ == "__main__":
    main()
