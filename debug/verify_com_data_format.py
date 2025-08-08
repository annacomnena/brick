#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
用于验证AutoCAD COM接口返回的bulge数据格式的测试脚本

这个脚本可以帮助我们确认COM接口实际返回的数据结构，
以便更好地处理和转换这些数据。
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'tile_optimizer'))

# 模拟AutoCAD COM对象返回的数据结构
class MockAutoCADPolyline:
    """模拟AutoCAD多段线COM对象"""
    
    def __init__(self, vertices_2d=None, bulges=None, closed=True):
        self.ObjectName = "AcDbPolyline"
        self.Layer = "0"
        self.Color = 7
        self.Linetype = "Continuous"
        self.Closed = closed
        
        # 构造坐标数组（2D坐标）
        if vertices_2d is None:
            # 默认构造一个简单的带圆弧的多段线
            vertices_2d = [
                (0.0, 0.0),    # 顶点0
                (10.0, 0.0),   # 顶点1 - 直线段
                (20.0, 10.0),  # 顶点2 - 圆弧段
                (30.0, 10.0)   # 顶点3 - 直线段
            ]
            bulges = [0.0, 1.0, 0.0, 0.0]  # 第2段是半圆
        
        self._vertices_2d = vertices_2d
        self._bulges = bulges or [0.0] * len(vertices_2d)
        
        # 构造COM接口返回的坐标数组格式
        self.Coordinates = []
        for x, y in vertices_2d:
            self.Coordinates.extend([x, y])
    
    def GetBulge(self, index):
        """模拟COM接口的GetBulge方法"""
        if 0 <= index < len(self._bulges):
            return self._bulges[index]
        return 0.0

def simulate_com_data_extraction():
    """
    模拟从COM接口提取数据的过程
    这个函数展示了实际COM接口返回的数据格式
    """
    print("=== 模拟COM接口数据提取 ===\n")
    
    # 创建模拟的COM对象
    mock_polyline = MockAutoCADPolyline()
    
    # 模拟COM接口返回的原始数据
    com_data = {
        'ObjectName': mock_polyline.ObjectName,
        'Layer': mock_polyline.Layer,
        'Color': mock_polyline.Color,
        'Linetype': mock_polyline.Linetype,
        'Closed': mock_polyline.Closed,
        'Coordinates': list(mock_polyline.Coordinates)  # COM返回的坐标数组
    }
    
    print("1. COM接口直接返回的数据:")
    print(f"   对象类型: {com_data['ObjectName']}")
    print(f"   图层: {com_data['Layer']}")
    print(f"   颜色: {com_data['Color']}")
    print(f"   线型: {com_data['Linetype']}")
    print(f"   是否闭合: {com_data['Closed']}")
    print(f"   坐标数组: {com_data['Coordinates']}")
    print(f"   坐标数组长度: {len(com_data['Coordinates'])}")
    
    # 模拟提取顶点坐标
    coords = com_data['Coordinates']
    vertices = []
    
    # 处理2D坐标（成对出现）
    if len(coords) % 2 == 0:
        for i in range(0, len(coords), 2):
            vertices.append((coords[i], coords[i+1], 0.0))  # 补充Z坐标
    
    print(f"\n2. 解析后的顶点坐标:")
    for i, vertex in enumerate(vertices):
        print(f"   顶点{i}: ({vertex[0]}, {vertex[1]}, {vertex[2]})")
    
    # 模拟提取bulge值
    bulges = []
    vertex_count = len(vertices)
    segment_count = vertex_count if com_data['Closed'] else vertex_count - 1
    
    print(f"\n3. Bulge值提取:")
    print(f"   顶点数: {vertex_count}")
    print(f"   线段数: {segment_count}")
    
    for i in range(segment_count):
        try:
            bulge = mock_polyline.GetBulge(i)
            bulges.append(float(bulge))
            segment_type = "圆弧段" if abs(bulge) > 1e-10 else "直线段"
            print(f"   段{i}: bulge={bulge:.4f} ({segment_type})")
        except Exception as e:
            print(f"   段{i}: 无法获取bulge值 - {e}")
            bulges.append(0.0)  # 默认为直线段
    
    # 构造最终返回的数据结构
    result_data = {
        'vertices': vertices,
        'bulges': bulges,
        'closed': com_data['Closed'],
        'layer': com_data['Layer'],
        'color': com_data['Color'],
        'linetype': com_data['Linetype']
    }
    
    print(f"\n4. 最终返回的数据结构:")
    print(f"   vertices: {result_data['vertices']}")
    print(f"   bulges: {result_data['bulges']}")
    print(f"   closed: {result_data['closed']}")
    print(f"   layer: {result_data['layer']}")
    print(f"   color: {result_data['color']}")
    print(f"   linetype: {result_data['linetype']}")
    
    return result_data

def analyze_data_conversion():
    """分析数据转换过程中的关键点"""
    print("\n=== 数据转换分析 ===\n")
    
    print("1. 坐标系统:")
    print("   - COM接口返回: WCS坐标系统")
    print("   - 数据类型: 2D坐标为成对的[x,y]值，存储在单个数组中")
    print("   - Z坐标: 对于2D多段线，通常需要手动补充Z=0.0")
    
    print("\n2. Bulge值处理:")
    print("   - 每个线段对应一个bulge值")
    print("   - 闭合多段线: 段数 = 顶点数")
    print("   - 开放多段线: 段数 = 顶点数 - 1")
    print("   - 直线段: bulge = 0.0")
    print("   - 圆弧段: bulge = tan(包含角/4)")
    print("   - 方向: bulge > 0 表示逆时针，bulge < 0 表示顺时针")
    
    print("\n3. 可能的问题点:")
    print("   - 坐标数组长度异常")
    print("   - 不支持GetBulge方法的对象类型")
    print("   - 3D多段线的坐标处理")
    print("   - 单位转换（米/厘米/像素）")
    print("   - 闭合状态的判断")

def demonstrate_problem_scenarios():
    """演示可能的问题场景"""
    print("\n=== 问题场景演示 ===\n")
    
    # 场景1: 3D多段线
    print("1. 3D多段线场景:")
    coords_3d = [0.0, 0.0, 0.0, 10.0, 0.0, 5.0, 20.0, 10.0, 3.0]  # XYZXYZXYZ
    if len(coords_3d) % 3 == 0:
        vertices_3d = []
        for i in range(0, len(coords_3d), 3):
            vertices_3d.append((coords_3d[i], coords_3d[i+1], coords_3d[i+2]))
        print(f"   3D坐标解析: {vertices_3d}")
    
    # 场景2: 不支持bulge的对象
    print("\n2. 不支持bulge的对象:")
    class Mock3DPolyline:
        def __init__(self):
            self.ObjectName = "AcDb3dPolyline"
            self.Coordinates = [0.0, 0.0, 0.0, 10.0, 0.0, 0.0, 20.0, 10.0, 0.0]
        
        # 注意：没有GetBulge方法
    
    mock_3d = Mock3DPolyline()
    supports_bulge = hasattr(mock_3d, 'GetBulge')
    print(f"   对象类型: {mock_3d.ObjectName}")
    print(f"   支持bulge: {supports_bulge}")
    print(f"   处理方式: 默认所有段为直线段(bulge=0.0)")
    
    # 场景3: 坐标数组长度异常
    print("\n3. 坐标数组长度异常:")
    coords_odd = [0.0, 0.0, 10.0, 0.0, 20.0]  # 奇数个元素
    print(f"   异常坐标数组: {coords_odd}")
    if len(coords_odd) % 2 != 0:
        fixed_coords = coords_odd[:len(coords_odd) - (len(coords_odd) % 2)]
        print(f"   修正后坐标数组: {fixed_coords}")

if __name__ == "__main__":
    print("AutoCAD COM接口数据格式验证脚本")
    print("=" * 50)
    
    # 模拟数据提取
    extracted_data = simulate_com_data_extraction()
    
    # 分析转换过程
    analyze_data_conversion()
    
    # 演示问题场景
    demonstrate_problem_scenarios()
    
    print("\n" + "=" * 50)
    print("总结:")
    print("1. COM接口返回的数据格式是可预测的")
    print("2. 需要特别处理坐标系统和bulge值")
    print("3. 必须考虑异常情况和兼容性问题")
    print("4. 单元测试有助于验证数据处理逻辑")