#!/usr/bin/env python3
"""
pythonocc-core 基础功能验证脚本

验证 pythonocc-core 的安装和基本几何操作功能：
1. 创建基本几何体（点、线、多边形）
2. 执行布尔运算（交集、并集、差集）
3. 测试精度和稳定性
"""

import sys
import traceback
from typing import List, Tuple

sys.path.append(r'D:\Software\Anaconda\envs\brick\Lib\site-packages\OCC\Core')

def test_basic_imports():
    """测试基础模块导入"""
    print("=== 测试 pythonocc-core 基础导入 ===")
    
    try:
        # 核心几何模块
        from OCC.Core.gp import gp_Pnt, gp_Vec, gp_Dir
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Common, BRepAlgoAPI_Fuse
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.BRepGProp import BRepGProp_Face
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
        
        print("✓ 核心几何模块导入成功")
        return True
        
    except ImportError as e:
        print(f"✗ 导入失败: {e}")
        return False

def test_create_basic_shapes():
    """测试创建基本几何形状"""
    print("\n=== 测试创建基本几何形状 ===")
    
    try:
        # 修改:from OCC.Core import gp_Pnt, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        
        # 创建矩形的四个顶点
        points = [
            gp_Pnt(0.0, 0.0, 0.0),
            gp_Pnt(10.0, 0.0, 0.0),
            gp_Pnt(10.0, 5.0, 0.0),
            gp_Pnt(0.0, 5.0, 0.0)
        ]
        
        # 创建多边形边界
        polygon_builder = BRepBuilderAPI_MakePolygon()
        for point in points:
            polygon_builder.Add(point)
        polygon_builder.Close()  # 闭合多边形
        
        if not polygon_builder.IsDone():
            raise RuntimeError("多边形创建失败")
        
        wire = polygon_builder.Wire()
        
        # 创建面
        face_builder = BRepBuilderAPI_MakeFace(wire)
        if not face_builder.IsDone():
            raise RuntimeError("面创建失败")
        
        face = face_builder.Face()
        print("✓ 成功创建矩形面")
        
        return face
        
    except Exception as e:
        print(f"✗ 几何形状创建失败: {e}")
        traceback.print_exc()
        return None

def test_boolean_operations():
    """测试布尔运算"""
    print("\n=== 测试布尔运算 ===")
    
    try:
        # 修改:from OCC.Core import gp_Pnt, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        # 修改:from OCC.Core import BRepAlgoAPI_Common
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
        
        # 创建第一个矩形 (0,0) 到 (10,5)
        rect1_points = [
            gp_Pnt(0.0, 0.0, 0.0),
            gp_Pnt(10.0, 0.0, 0.0),
            gp_Pnt(10.0, 5.0, 0.0),
            gp_Pnt(0.0, 5.0, 0.0)
        ]
        
        polygon1 = BRepBuilderAPI_MakePolygon()
        for point in rect1_points:
            polygon1.Add(point)
        polygon1.Close()
        face1 = BRepBuilderAPI_MakeFace(polygon1.Wire()).Face()
        
        # 创建第二个矩形 (5,2) 到 (15,7) - 与第一个有重叠
        rect2_points = [
            gp_Pnt(5.0, 2.0, 0.0),
            gp_Pnt(15.0, 2.0, 0.0),
            gp_Pnt(15.0, 7.0, 0.0),
            gp_Pnt(5.0, 7.0, 0.0)
        ]
        
        polygon2 = BRepBuilderAPI_MakePolygon()
        for point in rect2_points:
            polygon2.Add(point)
        polygon2.Close()
        face2 = BRepBuilderAPI_MakeFace(polygon2.Wire()).Face()
        
        # 计算交集
        intersection = BRepAlgoAPI_Common(face1, face2)
        intersection.Build()
        
        if not intersection.IsDone():
            raise RuntimeError("布尔运算失败")
        
        result = intersection.Shape()
        print("✓ 成功执行布尔交集运算")
        
        return result
        
    except Exception as e:
        print(f"✗ 布尔运算失败: {e}")
        traceback.print_exc()
        return None

def test_area_calculation():
    """测试面积计算"""
    print("\n=== 测试面积计算 ===")
    
    try:
        # 修改:from OCC.Core import gp_Pnt, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        # 修改:from OCC.Core import GProp_GProps, BRepGProp_Face
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
        
        # 创建一个已知面积的矩形 10x5 = 50
        points = [
            gp_Pnt(0.0, 0.0, 0.0),
            gp_Pnt(10.0, 0.0, 0.0),
            gp_Pnt(10.0, 5.0, 0.0),
            gp_Pnt(0.0, 5.0, 0.0)
        ]
        
        polygon = BRepBuilderAPI_MakePolygon()
        for point in points:
            polygon.Add(point)
        polygon.Close()
        face = BRepBuilderAPI_MakeFace(polygon.Wire()).Face()
        
        # 计算面积
        props = GProp_GProps()
        brepgprop_SurfaceProperties(face, props)
        area = props.Mass()
        
        expected_area = 50.0
        tolerance = 1e-6
        
        if abs(area - expected_area) < tolerance:
            print(f"✓ 面积计算正确: {area} (期望: {expected_area})")
            return True
        else:
            print(f"✗ 面积计算错误: {area} (期望: {expected_area})")
            return False
            
    except Exception as e:
        print(f"✗ 面积计算失败: {e}")
        traceback.print_exc()
        return False

def test_precision_comparison():
    """测试精度对比"""
    print("\n=== 测试精度对比 ===")
    
    try:
        # 测试一个可能导致精度问题的场景
        # 修改:from OCC.Core import gp_Pnt, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
        # 修改:from OCC.Core import BRepAlgoAPI_Common, GProp_GProps, BRepGProp_Face
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.BRepGProp import brepgprop_SurfaceProperties
        
        # 创建两个几乎重叠但有微小偏移的矩形
        epsilon = 1e-10  # 非常小的偏移
        
        rect1_points = [
            gp_Pnt(0.0, 0.0, 0.0),
            gp_Pnt(1.0, 0.0, 0.0),
            gp_Pnt(1.0, 1.0, 0.0),
            gp_Pnt(0.0, 1.0, 0.0)
        ]
        
        rect2_points = [
            gp_Pnt(epsilon, epsilon, 0.0),
            gp_Pnt(1.0 + epsilon, epsilon, 0.0),
            gp_Pnt(1.0 + epsilon, 1.0 + epsilon, 0.0),
            gp_Pnt(epsilon, 1.0 + epsilon, 0.0)
        ]
        
        # 创建两个面
        polygon1 = BRepBuilderAPI_MakePolygon()
        for point in rect1_points:
            polygon1.Add(point)
        polygon1.Close()
        face1 = BRepBuilderAPI_MakeFace(polygon1.Wire()).Face()
        
        polygon2 = BRepBuilderAPI_MakePolygon()
        for point in rect2_points:
            polygon2.Add(point)
        polygon2.Close()
        face2 = BRepBuilderAPI_MakeFace(polygon2.Wire()).Face()
        
        # 计算交集
        intersection = BRepAlgoAPI_Common(face1, face2)
        intersection.Build()
        
        if intersection.IsDone():
            result = intersection.Shape()
            props = GProp_GProps()
            brepgprop_SurfaceProperties(result, props)
            area = props.Mass()
            print(f"✓ 高精度布尔运算成功，交集面积: {area}")
            return True
        else:
            print("✗ 高精度布尔运算失败")
            return False
            
    except Exception as e:
        print(f"✗ 精度测试失败: {e}")
        traceback.print_exc()
        return False

def main():
    """主测试函数"""
    print("pythonocc-core 基础功能验证")
    print("=" * 50)
    
    results = []
    
    # 执行所有测试
    results.append(("基础导入", test_basic_imports()))
    
    if results[0][1]:  # 只有导入成功才继续其他测试
        results.append(("创建几何形状", test_create_basic_shapes() is not None))
        results.append(("布尔运算", test_boolean_operations() is not None))
        results.append(("面积计算", test_area_calculation()))
        results.append(("精度测试", test_precision_comparison()))
    
    # 输出测试结果
    print("\n" + "=" * 50)
    print("测试结果汇总:")
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"  {test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\n总计: {passed}/{total} 项测试通过")
    
    if passed == total:
        print("🎉 所有测试通过！pythonocc-core 环境配置正确。")
        return True
    else:
        print("⚠️  部分测试失败，请检查 pythonocc-core 安装。")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)