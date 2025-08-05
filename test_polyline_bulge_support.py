# -*- coding: utf-8 -*-
"""
测试当前代码对带有圆弧段（bulge）的多段线的支持情况

这个脚本模拟 AutoCAD COM 对象的行为，测试当前的坐标提取逻辑
是否能正确处理带有圆弧段的多段线。
"""

class MockPolylineWithBulge:
    """模拟带有圆弧段的 AutoCAD 多段线对象"""
    
    def __init__(self):
        self.ObjectName = "AcDbPolyline"
        # 模拟一个简单的多段线：直线段 + 圆弧段 + 直线段
        # 顶点坐标 (只包含顶点，不包含圆弧插值点)
        self.Coordinates = [
            0.0, 0.0,      # 顶点 0: (0, 0)
            10.0, 0.0,     # 顶点 1: (10, 0) - 与顶点0之间是直线段
            20.0, 10.0,    # 顶点 2: (20, 10) - 与顶点1之间是圆弧段 (bulge=1.0, 半圆)
            30.0, 10.0     # 顶点 3: (30, 10) - 与顶点2之间是直线段
        ]
        
    def GetBulge(self, index):
        """模拟 GetBulge 方法"""
        bulges = [
            0.0,   # 顶点0到顶点1: 直线段
            1.0,   # 顶点1到顶点2: 半圆弧段
            0.0,   # 顶点2到顶点3: 直线段
            0.0    # 最后一个顶点 (闭合时使用)
        ]
        if 0 <= index < len(bulges):
            return bulges[index]
        return 0.0

def test_current_coordinate_extraction():
    """测试当前的坐标提取逻辑"""
    print("=== 测试当前坐标提取逻辑 ===")
    
    mock_obj = MockPolylineWithBulge()
    coords = list(mock_obj.Coordinates)
    polyline_type = mock_obj.ObjectName
    
    parsed_coords = []
    # 当前的处理逻辑 (来自 get_polyline_coordinates.py)
    if polyline_type == "AcDbPolyline":
        if len(coords) % 2 != 0:
            coords = coords[:len(coords) - (len(coords) % 2)]
        for i in range(0, len(coords), 2):
            parsed_coords.append([coords[i], coords[i+1], 0.0])
    
    print(f"原始坐标数组: {coords}")
    print(f"解析后的顶点: {parsed_coords}")
    print(f"顶点数量: {len(parsed_coords)}")
    
    # 检查 bulge 值
    print("\n=== Bulge 值检查 ===")
    for i in range(len(parsed_coords)):
        bulge = mock_obj.GetBulge(i)
        segment_type = "圆弧段" if bulge != 0.0 else "直线段"
        print(f"顶点 {i} -> 顶点 {(i+1) % len(parsed_coords)}: bulge={bulge} ({segment_type})")
    
    return parsed_coords

def calculate_arc_points_from_bulge(start_point, end_point, bulge, num_segments=10):
    """
    根据 bulge 值计算圆弧上的插值点
    
    Args:
        start_point: 起始点 (x, y)
        end_point: 结束点 (x, y)
        bulge: bulge 值
        num_segments: 分段数
    
    Returns:
        List[Tuple[float, float]]: 圆弧上的点列表
    """
    import math
    
    if abs(bulge) < 1e-10:  # 直线段
        return [start_point, end_point]
    
    # 计算圆弧参数
    x1, y1 = start_point
    x2, y2 = end_point
    
    # 弦长
    chord_length = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    
    # 圆弧的包含角 (included angle)
    included_angle = 4 * math.atan(abs(bulge))
    
    # 半径
    radius = chord_length / (2 * math.sin(included_angle / 2))
    
    # 弦的中点
    chord_mid_x = (x1 + x2) / 2
    chord_mid_y = (y1 + y2) / 2
    
    # 弦的方向向量
    chord_dx = x2 - x1
    chord_dy = y2 - y1
    
    # 垂直于弦的单位向量 (指向圆心)
    perp_dx = -chord_dy / chord_length
    perp_dy = chord_dx / chord_length
    
    # 圆心到弦中点的距离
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
    else:  # 顺时针
        if end_angle > start_angle:
            end_angle -= 2 * math.pi
    
    # 生成圆弧上的点
    arc_points = []
    for i in range(num_segments + 1):
        t = i / num_segments
        angle = start_angle + t * (end_angle - start_angle)
        x = center_x + radius * math.cos(angle)
        y = center_y + radius * math.sin(angle)
        arc_points.append((x, y))
    
    return arc_points

def test_enhanced_polyline_processing():
    """测试增强的多段线处理（包含圆弧段展开）"""
    print("\n=== 测试增强的多段线处理 ===")
    
    mock_obj = MockPolylineWithBulge()
    coords = list(mock_obj.Coordinates)
    
    # 解析顶点
    vertices = []
    for i in range(0, len(coords), 2):
        vertices.append((coords[i], coords[i+1]))
    
    print(f"原始顶点: {vertices}")
    
    # 处理每个线段，展开圆弧段
    all_points = []
    for i in range(len(vertices)):
        start_vertex = vertices[i]
        end_vertex = vertices[(i + 1) % len(vertices)] if i < len(vertices) - 1 else None
        
        if end_vertex is None:
            # 最后一个顶点
            all_points.append(start_vertex)
            break
            
        bulge = mock_obj.GetBulge(i)
        
        if abs(bulge) < 1e-10:  # 直线段
            all_points.append(start_vertex)
            print(f"线段 {i}: 直线 {start_vertex} -> {end_vertex}")
        else:  # 圆弧段
            arc_points = calculate_arc_points_from_bulge(start_vertex, end_vertex, bulge, 8)
            all_points.extend(arc_points[:-1])  # 不包含终点，避免重复
            print(f"线段 {i}: 圆弧 {start_vertex} -> {end_vertex}, bulge={bulge}, 生成{len(arc_points)-1}个插值点")
    
    # 添加最后一个顶点
    if vertices:
        all_points.append(vertices[-1])
    
    print(f"\n展开后的总点数: {len(all_points)}")
    print("前5个点:", all_points[:5])
    if len(all_points) > 5:
        print("后5个点:", all_points[-5:])
    
    return all_points

if __name__ == "__main__":
    print("多段线圆弧段支持测试")
    print("=" * 50)
    
    # 测试当前实现
    current_result = test_current_coordinate_extraction()
    
    # 测试增强实现
    enhanced_result = test_enhanced_polyline_processing()
    
    print(f"\n=== 总结 ===")
    print(f"当前实现提取的点数: {len(current_result)}")
    print(f"增强实现提取的点数: {len(enhanced_result)}")
    print(f"差异: 当前实现{'无法' if len(current_result) == len(enhanced_result) else '可以'}正确处理圆弧段")
    
    if len(current_result) == 4 and len(enhanced_result) > 4:
        print("✗ 当前实现只提取顶点，忽略了圆弧段的几何形状")
        print("✓ 需要增强实现来正确处理带有 bulge 的多段线")
    else:
        print("✓ 当前实现可能已经正确处理了圆弧段")
