# -*- coding: utf-8 -*-
"""
测试增强版多段线坐标提取的集成测试

这个脚本测试新增的增强版多段线坐标提取功能与现有系统的集成。
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'tile_optimizer'))

from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection
from tile_optimizer.tileopt.autocad_connector.operations.get_polyline_coordinates_enhanced import (
    _calculate_arc_points_from_bulge, test_enhanced_extraction
)


def test_arc_calculation():
    """测试圆弧计算算法"""
    print("=== 测试圆弧计算算法 ===")
    
    # 测试用例1：半圆弧 (bulge = 1.0)
    start_point = (0.0, 0.0)
    end_point = (10.0, 0.0)
    bulge = 1.0
    max_angle_rad = 0.174533  # 10度
    max_length = 100.0
    
    arc_points = _calculate_arc_points_from_bulge(start_point, end_point, bulge, max_angle_rad, max_length)
    
    print(f"半圆弧测试:")
    print(f"  起点: {start_point}, 终点: {end_point}, bulge: {bulge}")
    print(f"  生成点数: {len(arc_points)}")
    print(f"  前3个点: {arc_points[:3]}")
    print(f"  后3个点: {arc_points[-3:]}")
    
    # 验证起点和终点
    assert abs(arc_points[0][0] - start_point[0]) < 1e-6, "起点X坐标不匹配"
    assert abs(arc_points[0][1] - start_point[1]) < 1e-6, "起点Y坐标不匹配"
    assert abs(arc_points[-1][0] - end_point[0]) < 1e-6, "终点X坐标不匹配"
    assert abs(arc_points[-1][1] - end_point[1]) < 1e-6, "终点Y坐标不匹配"
    
    # 测试用例2：直线段 (bulge = 0.0)
    straight_points = _calculate_arc_points_from_bulge(start_point, end_point, 0.0, max_angle_rad, max_length)
    print(f"\n直线段测试:")
    print(f"  生成点数: {len(straight_points)} (应该是2)")
    print(f"  点列表: {straight_points}")
    
    assert len(straight_points) == 2, "直线段应该只有起点和终点"
    
    # 测试用例3：顺时针圆弧 (bulge = -0.5)
    clockwise_points = _calculate_arc_points_from_bulge(start_point, end_point, -0.5, max_angle_rad, max_length)
    print(f"\n顺时针圆弧测试:")
    print(f"  bulge: -0.5, 生成点数: {len(clockwise_points)}")
    print(f"  前3个点: {clockwise_points[:3]}")
    
    print("✓ 圆弧计算算法测试通过")


def test_manager_integration():
    """测试管理器集成（需要AutoCAD环境）"""
    print("\n=== 测试管理器集成 ===")
    
    try:
        # 创建连接管理器
        manager = AutoCADConnection()
        
        # 检查新方法是否存在
        assert hasattr(manager, 'get_polyline_coordinates_enhanced'), "管理器缺少增强版方法"
        print("✓ 管理器包含增强版多段线坐标提取方法")
        
        # 检查方法签名
        import inspect
        sig = inspect.signature(manager.get_polyline_coordinates_enhanced)
        params = list(sig.parameters.keys())
        expected_params = ['object_id', 'max_angle_deg', 'max_length']
        
        for param in expected_params:
            assert param in params, f"缺少参数: {param}"
        
        print("✓ 方法签名正确")
        print("注意：实际AutoCAD连接测试需要运行中的AutoCAD实例")
        
    except Exception as e:
        print(f"✗ 管理器集成测试失败: {e}")
        return False
    
    return True


def test_command_registration():
    """测试命令注册"""
    print("\n=== 测试命令注册 ===")
    
    try:
        from tile_optimizer.tileopt.autocad_connector.operations import COMMAND_MAP
        
        # 检查新命令是否已注册
        assert 'get_polyline_coordinates_enhanced' in COMMAND_MAP, "增强版命令未注册"
        print("✓ 增强版命令已成功注册到COMMAND_MAP")
        
        # 检查命令函数是否可调用
        enhanced_func = COMMAND_MAP['get_polyline_coordinates_enhanced']
        assert callable(enhanced_func), "注册的函数不可调用"
        print("✓ 注册的函数可调用")
        
        # 显示所有已注册的命令
        print(f"总共注册了 {len(COMMAND_MAP)} 个命令:")
        for cmd_name in sorted(COMMAND_MAP.keys()):
            print(f"  - {cmd_name}")
        
    except Exception as e:
        print(f"✗ 命令注册测试失败: {e}")
        return False
    
    return True


def compare_extraction_methods():
    """比较原版和增强版提取方法的差异"""
    print("\n=== 比较提取方法差异 ===")
    
    print("原版方法 (get_polyline_coordinates):")
    print("  - 只提取顶点坐标")
    print("  - 忽略bulge值")
    print("  - 圆弧段被简化为直线")
    print("  - 返回简单的坐标列表")
    
    print("\n增强版方法 (get_polyline_coordinates_enhanced):")
    print("  - 提取顶点并处理bulge值")
    print("  - 圆弧段自适应离散化")
    print("  - 保持几何精度")
    print("  - 返回详细的结果字典，包含元数据")
    print("  - 支持质量参数调节")
    
    print("\n建议使用场景:")
    print("  - 原版：简单应用，只需要顶点位置")
    print("  - 增强版：精确几何处理，需要完整曲线形状")


if __name__ == "__main__":
    print("增强版多段线坐标提取集成测试")
    print("=" * 60)
    
    try:
        # 测试圆弧计算
        test_arc_calculation()
        
        # 测试管理器集成
        manager_ok = test_manager_integration()
        
        # 测试命令注册
        command_ok = test_command_registration()
        
        # 比较方法差异
        compare_extraction_methods()
        
        print("\n" + "=" * 60)
        print("测试总结:")
        print(f"  ✓ 圆弧计算算法: 通过")
        print(f"  {'✓' if manager_ok else '✗'} 管理器集成: {'通过' if manager_ok else '失败'}")
        print(f"  {'✓' if command_ok else '✗'} 命令注册: {'通过' if command_ok else '失败'}")
        
        if manager_ok and command_ok:
            print("\n🎉 增强版多段线坐标提取功能已成功集成！")
            print("\n使用方法:")
            print("```python")
            print("from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection")
            print("")
            print("manager = AutoCADConnection()")
            print("result = manager.get_polyline_coordinates_enhanced(")
            print("    object_id=12345,")
            print("    max_angle_deg=10.0,  # 圆弧分段最大角度")
            print("    max_length=100.0     # 圆弧分段最大弦长")
            print(")")
            print("")
            print("if result['success']:")
            print("    points = result['data']  # 完整的几何点列表")
            print("    metadata = result['metadata']  # 处理信息")
            print("```")
        else:
            print("\n⚠️ 部分测试失败，请检查集成问题")
        
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
