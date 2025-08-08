"""
CAD接口模块 (已重构)

本模块现在作为 `autocad_connector` 的高级封装，
提供面向 `tile_optimizer` 项目的特定业务逻辑，
例如绘制完整的铺装布局和批量处理。

底层的AutoCAD COM交互已全部委托给线程安全的 `autocad_connector` 模块。
"""

import os
import math
import numpy as np
from typing import List, Dict, Tuple, Optional, Any
from .tiling_algorithms import TileLayout
from .geometry_utils import polygon_area, ucs_to_wcs_np
from .autocad_connector import AutoCADConnection

class CADInterface:
    """
    高级CAD接口类。
    使用 AutoCADConnection 来执行所有底层的CAD操作。
    """
    
    def __init__(self, acad_conn: Optional[AutoCADConnection] = None):
        """
        初始化高级接口。
        可以传入一个已存在的 AutoCADConnection 实例以复用连接。
        """
        self.acad_conn = acad_conn or AutoCADConnection()
        self.last_connected_prog_id: Optional[str] = None
        
    def get_available_versions(self):
        """获取系统中所有可用的AutoCAD版本"""
        return self.acad_conn.get_versions()
    
    def connect_to_autocad(self, prog_id: str = None) -> bool:
        """
        连接到指定的AutoCAD实例。
        如果未提供prog_id，则尝试使用通用的"AutoCAD.Application"。
        """
        prog_id_to_use = prog_id or "AutoCAD.Application"
        print(f"[CAD_INTERFACE] 尝试连接, ProgID: {prog_id_to_use}")
        
        success = self.acad_conn.connect(prog_id=prog_id_to_use)
        if success:
            self.last_connected_prog_id = prog_id_to_use
            print(f"[CAD_INTERFACE] 连接成功, 保存 ProgID: {self.last_connected_prog_id}")
        else:
            print(f"[CAD_INTERFACE] 连接失败, ProgID: {prog_id_to_use}")
        return success
        
    def connect_autocad(self, version: str = "AutoCAD.Application") -> bool:
        """
        【已弃用】连接到AutoCAD应用程序。
        此方法为向后兼容而保留，但可能导致连接到非预期的版本。
        请改用 connect_to_autocad(prog_id)。
        """
        import warnings
        warnings.warn(
            "'connect_autocad' is deprecated and should not be used. "
            "It can lead to unpredictable behavior. Use 'connect_to_autocad(prog_id)' instead.",
            DeprecationWarning
        )
        # 尝试使用上次成功的prog_id，否则回退到旧的行为
        prog_id_to_use = self.last_connected_prog_id or version
        print(f"[COMPAT WARN] Deprecated connect_autocad called. Connecting with ProgID: {prog_id_to_use}")
        return self.connect_to_autocad(prog_id=prog_id_to_use)

    def create_new_document(self) -> bool:
        """创建新文档"""
        return self.acad_conn.create_new_document()

    def enable_fast_mode(self):
        """启用快速模式（关闭重绘等）"""
        return self.acad_conn.enable_fast_mode()

    def disable_fast_mode(self):
        """禁用快速模式"""
        return self.acad_conn.disable_fast_mode()

    def create_layer(self, layer_name: str, color: int = 7, line_type: str = "Continuous") -> bool:
        """创建图层"""
        return self.acad_conn.create_layer(layer_name, color, line_type)

    def draw_polygon(self, vertices: List[Tuple[float, float]], 
                     layer_name: str = "0", closed: bool = True) -> Optional[int]:
        """绘制多边形并返回ObjectID"""
        return self.acad_conn.draw_polygon(vertices, layer_name, closed)

    def draw_rectangle(self, center: Tuple[float, float], width: float, height: float,
                       angle: float = 0.0, layer_name: str = "0") -> Optional[int]:
        """绘制矩形并返回ObjectID"""
        try:
            cx, cy = center
            half_w = width / 2
            half_h = height / 2
            
            corners = [
                (-half_w, -half_h), (half_w, -half_h),
                (half_w, half_h), (-half_w, half_h)
            ]
            
            if angle != 0:
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)
                rotated_corners = [(x * cos_a - y * sin_a, x * sin_a + y * cos_a) for x, y in corners]
                corners = rotated_corners
            
            vertices = [(cx + dx, cy + dy) for dx, dy in corners]
            
            return self.draw_polygon(vertices, layer_name, closed=True)
        except Exception as e:
            print(f"绘制矩形失败: {e}")
            return None

    def draw_layout(self, layout: TileLayout, target_polygon: List[Tuple[float, float]]) -> bool:
        """绘制完整的砖块布局（已优化为批量绘制，并处理坐标变换和单位换算）"""
        try:
            if not self.acad_conn.is_connected():
                print("错误: 未连接到AutoCAD")
                return False

            self.create_layer("TARGET_AREA", color=1)
            self.create_layer("FULL_TILES", color=3)
            self.create_layer("CUT_TILES", color=4)
            self.create_layer("ORIGINAL_BOUNDS", color=8) # 新增图层，用于显示原始砖块轮廓

            # 从布局对象中获取原始坐标系信息
            origin = layout.origin
            angle = layout.angle

            with fast_mode(self):
                # 1. 变换并绘制目标区域
                poly_wcs_cm = ucs_to_wcs_np(np.array(target_polygon), origin, angle)
                poly_wcs_m = (poly_wcs_cm / 100.0).tolist()
                self.draw_polygon(poly_wcs_m, "TARGET_AREA", closed=True)
                print(f"已绘制目标区域，面积: {polygon_area(poly_wcs_m):.2f} m²")

                # 2. 获取完整的布局字典
                layout_dict = layout.to_full_dict()
                full_tiles_ucs_cm = [tile.get('bounds', []) for tile in layout_dict['full_tiles'] if tile.get('bounds')]
                cut_tiles_ucs_cm = [tile.get('bounds', []) for tile in layout_dict['cut_tiles'] if tile.get('bounds')]

                # 3. 批量变换并绘制完整砖块
                if full_tiles_ucs_cm:
                    full_tiles_wcs_cm = [ucs_to_wcs_np(np.array(v), origin, angle) for v in full_tiles_ucs_cm]
                    full_tiles_wcs_m = [(v / 100.0).tolist() for v in full_tiles_wcs_cm]
                    result_full = self.acad_conn.draw_polygons_batch(full_tiles_wcs_m, "FULL_TILES", closed=True)
                    drawn_full = result_full.get('drawn_count', 0) if result_full else 0
                    print(f"批量绘制完整砖块: {drawn_full} / {len(full_tiles_wcs_m)} 个")

                # 4. 批量变换并绘制切割砖块及其原始边界
                if cut_tiles_ucs_cm:
                    # 绘制裁切后的形状
                    cut_tiles_wcs_cm = [ucs_to_wcs_np(np.array(v), origin, angle) for v in cut_tiles_ucs_cm]
                    cut_tiles_wcs_m = [(v / 100.0).tolist() for v in cut_tiles_wcs_cm]
                    result_cut = self.acad_conn.draw_polygons_batch(cut_tiles_wcs_m, "CUT_TILES", closed=True)
                    drawn_cut = result_cut.get('drawn_count', 0) if result_cut else 0
                    print(f"批量绘制裁切砖块: {drawn_cut} / {len(cut_tiles_wcs_m)} 个")

                    # 绘制原始边界
                    original_bounds_ucs_cm = [tile.get('original_bounds', []) for tile in layout_dict['cut_tiles'] if tile.get('original_bounds')]
                    original_bounds_wcs_cm = [ucs_to_wcs_np(np.array(v), origin, angle) for v in original_bounds_ucs_cm]
                    original_bounds_wcs_m = [(v / 100.0).tolist() for v in original_bounds_wcs_cm]
                    result_orig = self.acad_conn.draw_polygons_batch(original_bounds_wcs_m, "ORIGINAL_BOUNDS", closed=True)
                    drawn_orig = result_orig.get('drawn_count', 0) if result_orig else 0
                    print(f"批量绘制原始边界: {drawn_orig} / {len(original_bounds_wcs_m)} 个")

            self.acad_conn.zoom_extents()
            print("砖块布局绘制完成")
            return True
        except Exception as e:
            print(f"绘制布局失败: {e}")
            return False

    def save_document(self, file_path: Optional[str] = None) -> bool:
        """保存文档"""
        return self.acad_conn.save_document(file_path)

    def get_polygon_from_selection(self) -> Dict[str, Any]:
        """
        从AutoCAD当前选择的单个闭合多段线获取其顶点坐标。
        
        Returns:
            Dict[str, Any]: 包含成功状态和多边形数据的字典
                成功时: {'success': True, 'polygon': [[x1, y1], [x2, y2], ...]}
                失败时: {'success': False, 'error': '错误信息'}
        """
        try:
            if not self.acad_conn.is_connected():
                error_msg = '未连接到AutoCAD，请先启动AutoCAD程序'
                print(f"[CAD_INTERFACE DEBUG] {error_msg}")
                return {'success': False, 'error': error_msg}

            # 获取当前选择集中的多段线信息
            print("[CAD_INTERFACE DEBUG] 正在获取AutoCAD当前选择集...")
            selection_result = self.acad_conn.get_active_selection()
            print(f"[CAD_INTERFACE DEBUG] 选择集结果: {selection_result}")

            # 适配新返回契约：{'success': bool, 'data': [...], 'message'?: str}
            if not selection_result or not isinstance(selection_result, dict):
                error_msg = '获取选择集失败：未知返回格式'
                print(f"[CAD_INTERFACE DEBUG] {error_msg}: {selection_result}")
                return {'success': False, 'error': error_msg, 'details': selection_result}

            if not selection_result.get('success', False):
                error_msg = selection_result.get('error') or selection_result.get('message') or '获取选择集失败'
                return {'success': False, 'error': error_msg, 'details': selection_result}

            selection_list = selection_result.get('data', []) or []
            if not selection_list:
                error_msg = selection_result.get('message', '请在AutoCAD中选择一个闭合的多段线')
                print(f"[CAD_INTERFACE DEBUG] {error_msg}")
                return {'success': False, 'error': error_msg}

            if len(selection_list) > 1:
                error_msg = f"请只选择一个多段线，当前选择了{len(selection_list)}个对象"
                print(f"[CAD_INTERFACE DEBUG] {error_msg}")
                return {'success': False, 'error': error_msg}

            polyline_info = selection_list[0]

            # 检查是否为闭合多段线
            if not polyline_info.get('closed', False):
                error_msg = '所选多段线必须是闭合的'
                print(f"[CAD_INTERFACE DEBUG] {error_msg}")
                return {'success': False, 'error': error_msg}

            # 获取多段线的顶点坐标
            object_id = polyline_info['object_id']
            print(f"[CAD_INTERFACE DEBUG] 正在获取ObjectID {object_id} 的顶点坐标...")
            coords_result = self.acad_conn.get_polyline_coordinates(object_id)

            # 兼容旧返回（直接list）与新返回（dict）
            if isinstance(coords_result, dict):
                if not coords_result.get('success', False):
                    error_msg = coords_result.get('error', '无法获取多段线的顶点坐标')
                    print(f"[CAD_INTERFACE DEBUG] {error_msg}: {coords_result}")
                    return {'success': False, 'error': error_msg, 'details': coords_result}
                coordinates = coords_result.get('data', []) or []
            else:
                coordinates = coords_result or []

            if not coordinates:
                error_msg = '无法获取多段线的顶点坐标'
                print(f"[CAD_INTERFACE DEBUG] {error_msg}")
                return {'success': False, 'error': error_msg}

            # 转换为2D坐标（忽略Z坐标）
            polygon_2d = [[coord[0], coord[1]] for coord in coordinates]

            # 验证多边形有效性（至少3个顶点）
            if len(polygon_2d) < 3:
                error_msg = f'多边形顶点数量不足，需要至少3个顶点，当前只有{len(polygon_2d)}个'
                print(f"[CAD_INTERFACE DEBUG] {error_msg}")
                return {'success': False, 'error': error_msg}
            
            return {
                'success': True, 
                'polygon': polygon_2d,
                'info': {
                    'vertex_count': len(polygon_2d),
                    'object_type': polyline_info.get('object_name', 'Unknown'),
                    'object_id': object_id
                }
            }
            
        except Exception as e:
            error_msg = f'获取选中区域时发生错误: {str(e)}'
            print(f"[CAD_INTERFACE ERROR] {error_msg}")
            return {'success': False, 'error': error_msg}
    
    def get_autocad_status(self) -> Dict[str, Any]:
        """
        获取AutoCAD连接状态和相关信息。
        
        Returns:
            Dict[str, Any]: 包含连接状态、文档信息和选择集信息的字典
        """
        try:
            # 检查连接状态
            is_connected = self.acad_conn.is_connected()
            
            if not is_connected:
                return {
                    'connected': False,
                    'status': 'disconnected',
                    'message': '未连接到AutoCAD，请先启动AutoCAD程序',
                    'document': None,
                    'selection': {'count': 0, 'objects': []}
                }
            
            # 获取文档信息
            docs_info = self.get_documents()
            current_doc = None
            documents = []
            if docs_info and docs_info.get('success'):
                documents = docs_info.get('documents', [])
                current_doc = docs_info.get('active_document') # 直接使用返回的活动文档对象
            
            # 注意：根据新要求，状态检查不再自动获取选择集信息。
            # 选择集信息将由前端手动触发 get_polygon_from_selection 来获取。
            return {
                'connected': True,
                'status': 'connected',
                'message': f'已连接到AutoCAD',
                'document': current_doc,
                'documents': documents,
                # selection 字段被移除
            }
            
        except Exception as e:
            error_msg = f'获取AutoCAD状态时发生错误: {str(e)}'
            print(f"[CAD_INTERFACE ERROR] {error_msg}")
            return {
                'connected': False,
                'status': 'error',
                'message': error_msg,
                'document': None,
                'selection': {'count': 0, 'objects': []}
            }

    def get_documents(self):
        """获取所有打开的文档列表"""
        return self.acad_conn.get_documents()

    def set_active_document(self, doc_name: str):
        """设置活动文档"""
        return self.acad_conn.set_active_document(doc_name)

    def close(self):
        """关闭连接"""
        return self.acad_conn.close()


def export_layout_to_dxf(layout: TileLayout, target_polygon: List[Tuple[float, float]],
                         output_path: str) -> bool:
    """
    直接导出布局到DXF文件（无需AutoCAD，使用ezdxf），已处理坐标和单位。
    """
    try:
        import ezdxf
        from ezdxf import colors
        
        doc = ezdxf.new('R2010')
        msp = doc.modelspace()
        
        doc.layers.new('POLYGON', dxfattribs={'color': colors.BLUE})
        doc.layers.new('FULL_TILES', dxfattribs={'color': colors.GREEN})
        doc.layers.new('CUT_TILES', dxfattribs={'color': colors.YELLOW})
        doc.layers.new('ORIGINAL_BOUNDS', dxfattribs={'color': colors.CYAN}) # 新增图层

        # 从布局对象中获取原始坐标系信息
        origin = layout.origin
        angle = layout.angle
        print(f"[DEBUG] export_layout_to_dxf: Layout origin: {origin}, Layout angle: {angle}")

        # 变换并绘制目标区域
        if target_polygon and len(target_polygon) >= 3:
            print(f"[DEBUG] export_layout_to_dxf: target_polygon (first 2 points): {target_polygon[:2]}...")
            poly_wcs_cm = ucs_to_wcs_np(np.array(target_polygon), origin, angle)
            print(f"[DEBUG] export_layout_to_dxf: poly_wcs_cm (first 2 points): {poly_wcs_cm[:2]}...")
            poly_wcs_m = (poly_wcs_cm / 100.0).tolist()
            if poly_wcs_m[0] != poly_wcs_m[-1]:
                poly_wcs_m.append(poly_wcs_m[0])
            msp.add_lwpolyline(poly_wcs_m, dxfattribs={'layer': 'POLYGON'})
        
        # 获取完整的布局字典
        layout_dict = layout.to_full_dict()

        # 批量变换并绘制完整砖块
        full_tiles_ucs_cm = [tile.get('bounds', []) for tile in layout_dict['full_tiles'] if tile.get('bounds')]
        if full_tiles_ucs_cm:
            full_tiles_wcs_cm = [ucs_to_wcs_np(np.array(v), origin, angle) for v in full_tiles_ucs_cm]
            full_tiles_wcs_m = [(v / 100.0).tolist() for v in full_tiles_wcs_cm]
            for tile_verts in full_tiles_wcs_m:
                if tile_verts[0] != tile_verts[-1]:
                    tile_verts.append(tile_verts[0])
                msp.add_lwpolyline(tile_verts, dxfattribs={'layer': 'FULL_TILES'})

        # 批量变换并绘制切割砖块及其原始边界
        cut_tiles_data = layout_dict['cut_tiles']
        if cut_tiles_data:
            # 绘制裁切后的形状
            cut_tiles_ucs_cm = [tile.get('bounds', []) for tile in cut_tiles_data if tile.get('bounds')]
            cut_tiles_wcs_cm = [ucs_to_wcs_np(np.array(v), origin, angle) for v in cut_tiles_ucs_cm]
            cut_tiles_wcs_m = [(v / 100.0).tolist() for v in cut_tiles_wcs_cm]
            for tile_verts in cut_tiles_wcs_m:
                if tile_verts and tile_verts[0] != tile_verts[-1]:
                    tile_verts.append(tile_verts[0])
                msp.add_lwpolyline(tile_verts, dxfattribs={'layer': 'CUT_TILES'})

            # 绘制原始边界
            original_bounds_ucs_cm = [tile.get('original_bounds', []) for tile in cut_tiles_data if tile.get('original_bounds')]
            original_bounds_wcs_cm = [ucs_to_wcs_np(np.array(v), origin, angle) for v in original_bounds_ucs_cm]
            original_bounds_wcs_m = [(v / 100.0).tolist() for v in original_bounds_wcs_cm]
            for tile_verts in original_bounds_wcs_m:
                if tile_verts and tile_verts[0] != tile_verts[-1]:
                    tile_verts.append(tile_verts[0])
                msp.add_lwpolyline(tile_verts, dxfattribs={'layer': 'ORIGINAL_BOUNDS'})
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        doc.saveas(output_path)
        
        print(f"成功导出DXF文件: {output_path}")
        return True
    except ImportError:
        print("错误: 未安装ezdxf库，请运行: pip install ezdxf>=1.0.0")
        return False
    except Exception as e:
        print(f"DXF导出失败: {e}")
        return False


def batch_draw_layouts(layouts_data: List[Dict], output_dir: str) -> Tuple[bool, List[Tuple[bool, str]]]:
    """批量绘制多个布局方案"""
    import logging
    
    log_file = os.path.join(output_dir, 'debug', 'cad_error.log')
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    logging.basicConfig(
        filename=log_file, level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s', filemode='a'
    )
    logger = logging.getLogger(__name__)
    
    results = []
    cad = None
    
    try:
        cad = CADInterface()
        if not cad.connect_autocad():
            error_msg = "AutoCAD连接失败"
            logger.error(error_msg)
            results = [(False, error_msg) for _ in layouts_data]
            return False, results
        
        logger.info(f"开始批量绘制，共{len(layouts_data)}个方案")
        success_count = 0
        
        for i, data in enumerate(layouts_data):
            description = data.get('description', f'方案_{i+1}')
            try:
                layout = data.get('layout')
                polygon = data.get('polygon')
                if not layout or not polygon:
                    raise ValueError("缺少layout或polygon数据")
                
                if not cad.create_new_document():
                    raise ConnectionError("创建新文档失败")
                
                if not cad.draw_layout(layout, polygon):
                    raise RuntimeError("绘制布局失败")
                
                file_path = os.path.join(output_dir, f"{description}.dwg")
                if not cad.save_document(file_path):
                    raise IOError(f"保存文件失败 - {file_path}")
                
                success_msg = f"{description}: 成功保存到 {file_path}"
                logger.info(success_msg)
                results.append((True, success_msg))
                success_count += 1
                
            except Exception as task_error:
                error_msg = f"{description}: 处理异常 - {str(task_error)}"
                logger.error(error_msg)
                results.append((False, error_msg))
        
        summary_msg = f"批量绘制完成，成功: {success_count}/{len(layouts_data)}"
        logger.info(summary_msg)
        return success_count > 0, results
        
    except Exception as e:
        error_msg = f"批量绘制发生严重错误: {str(e)}"
        logger.error(error_msg)
        if not results:
            results = [(False, error_msg) for _ in layouts_data]
        return False, results
        
    finally:
        if cad:
            cad.close()


class FastModeContext:
    """快速模式上下文管理器"""
    def __init__(self, cad_interface: CADInterface):
        self.cad = cad_interface
        
    def __enter__(self):
        self.cad.enable_fast_mode()
        return self.cad
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cad.disable_fast_mode()


def fast_mode(cad_interface: CADInterface) -> FastModeContext:
    """快速模式上下文管理器辅助函数"""
    return FastModeContext(cad_interface)
