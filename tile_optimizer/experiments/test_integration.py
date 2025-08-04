#!/usr/bin/env python3
"""
几何库抽象层集成测试脚本

测试 tiling_algorithms.py 和 geometry_utils.py 中新增的统一几何函数，
验证 pythonocc 和 Shapely 引擎的集成效果和一致性。
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from tileopt.geometry_utils import (
    is_point_in_poly_unified, polygon_area_unified, 
    polygon_bounds_unified, rotate_polygon_unified
)
from tileopt.tiling_algorithms import clip_edge_tile
from tileopt.grid_generator import GridCell
import traceback
import math


def test_unified_geometry_functions():
    """测试统一几何函数"""
    print("=== 测试统一几何函数 ===")
    
    # 定义测试多边形
    test_polygon = [
        (0.0, 0.0),
        (10.0, 0.0),
        (10.0, 5.0),
        (0.0, 5.0)
    ]
    
    engines = ['shapely', 'pythonocc']
    
    for engine in engines:
        try:
            print(f"\n--- 测试 {engine} 引擎 ---")
            
            # 测试点包含判断
            test_point = (5.0, 2.5)
            contains = is_point_in_poly_unified(test_point[0], test_point[1], test_polygon, engine)
            print(f"✓ 点包含判断: 点 {test_point} 在多边形内 = {contains}")
            
            # 测试面积计算
            area = polygon_area_unified(test_polygon, engine=engine)
            print(f"✓ 面积计算: {area:.2f}")
            
            # 测试边界框计算
            bounds = polygon_bounds_unified(test_polygon, engine=engine)
            print(f"✓ 边界框: {bounds}")
            
            # 测试多边形旋转
            rotated = rotate_polygon_unified(test_polygon, math.pi/4, engine=engine)
            print(f"✓ 旋转后顶点数: {len(rotated)}")
            
        except Exception as e:
            print(f"✗ {engine} 引擎测试失败: {e}")
            traceback.print_exc()


def test_clipping_engines():
    """测试不同裁切引擎"""
    print("\n=== 测试裁切引擎 ===")
    
    # 创建测试砖块
    cell = GridCell(
        bounds=[(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)],
        centroid=(1.0, 0.5),
        width=2.0,
        height=1.0,
        angle=0.0
    )
    
    # 创建裁切多边形
    clip_polygon = [
        (1.0, -0.5),
        (3.0, -0.5),
        (3.0, 1.5),
        (1.0, 1.5)
    ]
    
    engines = ['pythonocc', 'precise', 'shapely']
    
    for engine in engines:
        try:
            print(f"\n--- 测试 {engine} 裁切引擎 ---")
            
            result = clip_edge_tile(cell, clip_polygon, engine=engine)
            
            if result:
                print(f"✓ 裁切成功:")
                print(f"  - 面积: {result['area']:.6f}")
                print(f"  - 裁切比例: {result['cut_ratio']:.4f}")
                print(f"  - 顶点数: {len(result['bounds'])}")
                print(f"  - 类型: {result['type']}")
            else:
                print(f"✗ 裁切结果为空")
                
        except Exception as e:
            print(f"✗ {engine} 裁切引擎测试失败: {e}")
            traceback.print_exc()


def test_precision_comparison():
    """测试精度对比"""
    print("\n=== 测试精度对比 ===")
    
    # 创建一个复杂的多边形进行精度测试
    complex_polygon = [
        (0.0, 0.0),
        (5.0, 0.0),
        (5.0, 3.0),
        (3.0, 3.0),
        (3.0, 2.0),
        (2.0, 2.0),
        (2.0, 3.0),
        (0.0, 3.0)
    ]
    
    engines = ['shapely', 'pythonocc']
    results = {}
    
    for engine in engines:
        try:
            # 计算面积
            area = polygon_area_unified(complex_polygon, engine=engine)
            
            # 计算边界框
            bounds = polygon_bounds_unified(complex_polygon, engine=engine)
            
            # 测试点包含
            test_points = [(1.0, 1.0), (2.5, 2.5), (4.0, 1.5)]
            contains_results = []
            for point in test_points:
                contains = is_point_in_poly_unified(point[0], point[1], complex_polygon, engine)
                contains_results.append(contains)
            
            results[engine] = {
                'area': area,
                'bounds': bounds,
                'contains': contains_results
            }
            
            print(f"✓ {engine}: 面积={area:.6f}, 边界框={bounds}")
            
        except Exception as e:
            print(f"✗ {engine} 精度测试失败: {e}")
    
    # 比较结果
    if len(results) >= 2:
        engines_list = list(results.keys())
        engine1, engine2 = engines_list[0], engines_list[1]
        
        area_diff = abs(results[engine1]['area'] - results[engine2]['area'])
        print(f"\n精度对比:")
        print(f"面积差异: {area_diff:.2e}")
        
        if area_diff < 1e-6:
            print("✓ 面积计算精度一致")
        else:
            print("⚠ 面积计算存在精度差异")


def test_error_handling():
    """测试错误处理"""
    print("\n=== 测试错误处理 ===")
    
    # 测试无效输入
    try:
        # 空多边形
        result = polygon_area_unified([], engine='pythonocc')
        print("✗ 应该抛出异常但没有")
    except ValueError as e:
        print(f"✓ 正确处理空多边形: {e}")
    
    try:
        # 无效点
        result = is_point_in_poly_unified(float('inf'), 0.0, [(0,0), (1,0), (1,1)], engine='pythonocc')
        print("✗ 应该抛出异常但没有")
    except ValueError as e:
        print(f"✓ 正确处理无效点: {e}")
    
    # 测试引擎回退
    try:
        # 使用不存在的引擎，应该回退到默认行为
        polygon = [(0,0), (1,0), (1,1), (0,1)]
        area = polygon_area_unified(polygon, engine='nonexistent')
        print(f"✓ 引擎回退成功，面积: {area}")
    except Exception as e:
        print(f"⚠ 引擎回退可能有问题: {e}")


def test_performance_comparison():
    """测试性能对比"""
    print("\n=== 测试性能对比 ===")
    
    import time
    
    # 创建一个较大的多边形
    n_points = 100
    large_polygon = []
    for i in range(n_points):
        angle = 2 * math.pi * i / n_points
        x = 10 * math.cos(angle)
        y = 10 * math.sin(angle)
        large_polygon.append((x, y))
    
    engines = ['shapely', 'pythonocc']
    
    for engine in engines:
        try:
            start_time = time.time()
            
            # 执行多次操作
            for _ in range(100):
                area = polygon_area_unified(large_polygon, engine=engine)
                bounds = polygon_bounds_unified(large_polygon, engine=engine)
                contains = is_point_in_poly_unified(0.0, 0.0, large_polygon, engine=engine)
            
            end_time = time.time()
            elapsed = end_time - start_time
            
            print(f"✓ {engine}: 100次操作耗时 {elapsed:.4f}秒")
            
        except Exception as e:
            print(f"✗ {engine} 性能测试失败: {e}")


def main():
    """主测试函数"""
    print("几何库抽象层集成测试")
    print("=" * 60)
    
    try:
        # 执行所有测试
        test_unified_geometry_functions()
        test_clipping_engines()
        test_precision_comparison()
        test_error_handling()
        test_performance_comparison()
        
        print("\n" + "=" * 60)
        print("🎉 几何库抽象层集成测试完成！")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
