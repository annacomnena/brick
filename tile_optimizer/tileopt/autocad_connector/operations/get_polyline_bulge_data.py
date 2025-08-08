# -*- coding: utf-8 -*-
"""
AutoCAD多段线Bulge数据提取操作

直接从AutoCAD COM接口提取多段线的完整bulge信息，
为OCC真实曲线构建提供原始几何数据。
"""

import pythoncom
from typing import Dict, List, Tuple, Any


def get_polyline_bulge_data(object_id: int, **kwargs) -> Dict[str, Any]:
    """
    从AutoCAD多段线对象提取完整的bulge数据
    
    Args:
        object_id: AutoCAD对象ID
        **kwargs: 其他参数（如prog_id等）
    
    Returns:
        Dict containing:
        - success: bool, 操作是否成功
        - vertices: List[Tuple[float, float, float]], 顶点坐标列表
        - bulges: List[float], 每个段的bulge值
        - closed: bool, 多段线是否封闭
        - layer: str, 图层名称
        - color: int, 颜色索引
        - linetype: str, 线型
        - metadata: Dict, 额外的几何信息
        - error: str, 错误信息（如果失败）
    """
    # 统一返回契约：{ success: bool, data: {...}, error?: str, details?: any }
    result: Dict[str, Any] = {
        'success': False,
        'data': {
            'vertices': [],
            'bulges': [],
            'closed': False,
            'layer': '',
            'color': 0,
            'linetype': '',
            'metadata': {},
        },
        'error': ''
    }
    
    try:
        # 初始化COM
        pythoncom.CoInitialize()
        
        # 获取AutoCAD应用程序
        prog_id = kwargs.get('prog_id', 'AutoCAD.Application')
        
        try:
            import win32com.client
            acad_app = win32com.client.GetActiveObject(prog_id)
        except Exception:
            result['error'] = f"无法连接到AutoCAD应用程序 ({prog_id})"
            return result
        
        if not acad_app:
            result['error'] = "AutoCAD应用程序未运行"
            return result
        
        # 获取活动文档
        try:
            doc = acad_app.ActiveDocument
        except Exception as e:
            result['error'] = f"无法获取活动文档: {str(e)}"
            return result
        
        # 通过ObjectID获取多段线对象
        try:
            # 在AutoCAD中，ObjectID通常需要转换为对象引用
            # 与项目其余操作保持一致的命名：ObjectIDToObject
            polyline_obj = doc.ObjectIDToObject(object_id)
        except Exception as e:
            result['error'] = f"无法获取对象ID {object_id}: {str(e)}"
            return result
        
        # 验证对象类型
        if not hasattr(polyline_obj, 'ObjectName'):
            result['error'] = "对象不是有效的AutoCAD实体"
            return result
        
        obj_name = polyline_obj.ObjectName
        if obj_name not in ['AcDbPolyline', 'AcDb2dPolyline', 'AcDb3dPolyline']:
            result['error'] = f"对象类型 {obj_name} 不是多段线"
            return result
        
        # 提取基本属性
        result['data']['layer'] = getattr(polyline_obj, 'Layer', '')
        result['data']['color'] = getattr(polyline_obj, 'Color', 0)
        result['data']['linetype'] = getattr(polyline_obj, 'Linetype', '')
        result['data']['closed'] = getattr(polyline_obj, 'Closed', False)
        
        # 提取顶点坐标（兼容2D/3D数据布局）
        try:
            coords = list(polyline_obj.Coordinates)
            vertices = []
            if len(coords) % 3 == 0 and len(coords) >= 3:
                # 3D坐标或包含Z的2D坐标
                for i in range(0, len(coords), 3):
                    vertices.append((coords[i], coords[i+1], coords[i+2]))
            elif len(coords) % 2 == 0 and len(coords) >= 2:
                # 仅XY成对坐标（典型LWPOLYLINE）
                for i in range(0, len(coords), 2):
                    vertices.append((coords[i], coords[i+1], 0.0))
            else:
                result['error'] = f"无法解析坐标数组，长度={len(coords)}"
                return result

            result['data']['vertices'] = vertices

        except Exception as e:
            result['error'] = f"提取顶点坐标失败: {str(e)}"
            return result
        
        # 提取bulge值
        try:
            bulges = []
            vertex_count = len(result['data']['vertices'])
            
            # 对于封闭多段线，段数等于顶点数
            # 对于开放多段线，段数等于顶点数-1
            segment_count = vertex_count if result['data']['closed'] else vertex_count - 1
            
            supports_get_bulge = hasattr(polyline_obj, 'GetBulge')
            for i in range(segment_count):
                if supports_get_bulge:
                    try:
                        # GetBulge方法获取指定索引的bulge值
                        bulge = polyline_obj.GetBulge(i)
                        bulges.append(float(bulge))
                    except Exception as bulge_error:
                        # 如果无法获取bulge值，默认为0（直线段）
                        print(f"[BULGE WARNING] 无法获取索引 {i} 的bulge值: {bulge_error}")
                        bulges.append(0.0)
                else:
                    # 对于不支持bulge（如3D polyline），统一按直线处理
                    bulges.append(0.0)
            
            result['data']['bulges'] = bulges
            
        except Exception as e:
            result['error'] = f"提取bulge值失败: {str(e)}"
            return result
        
        # 计算额外的几何信息
        try:
            metadata = {
                'vertex_count': len(result['data']['vertices']),
                'segment_count': len(result['data']['bulges']),
                'arc_segment_count': sum(1 for b in result['data']['bulges'] if abs(b) > 1e-10),
                'straight_segment_count': sum(1 for b in result['data']['bulges'] if abs(b) <= 1e-10),
                'object_name': obj_name,
                'has_arcs': any(abs(b) > 1e-10 for b in result['data']['bulges'])
            }
            
            # 计算总长度（近似）
            total_length = 0.0
            for i, bulge in enumerate(result['data']['bulges']):
                start_vertex = result['data']['vertices'][i]
                end_vertex = result['data']['vertices'][(i + 1) % len(result['data']['vertices'])]
                
                # 计算弦长
                dx = end_vertex[0] - start_vertex[0]
                dy = end_vertex[1] - start_vertex[1]
                chord_length = (dx*dx + dy*dy)**0.5
                
                if abs(bulge) > 1e-10:
                    # 圆弧段长度计算
                    import math
                    included_angle = 4 * math.atan(abs(bulge))
                    radius = chord_length / (2 * math.sin(included_angle / 2))
                    arc_length = radius * included_angle
                    total_length += arc_length
                else:
                    # 直线段
                    total_length += chord_length
            
            metadata['approximate_total_length'] = total_length
            result['data']['metadata'] = metadata
            
        except Exception as e:
            print(f"[METADATA WARNING] 计算元数据时出现警告: {str(e)}")
            result['data']['metadata'] = {'error': str(e)}
        
        result['success'] = True
        
    except Exception as e:
        result['error'] = f"操作执行失败: {str(e)}"
        
    finally:
        try:
            pythoncom.CoUninitialize()
        except:
            pass
    
    return result


def execute(object_id: int, **kwargs) -> Dict[str, Any]:
    """
    操作入口点 - 供AutoCAD连接器调用
    
    Args:
        object_id: AutoCAD对象ID
        **kwargs: 其他参数（如prog_id等）
    
    Returns:
        Dict containing bulge extraction result
    """
    return get_polyline_bulge_data(object_id, **kwargs)


def test_bulge_extraction():
    """
    测试bulge数据提取功能
    
    注意：需要在AutoCAD环境中运行，并且需要选中一个多段线对象
    """
    print("=== AutoCAD多段线Bulge数据提取测试 ===")
    
    # 这里需要一个实际的AutoCAD对象ID进行测试
    # 在实际使用中，可以通过get_active_selection获取选中的对象ID
    test_object_id = 12345  # 示例ID，实际使用时需要替换
    
    try:
        result = get_polyline_bulge_data(test_object_id)
        
        if result['success']:
            print("✓ Bulge数据提取成功")
            print(f"  - 顶点数: {len(result['vertices'])}")
            print(f"  - 段数: {len(result['bulges'])}")
            print(f"  - 封闭: {result['closed']}")
            print(f"  - 图层: {result['layer']}")
            print(f"  - 包含圆弧: {result['metadata'].get('has_arcs', False)}")
            print(f"  - 圆弧段数: {result['metadata'].get('arc_segment_count', 0)}")
            print(f"  - 直线段数: {result['metadata'].get('straight_segment_count', 0)}")
            
            # 显示前几个bulge值
            if result['bulges']:
                print("  - 前5个bulge值:", result['bulges'][:5])
            
            return result
        else:
            print(f"✗ Bulge数据提取失败: {result['error']}")
            return None
            
    except Exception as e:
        print(f"✗ 测试执行失败: {str(e)}")
        return None


if __name__ == "__main__":
    test_bulge_extraction()
