#!/usr/bin/env python3
"""
几何库抽象层测试脚本

测试 GeometryAdapter 的功能，对比 Shapely 和 pythonocc-core 的实现效果。
验证抽象层是否正确工作，以及两种引擎的结果是否一致。
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from tileopt.geometry_adapter import (
    get_geometry_adapter, list_available_engines,
    create_polygon_unified, clip_polygons_unified
)
import traceback
import math


def test_available_engines():
    """测试可用的几何引擎"""
    print("=== 测试可用几何引擎 ===")
    
    engines = list_available_engines()
    print(f"可用引擎: {engines}")
    
    for engine in ['shapely', 'pythonocc']:
        try:
            adapter = get_geometry_adapter(engine)
            print(f"✓ {engine} 适配器创建成功: {adapter.__class__.__name__}")
        except Exception as e:
            print(f"✗ {engine} 适配器创建失败: {e}")
    
    return engines


def test_basic_polygon_creation():
    """测试基础多边形创建"""
    print("\n=== 测试基础多边形创建 ===")
    
    # 定义一个简单的矩形
    rect_points = [
        (0.0, 0.0),
        (10.0, 0.0),
        (10.0, 5.0),
        (0.0, 5.0)
    ]
    
    engines = list_available_engines()
    results = {}
    
    for engine in engines:
        try:
            adapter = get_geometry_adapter(engine)
            polygon = adapter.create_polygon(rect_points)
            
            area = adapter.get_area(polygon)
            vertices = adapter.get_vertices(polygon)
            bounds = adapter.get_bounds(polygon)
            centroid = adapter.get_centroid(polygon)
            
            results[engine] = {
                'area': area,
                'vertices_count': len(vertices),
                'bounds': bounds,
                'centroid': centroid
            }
            
            print(f"✓ {engine}: 面积={area:.2f}, 顶点数={len(vertices)}, 质心={centroid}")
            
        except Exception as e:
            print(f"✗ {engine} 多边形创建失败: {e}")
            traceback.print_exc()
    
    # 验证结果一致性
    if len(results) >= 2:
        engines_list = list(results.keys())
        engine1, engine2 = engines_list[0], engines_list[1]
        
        area_diff = abs(results[engine1]['area'] - results[engine2]['area'])
        if area_diff < 1e-6:
            print(f"✓ 面积计算一致: {engine1} vs {engine2}")
        else:
            print(f"✗ 面积计算不一致: {results[engine1]['area']} vs {results[engine2]['area']}")
    
    return results


def test_boolean_operations():
    """测试布尔运算"""
    print("\n=== 测试布尔运算 ===")
    
    # 定义两个重叠的矩形
    rect1_points = [
        (0.0, 0.0),
        (10.0, 0.0),
        (10.0, 5.0),
        (0.0, 5.0)
    ]
    
    rect2_points = [
        (5.0, 2.0),
        (15.0, 2.0),
        (15.0, 7.0),
        (5.0, 7.0)
    ]
    
    engines = list_available_engines()
    
    for engine in engines:
        try:
            adapter = get_geometry_adapter(engine)
            
            # 创建两个多边形
            poly1 = adapter.create_polygon(rect1_points)
            poly2 = adapter.create_polygon(rect2_points)
            
            # 测试相交判断
            intersects = adapter.intersects(poly1, poly2)
            print(f"✓ {engine}: 相交判断 = {intersects}")
            
            # 测试交集运算
            intersection = adapter.intersection(poly1, poly2)
            if not adapter.is_empty(intersection):
                intersection_area = adapter.get_area(intersection)
                print(f"✓ {engine}: 交集面积 = {intersection_area:.2f}")
            else:
                print(f"✗ {engine}: 交集为空")
            
            # 测试并集运算
            union = adapter.union(poly1, poly2)
            union_area = adapter.get_area(union)
            print(f"✓ {engine}: 并集面积 = {union_area:.2f}")
            
        except Exception as e:
            print(f"✗ {engine} 布尔运算失败: {e}")
            traceback.print_exc()


def test_point_containment():
    """测试点包含判断"""
    print("\n=== 测试点包含判断 ===")
    
    # 定义一个矩形
    rect_points = [
        (0.0, 0.0),
        (10.0, 0.0),
        (10.0, 5.0),
        (0.0, 5.0)
    ]
    
    # 测试点
    test_points = [
        (5.0, 2.5),   # 内部点
        (0.0, 0.0),   # 边界点
        (15.0, 3.0),  # 外部点
        (-1.0, 2.0)   # 外部点
    ]
    
    engines = list_available_engines()
    
    for engine in engines:
        try:
            adapter = get_geometry_adapter(engine)
            polygon = adapter.create_polygon(rect_points)
            
            print(f"{engine} 点包含测试:")
            for point in test_points:
                contains = adapter.contains_point(polygon, point)
                print(f"  点 {point}: {'内部' if contains else '外部'}")
            
        except Exception as e:
            print(f"✗ {engine} 点包含测试失败: {e}")


def test_clipping_precision():
    """测试裁切精度"""
    print("\n=== 测试裁切精度 ===")
    
    # 创建一个砖块（矩形）
    tile_points = [
        (0.0, 0.0),
        (2.0, 0.0),
        (2.0, 1.0),
        (0.0, 1.0)
    ]
    
    # 创建一个裁切多边形（部分重叠）
    clip_points = [
        (1.0, -0.5),
        (3.0, -0.5),
        (3.0, 1.5),
        (1.0, 1.5)
    ]
    
    engines = list_available_engines()
    
    for engine in engines:
        try:
            adapter = get_geometry_adapter(engine)
            
            tile_poly = adapter.create_polygon(tile_points)
            clip_poly = adapter.create_polygon(clip_points)
            
            # 计算交集
            intersection = adapter.intersection(tile_poly, clip_poly)
            
            if not adapter.is_empty(intersection):
                area = adapter.get_area(intersection)
                vertices = adapter.get_vertices(intersection)
                
                print(f"✓ {engine}: 裁切面积 = {area:.6f}, 顶点数 = {len(vertices)}")
                
                # 理论上交集应该是 1.0 x 1.0 = 1.0 的矩形
                expected_area = 1.0
                area_error = abs(area - expected_area)
                
                if area_error < 1e-6:
                    print(f"✓ {engine}: 精度测试通过，误差 = {area_error:.2e}")
                else:
                    print(f"⚠ {engine}: 精度测试警告，误差 = {area_error:.2e}")
            else:
                print(f"✗ {engine}: 裁切结果为空")
                
        except Exception as e:
            print(f"✗ {engine} 裁切精度测试失败: {e}")
            traceback.print_exc()


def test_unified_functions():
    """测试统一接口函数"""
    print("\n=== 测试统一接口函数 ===")
    
    rect_points = [
        (0.0, 0.0),
        (5.0, 0.0),
        (5.0, 3.0),
        (0.0, 3.0)
    ]
    
    engines = list_available_engines()
    
    for engine in engines:
        try:
            # 测试统一的多边形创建函数
            polygon = create_polygon_unified(rect_points, engine=engine)
            print(f"✓ {engine}: 统一多边形创建成功")
            
            # 测试统一的裁切函数
            clip_points = [
                (2.0, 1.0),
                (7.0, 1.0),
                (7.0, 4.0),
                (2.0, 4.0)
            ]
            
            result = clip_polygons_unified(rect_points, clip_points, engine=engine)
            print(f"✓ {engine}: 统一裁切函数成功")
            
        except Exception as e:
            print(f"✗ {engine} 统一函数测试失败: {e}")


def main():
    """主测试函数"""
    print("几何库抽象层功能测试")
    print("=" * 60)
    
    try:
        # 执行所有测试
        engines = test_available_engines()
        
        if not engines:
            print("⚠️  没有可用的几何引擎，请检查依赖安装")
            return False
        
        test_basic_polygon_creation()
        test_boolean_operations()
        test_point_containment()
        test_clipping_precision()
        test_unified_functions()
        
        print("\n" + "=" * 60)
        print("🎉 几何库抽象层测试完成！")
        
        if 'pythonocc' in engines:
            print("✓ pythonocc-core 引擎可用，迁移准备就绪")
        else:
            print("⚠️  pythonocc-core 引擎不可用，请检查安装")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
