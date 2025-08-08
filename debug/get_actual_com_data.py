#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
直接调用AutoCAD连接器获取实际COM数据的脚本

这个脚本将连接到正在运行的AutoCAD实例，
获取当前选中的对象，并打印出实际的COM接口返回数据。
"""

import sys
import os
import json

# 添加项目路径
project_root = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, project_root)

def get_actual_com_data():
    """获取实际的COM数据"""
    try:
        print("=== 连接到AutoCAD并获取实际数据 ===\n")
        
        # 导入AutoCAD连接器
        from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection
        
        # 创建连接实例
        acad_conn = AutoCADConnection()
        
        # 检查连接状态
        print("1. 检查AutoCAD连接状态...")
        if not acad_conn.is_connected():
            print("   尝试连接到AutoCAD...")
            # 尝试使用默认的AutoCAD ProgID连接
            connect_result = acad_conn.connect('AutoCAD.Application')
            if not connect_result:
                print(f"   连接失败")
                return False
            print("   连接成功!")
        else:
            print("   已连接到AutoCAD")
        
        # 获取活动选择集
        print("\n2. 获取活动选择集...")
        selection_result = acad_conn.get_active_selection()
        
        if not selection_result:
            print(f"   获取选择集失败")
            return False
        
        selection_data = selection_result.get('data', []) if isinstance(selection_result, dict) else []
        if not selection_data:
            print("   没有选中的对象，请在AutoCAD中选择一个多段线对象")
            return False
        
        print(f"   找到 {len(selection_data)} 个选中的对象")
        selected_obj = selection_data[0]  # 获取第一个选中的对象
        print(f"   选中对象ID: {selected_obj.get('object_id')}")
        print(f"   对象类型: {selected_obj.get('object_type')}")
        
        # 获取对象ID
        object_id = selected_obj.get('object_id')
        if not object_id:
            print("   无法获取对象ID")
            return False
        
        # 使用bulge模式获取多段线数据
        print("\n3. 使用bulge模式获取多段线数据...")
        bulge_result = acad_conn.get_polyline_bulge_data(object_id=object_id)
        
        print(f"   操作成功: {bulge_result.get('success') if isinstance(bulge_result, dict) else bulge_result}")
        if isinstance(bulge_result, dict) and not bulge_result.get('success'):
            print(f"   错误信息: {bulge_result.get('error')}")
            if 'details' in bulge_result:
                print(f"   详细信息: {bulge_result.get('details')}")
            return False
        
        if not isinstance(bulge_result, dict):
            print("   无法获取bulge数据")
            return False
        
        # 打印获取到的数据
        data = bulge_result.get('data', {})
        print("\n4. 获取到的COM接口数据:")
        print(f"   顶点数量: {len(data.get('vertices', []))}")
        print(f"   Bulge值数量: {len(data.get('bulges', []))}")
        print(f"   是否闭合: {data.get('closed', False)}")
        print(f"   图层: {data.get('layer', '')}")
        print(f"   颜色: {data.get('color', 0)}")
        print(f"   线型: {data.get('linetype', '')}")
        
        # 打印顶点坐标
        vertices = data.get('vertices', [])
        print(f"\n5. 顶点坐标 (共{len(vertices)}个):")
        for i, vertex in enumerate(vertices):
            print(f"   顶点{i}: ({vertex[0]:.3f}, {vertex[1]:.3f}, {vertex[2]:.3f})")
        
        # 打印bulge值
        bulges = data.get('bulges', [])
        print(f"\n6. Bulge值 (共{len(bulges)}个):")
        for i, bulge in enumerate(bulges):
            segment_type = "圆弧段" if abs(bulge) > 1e-10 else "直线段"
            print(f"   段{i}: {bulge:.6f} ({segment_type})")
        
        # 打印元数据
        metadata = data.get('metadata', {})
        print(f"\n7. 元数据:")
        print(f"   顶点计数: {metadata.get('vertex_count', 0)}")
        print(f"   线段计数: {metadata.get('segment_count', 0)}")
        print(f"   圆弧段计数: {metadata.get('arc_segment_count', 0)}")
        print(f"   直线段计数: {metadata.get('straight_segment_count', 0)}")
        print(f"   对象名称: {metadata.get('object_name', '')}")
        print(f"   包含圆弧: {metadata.get('has_arcs', False)}")
        print(f"   近似总长度: {metadata.get('approximate_total_length', 0.0):.3f}")
        
        # 保存数据到文件供后续分析
        output_file = os.path.join(os.path.dirname(__file__), 'com_data_output.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(bulge_result, f, ensure_ascii=False, indent=2)
        print(f"\n8. 数据已保存到: {output_file}")
        
        return True
        
    except Exception as e:
        print(f"发生异常: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_tessellated_mode():
    """测试传统的折线化模式获取数据"""
    try:
        print("\n=== 测试传统折线化模式 ===\n")
        
        from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection
        
        acad_conn = AutoCADConnection()
        
        if not acad_conn.is_connected():
            print("   AutoCAD未连接")
            return False
        
        # 获取活动选择集
        selection_result = acad_conn.get_active_selection()
        if not selection_result:
            print("   无法获取选择集")
            return False
        
        selection_data = selection_result.get('data', []) if isinstance(selection_result, dict) else []
        if not selection_data:
            print("   没有选中的对象")
            return False
        
        selected_obj = selection_data[0]
        object_id = selected_obj.get('object_id')
        
        # 使用传统折线化模式获取数据
        print("使用传统折线化模式获取数据...")
        tess_result = acad_conn.tessellate_object(object_id=object_id, max_angle_deg=10.0, max_length=100.0)
        
        print(f"操作成功: {tess_result.get('success') if isinstance(tess_result, dict) else tess_result}")
        if isinstance(tess_result, dict) and tess_result.get('success'):
            data = tess_result.get('data', {})
            vertices = data.get('vertices', [])
            stats = data.get('stats', {})
            
            print(f"顶点数量: {len(vertices)}")
            print(f"统计信息: {stats}")
            
            # 保存数据
            output_file = os.path.join(os.path.dirname(__file__), 'tess_data_output.json')
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(tess_result, f, ensure_ascii=False, indent=2)
            print(f"数据已保存到: {output_file}")
        
        return isinstance(tess_result, dict) and tess_result.get('success')
        
    except Exception as e:
        print(f"发生异常: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("AutoCAD COM接口实际数据获取脚本")
    print("=" * 50)
    
    # 获取bulge数据
    bulge_success = get_actual_com_data()
    
    # 获取传统折线化数据
    tess_success = test_tessellated_mode()
    
    print("\n" + "=" * 50)
    print("执行总结:")
    print(f"Bulge模式获取: {'成功' if bulge_success else '失败'}")
    print(f"折线化模式获取: {'成功' if tess_success else '失败'}")
    
    if bulge_success:
        print("\n请检查生成的 com_data_output.json 文件以获取详细数据")
    if tess_success:
        print("请检查生成的 tess_data_output.json 文件以获取详细数据")