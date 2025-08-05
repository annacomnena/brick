# -*- coding: utf-8 -*-
"""
增强版多段线坐标提取操作 - 支持圆弧段（bulge）处理

此模块提供了对 AutoCAD 多段线的完整几何处理，包括：
1. 顶点坐标提取
2. Bulge 值检测和处理
3. 圆弧段自适应离散化
4. 完整几何点列表生成
"""

import pythoncom
import win32com.client
import math
from typing import List, Tuple, Dict, Any
from ..utils import _unwrap_com_error


def get_polyline_coordinates_enhanced(object_id: int, max_angle_deg: float = 10.0, max_length: float = 100.0) -> Dict[str, Any]:
    """
    增强版多段线坐标提取，支持圆弧段展开
    
    Args:
        object_id: AutoCAD 对象ID
        max_angle_deg: 圆弧分段的最大角度（度），默认10度
        max_length: 圆弧分段的最大弦长，默认100单位
    
    Returns:
        Dict containing:
        - success: bool, 操作是否成功
        - data: List[List[float]], 完整的几何点列表 [[x, y, z], ...]
        - metadata: Dict, 包含原始顶点数、总点数、圆弧段数等信息
        - error: str, 错误信息（如果失败）
    """
    try:
        pythoncom.CoInitialize()
        
        # 获取 AutoCAD 应用程序
        try:
            acad_app = win32com.client.GetActiveObject("AutoCAD.Application")
        except:
            return {'success': False, 'error': '无法连接到AutoCAD应用程序'}
        
        doc = acad_app.ActiveDocument
        if not doc:
            return {'success': False, 'error': '没有活动文档'}

        # 获取对象
        obj = doc.ObjectIDToObject(object_id)
        if not obj:
            return {'success': False, 'error': f'找不到ID为 {object_id} 的对象'}
        
        # 检查对象类型
        object_name = obj.ObjectName
        if object_name not in ["AcDbPolyline", "AcDb2dPolyline"]:
            return {'success': False, 'error': f'不支持的对象类型: {object_name}'}
        
        # 提取基本信息
        coords = list(obj.Coordinates)
        is_closed = getattr(obj, 'Closed', False)
        
        # 解析顶点坐标
        vertices = []
        if object_name == "AcDbPolyline":  # 2D 轻量多段线
            if len(coords) % 2 != 0:
                coords = coords[:len(coords) - (len(coords) % 2)]
            for i in range(0, len(coords), 2):
                vertices.append([coords[i], coords[i+1], 0.0])
        elif object_name == "AcDb2dPolyline":  # 2D 多段线
            if len(coords) % 3 != 0:
                coords = coords[:len(coords) - (len(coords) % 3)]
            for i in range(0, len(coords), 3):
                vertices.append([coords[i], coords[i+1], coords[i+2]])
        
        if len(vertices) < 2:
            return {'success': False, 'error': '多段线顶点数量不足'}
        
        # 处理每个线段，展开圆弧段
        all_points = []
        arc_segments_count = 0
        max_angle_rad = math.radians(max_angle_deg)
        
        # 确定需要处理的线段数量
        num_segments = len(vertices) - 1
        if is_closed:
            num_segments = len(vertices)  # 闭合多段线需要处理回到起点的线段
        
        for i in range(num_segments):
            start_vertex = vertices[i]
            end_vertex = vertices[(i + 1) % len(vertices)]
            
            # 获取 bulge 值
            try:
                bulge = obj.GetBulge(i) if hasattr(obj, 'GetBulge') else 0.0
            except:
                bulge = 0.0  # 如果获取失败，当作直线段处理
            
            if abs(bulge) < 1e-10:  # 直线段
                if i == 0:  # 第一个线段，添加起点
                    all_points.append(start_vertex)
                # 总是添加终点（除了最后一个点，避免重复）
                if i < num_segments - 1 or not is_closed:
                    all_points.append(end_vertex)
            else:  # 圆弧段
                arc_segments_count += 1
                arc_points = _calculate_arc_points_from_bulge(
                    start_vertex[:2], end_vertex[:2], bulge, max_angle_rad, max_length
                )
                
                if i == 0:  # 第一个线段，添加起点
                    all_points.append(start_vertex)
                
                # 添加圆弧插值点（不包括起点，避免重复）
                for j, (x, y) in enumerate(arc_points[1:]):
                    z = start_vertex[2] + (end_vertex[2] - start_vertex[2]) * (j + 1) / (len(arc_points) - 1)
                    if j < len(arc_points) - 2 or (i < num_segments - 1 or not is_closed):
                        all_points.append([x, y, z])
        
        # 构建结果
        metadata = {
            'original_vertices_count': len(vertices),
            'total_points_count': len(all_points),
            'arc_segments_count': arc_segments_count,
            'is_closed': is_closed,
            'object_type': object_name,
            'processing_params': {
                'max_angle_deg': max_angle_deg,
                'max_length': max_length
            }
        }
        
        return {
            'success': True,
            'data': all_points,
            'metadata': metadata
        }
        
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        return {
            'success': False,
            'error': '获取坐标时发生COM错误',
            'details': error_info
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'获取坐标时发生未知错误: {str(e)}'
        }
    finally:
        pythoncom.CoUninitialize()


def _calculate_arc_points_from_bulge(start_point: Tuple[float, float], 
                                   end_point: Tuple[float, float], 
                                   bulge: float,
                                   max_angle_rad: float,
                                   max_length: float) -> List[Tuple[float, float]]:
    """
    根据 bulge 值计算圆弧上的插值点
    
    Args:
        start_point: 起始点 (x, y)
        end_point: 结束点 (x, y)
        bulge: bulge 值（正值=逆时针，负值=顺时针）
        max_angle_rad: 最大分段角度（弧度）
        max_length: 最大弦长
    
    Returns:
        List[Tuple[float, float]]: 圆弧上的点列表（包括起点和终点）
    """
    if abs(bulge) < 1e-10:  # 直线段
        return [start_point, end_point]
    
    x1, y1 = start_point
    x2, y2 = end_point
    
    # 计算圆弧几何参数
    chord_length = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    if chord_length < 1e-10:  # 起点终点重合
        return [start_point]
    
    # 圆弧的包含角 (included angle)
    included_angle = 4 * math.atan(abs(bulge))
    
    # 半径
    radius = chord_length / (2 * math.sin(included_angle / 2))
    
    # 计算圆心位置
    chord_mid_x = (x1 + x2) / 2
    chord_mid_y = (y1 + y2) / 2
    
    # 弦的方向向量
    chord_dx = x2 - x1
    chord_dy = y2 - y1
    
    # 垂直于弦的单位向量
    perp_dx = -chord_dy / chord_length
    perp_dy = chord_dx / chord_length
    
    # 圆心到弦中点的距离（sagitta）
    sagitta = radius - chord_length / (2 * math.tan(included_angle / 2))
    
    # 根据 bulge 的符号确定圆心位置
    if bulge > 0:  # 逆时针
        center_x = chord_mid_x + sagitta * perp_dx
        center_y = chord_mid_y + sagitta * perp_dy
    else:  # 顺时针
        center_x = chord_mid_x - sagitta * perp_dx
        center_y = chord_mid_y - sagitta * perp_dy
    
    # 计算起始角和结束角
    start_angle = math.atan2(y1 - center_y, x1 - center_x)
    end_angle = math.atan2(y2 - center_y, x2 - center_x)
    
    # 确保角度方向正确
    if bulge > 0:  # 逆时针
        if end_angle < start_angle:
            end_angle += 2 * math.pi
        angle_span = end_angle - start_angle
    else:  # 顺时针
        if end_angle > start_angle:
            end_angle -= 2 * math.pi
        angle_span = end_angle - start_angle  # 负值
    
    # 计算所需的分段数
    # 基于角度约束
    segments_by_angle = max(1, int(math.ceil(abs(angle_span) / max_angle_rad)))
    
    # 基于弦长约束
    segments_by_length = max(1, int(math.ceil(chord_length / max_length)))
    
    # 取较大值以满足两个约束
    num_segments = max(segments_by_angle, segments_by_length)
    
    # 生成圆弧上的点
    arc_points = []
    for i in range(num_segments + 1):
        t = i / num_segments
        angle = start_angle + t * angle_span
        x = center_x + radius * math.cos(angle)
        y = center_y + radius * math.sin(angle)
        arc_points.append((x, y))
    
    # 确保起点和终点精确匹配（修正数值误差）
    if len(arc_points) > 0:
        arc_points[0] = start_point  # 强制设置起点
        arc_points[-1] = end_point   # 强制设置终点
    
    return arc_points


def test_enhanced_extraction():
    """测试函数 - 可以在开发环境中调用"""
    print("增强版多段线坐标提取测试")
    print("注意：此函数需要在有活动 AutoCAD 文档且选中多段线的环境中运行")
    
    # 这里需要一个实际的 object_id，在实际使用中由调用者提供
    # result = get_polyline_coordinates_enhanced(123456)
    # print(f"提取结果: {result}")
    
    return "测试函数已定义，需要实际的 AutoCAD 环境和对象ID来运行"


def execute(object_id: int, max_angle_deg: float = 10.0, max_length: float = 100.0, **kwargs) -> Dict[str, Any]:
    """
    操作入口点 - 供AutoCAD连接器调用
    
    Args:
        object_id: AutoCAD 对象ID
        max_angle_deg: 圆弧分段的最大角度（度），默认10度
        max_length: 圆弧分段的最大弦长，默认100单位
        **kwargs: 其他参数（如prog_id等）
    
    Returns:
        Dict containing operation result
    """
    return get_polyline_coordinates_enhanced(object_id, max_angle_deg, max_length)


if __name__ == "__main__":
    print(test_enhanced_extraction())
