# -*- coding: utf-8 -*-
"""
AutoCAD COM连接管理器的核心模块。
负责线程管理、队列调度和提供线程安全的公共接口。
"""
import threading
import queue
import uuid
import time
from typing import Any, Tuple

from . import constants, utils
from .operations import COMMAND_MAP

class AutoCADConnection:
    """
    线程安全的AutoCAD连接管理器。
    通过专用的COM线程和请求队列，为多线程环境提供安全的AutoCAD操作接口。
    """
    
    def __init__(self):
        self._com_thread = None  # 将用于执行所有COM操作的专用线程
        self._request_queue = queue.Queue()
        self._result_dict = {}
        self._shutdown_event = threading.Event()
        self._current_prog_id: str | None = None  # 记录最近一次成功连接的ProgID
        print(f"[ACAD_CONN INIT] 管理器初始化完成")

    # === 核心调度方法 ===

    def _start_com_thread(self):
        """
        专用COM线程的入口点。
        该线程在一个循环中运行，处理来自队列的请求。
        """
        print(f"[ACAD_CONN THREAD] COM线程启动: {threading.current_thread().name}")
        
        # 不再在线程级别初始化COM，每个操作自己负责
        # import pythoncom
        # pythoncom.CoInitialize()
        
        while not self._shutdown_event.is_set():
            try:
                # 使用带超时的get，避免线程永久阻塞
                request = self._request_queue.get(timeout=0.1)
                
                # 执行操作
                # 注意：现在每个操作函数内部自己处理COM初始化和反初始化
                success, result = self._execute_com_operation(
                    request['command'],
                    *request['args'],
                    **request['kwargs']
                )
                
                # 将结果放回
                self._result_dict[request['request_id']] = (success, result)
                self._request_queue.task_done()

            except queue.Empty:
                # 队列为空是正常情况，继续循环
                continue
            except Exception as e:
                print(f"[ACAD_CONN THREAD ERROR] COM线程处理请求时发生错误: {e}")
                # 如果请求仍在处理中，将错误信息返回
                if 'request' in locals() and 'request_id' in request:
                    self._result_dict[request['request_id']] = (False, str(e))
        
        print(f"[ACAD_CONN THREAD] COM线程循环已退出")

    def _execute_com_operation(self, command: str, *args, **kwargs) -> Tuple[bool, Any]:
        """
        在COM线程中，根据命令分派并执行相应的底层操作。
        """
        print(f"[ACAD_CONN DEBUG] COMThread: Executing command: {command}")
        try:
            if self._shutdown_event.is_set():
                return (False, "连接已关闭")
            
            if command in COMMAND_MAP:
                execute_func = COMMAND_MAP[command]
                # 新架构的操作不再需要 manager 实例，它们通过 kwargs 接收 prog_id
                # 旧架构的操作仍然需要 manager 实例作为第一个参数
                new_style_commands = {
                    'set_active_document', 'get_active_selection',
                    'get_polyline_coordinates', 'get_polyline_coordinates_enhanced',
                    'get_polyline_bulge_data',
                    'draw_polygon', 'create_layer', 'create_new_document', 'save_document',
                    'add_points', 'delete_points_in_polyline', 'regen',
                    'set_variable', 'zoom_extents', 'translate_points',
                    'is_connected', 'get_documents', 'tessellate_object',
                    'get_active_document', 'draw_polygons_batch'
                }
                if command in new_style_commands:
                    result = execute_func(*args, **kwargs)
                else:
                    result = execute_func(self, *args, **kwargs)
                return True, result
            else:
                return False, f"Unknown command: {command}"

        except Exception as e:
            import traceback
            print(f"[ACAD_CONN ERROR] COMThread: Error executing '{command}': {str(e)}")
            traceback.print_exc()
            return (False, f"Operation '{command}' failed: {str(e)}")

    def execute_command(self, command: str, *args, **kwargs) -> Any:
        """
        线程安全的命令执行入口。
        将命令放入队列，等待COM线程处理，并阻塞等待结果返回。
        """
        if self._shutdown_event.is_set() and command != 'connect':
            raise ConnectionError("连接已关闭，无法执行命令")

        request_id = str(uuid.uuid4())
        self._request_queue.put({
            'command': command,
            'args': args,
            'kwargs': kwargs,
            'request_id': request_id
        })

        # 为所有只读的状态检查操作设置一个较短的超时，以快速失败
        short_timeout_commands = [
            'is_connected',
            'get_document_list',
            'get_active_selection'
        ]
        is_short_timeout_cmd = command in short_timeout_commands
        timeout = 2 if is_short_timeout_cmd else 60

        start_time = time.time()
        while time.time() - start_time < timeout:
            if request_id in self._result_dict:
                success, result = self._result_dict.pop(request_id)
                if success:
                    return result
                # 对于快速失败的命令，如果失败（包括超时），不要抛出异常，而是返回一个表明失败的值
                if is_short_timeout_cmd:
                    return False if command == 'is_connected' else None
                raise ConnectionError(result)
            time.sleep(0.01)

        # 如果快速失败的命令超时，返回一个表明失败的值
        if is_short_timeout_cmd:
            print(f"[CONN CHECK WARN] '{command}' 操作超时，返回失败状态。")
            return False if command == 'is_connected' else None

        raise TimeoutError(f"'{command}' 操作超时")

    # === 公共API接口 (线程安全) ===

    def get_versions(self):
        """
        获取系统中所有可用的AutoCAD版本。
        此操作直接读取注册表，不涉及COM调用，因此无需通过命令队列。
        直接调用可以避免因COM线程阻塞而导致的超时。
        """
        try:
            # 直接调用工具函数，绕过COM线程队列
            return utils.scan_for_autocad_versions()
        except Exception as e:
            print(f"[GET VERSIONS ERROR] 直接扫描版本列表失败: {str(e)}")
            return []
    
    def connect(self, prog_id: str = None) -> bool:
        """连接AutoCAD并启动COM处理线程"""
        try:
            # 如果COM线程尚未运行，则启动它
            if self._com_thread is None or not self._com_thread.is_alive():
                self._shutdown_event.clear()
                self._com_thread = threading.Thread(target=self._start_com_thread, name="AutoCADComThread")
                self._com_thread.daemon = True
                self._com_thread.start()
            
            result = self.execute_command('connect', prog_id=prog_id)
            if result:
                # 记录当前成功连接的ProgID，供后续操作使用
                self._current_prog_id = prog_id
                # 连接成功后，等待一小段时间，确保AutoCAD COM对象完全稳定
                time.sleep(0.5) # 0.5秒的延迟
            return result
        except Exception as e:
            print(f"[CONN ERROR] 连接失败: {str(e)}")
            return False

    def is_connected(self) -> bool:
        """检查连接状态"""
        try:
            # 如果COM线程不存在或未运行，则肯定未连接
            if self._com_thread is None or not self._com_thread.is_alive():
                return False
            # 确保将会话ProgID传递给is_connected操作
            return self.execute_command('is_connected', prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[CONN CHECK ERROR] 连接检查失败: {str(e)}")
            return False

    def close(self):
        """安全关闭连接并停止COM线程"""
        try:
            if not self._shutdown_event.is_set():
                print("[ACAD_CONN] 正在关闭连接...")
                self.execute_command('close')
                self._shutdown_event.set()
                if self._com_thread and self._com_thread.is_alive():
                    self._com_thread.join(timeout=5) # 等待线程结束
                print("[ACAD_CONN] 连接已关闭")
        except Exception as e:
            print(f"[CLOSE ERROR] 关闭连接时出错: {str(e)}")
        finally:
            self._shutdown_event.set()

    def get_documents(self):
        """获取所有打开的文档列表"""
        try:
            # 将当前连接的ProgID传递给底层操作，确保使用相同实例
            return self.execute_command('get_documents', prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[GET DOCS ERROR] 获取文档列表失败: {str(e)}")
            return {'success': False, 'error': str(e)}
        except Exception as e:
            print(f"[GET DOCS ERROR] 获取文档列表失败: {str(e)}")
            return {'success': False, 'error': str(e)}

    def set_active_document(self, doc_name: str) -> bool:
        """设置活动文档"""
        try:
            return self.execute_command('set_active_document', doc_name=doc_name, prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[SET ACTIVE DOC ERROR] 切换文档失败: {str(e)}")
            return {'success': False, 'error': str(e)}

    def create_new_document(self) -> bool:
        """创建新文档"""
        try:
            return self.execute_command('create_new_document', prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[NEW DOC ERROR] 创建新文档失败: {str(e)}")
            return False

    def save_document(self, file_path: str = None) -> bool:
        """保存文档"""
        try:
            return self.execute_command('save_document', prog_id=self._current_prog_id, file_path=file_path)
        except Exception as e:
            print(f"[SAVE DOC ERROR] 保存文档失败: {str(e)}")
            return False

    def create_layer(self, layer_name: str, color: int = 7, line_type: str = "Continuous") -> bool:
        """创建图层"""
        try:
            return self.execute_command('create_layer', layer_name=layer_name, prog_id=self._current_prog_id, color=color, line_type=line_type)
        except Exception as e:
            print(f"[CREATE LAYER ERROR] 创建图层失败: {str(e)}")
            return False
            
    def add_points(self, points: list) -> int:
        """向模型空间添加点"""
        try:
            return self.execute_command('add_points', points=points, prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[ADD POINTS ERROR] 添加点失败: {str(e)}")
            return 0

    def draw_polygon(self, vertices: list, layer_name: str = "0", closed: bool = True) -> int:
        """绘制多边形并返回其ObjectID"""
        try:
            return self.execute_command('draw_polygon', vertices=vertices, prog_id=self._current_prog_id, layer_name=layer_name, closed=closed)
        except Exception as e:
            print(f"[DRAW POLYGON ERROR] 绘制多边形失败: {str(e)}")
            return None

    def draw_polygons_batch(self, polygons_vertices: list, layer_name: str = "0", closed: bool = True) -> dict:
        """批量绘制多个多边形"""
        try:
            return self.execute_command('draw_polygons_batch', polygons_vertices=polygons_vertices, prog_id=self._current_prog_id, layer_name=layer_name, closed=closed)
        except Exception as e:
            print(f"[DRAW POLYGONS BATCH ERROR] 批量绘制多边形失败: {str(e)}")
            return {'success': False, 'error': str(e)}

    def translate_points(self, points: list, from_type: int, to_type: int) -> list:
        """坐标转换"""
        return self.execute_command('translate_points', points=points, from_type=from_type, to_type=to_type, prog_id=self._current_prog_id)

    def wcs_to_ucs(self, points: list) -> list:
        """WCS -> UCS"""
        return self.translate_points(points, constants.AC_WORLD, constants.AC_UCS)

    def ucs_to_wcs(self, points: list) -> list:
        """UCS -> WCS"""
        return self.translate_points(points, constants.AC_UCS, constants.AC_WORLD)

    def get_current_ucs(self):
        """获取当前UCS参数"""
        try:
            return self.execute_command('get_current_ucs')
        except Exception as e:
            print(f"[GET UCS ERROR] 获取UCS参数失败: {str(e)}")
            return None

    def get_active_selection(self) -> dict:
        """获取当前选择集中的多段线信息（统一返回dict）"""
        try:
            # 确保将会话ProgID传递给get_active_selection操作
            result = self.execute_command('get_active_selection', prog_id=self._current_prog_id)
            if result is None:
                return {'success': False, 'error': "获取选择集超时"}
            return result
        except Exception as e:
            print(f"[GET SELECTION ERROR] 获取选择集失败: {str(e)}")
            return {'success': False, 'error': str(e)}
 
    def get_polyline_coordinates(self, object_id: int) -> dict:
        """获取多段线的顶点坐标（仅顶点，不处理圆弧段），统一返回dict"""
        try:
            result = self.execute_command('get_polyline_coordinates', object_id=object_id, prog_id=self._current_prog_id)
            if result is None:
                return {'success': False, 'error': '获取多段线坐标超时'}
            return result
        except Exception as e:
            print(f"[GET COORDS ERROR] 获取多段线坐标失败: {str(e)}")
            return {'success': False, 'error': str(e)}

    def get_polyline_coordinates_enhanced(self, object_id: int, max_angle_deg: float = 10.0, max_length: float = 100.0) -> dict:
        """增强版多段线坐标提取，支持圆弧段展开
        
        Args:
            object_id: AutoCAD 对象ID
            max_angle_deg: 圆弧分段的最大角度（度），默认10度
            max_length: 圆弧分段的最大弦长，默认100单位
        
        Returns:
            Dict containing:
            - success: bool, 操作是否成功
            - data: List[List[float]], 完整的几何点列表
            - metadata: Dict, 包含原始顶点数、总点数、圆弧段数等信息
            - error: str, 错误信息（如果失败）
        """
        try:
            return self.execute_command(
                'get_polyline_coordinates_enhanced',
                object_id=object_id,
                max_angle_deg=max_angle_deg,
                max_length=max_length,
                prog_id=self._current_prog_id
            )
        except Exception as e:
            print(f"[GET COORDS ENHANCED ERROR] 增强版多段线坐标提取失败: {str(e)}")
            return {'success': False, 'error': str(e)}

    def get_polyline_bulge_data(self, object_id: int) -> dict:
        """获取多段线的完整bulge数据（为OCC真实曲线构建提供原始数据）
        
        Args:
            object_id: AutoCAD 对象ID
        
        Returns:
            Dict containing:
            - success: bool, 操作是否成功
            - vertices: List[Tuple[float, float, float]], 顶点坐标列表
            - bulges: List[float], 每个段的bulge值
            - closed: bool, 多段线是否封闭
            - layer: str, 图层名称
            - metadata: Dict, 额外的几何信息
            - error: str, 错误信息（如果失败）
        """
        try:
            return self.execute_command(
                'get_polyline_bulge_data',
                object_id=object_id,
                prog_id=self._current_prog_id
            )
        except Exception as e:
            print(f"[GET BULGE DATA ERROR] 获取bulge数据失败: {str(e)}")
            return {'success': False, 'error': str(e)}
 
    def tessellate_object(self, object_id: int, max_angle_deg: float = 10.0, max_length: float = 100.0) -> dict:
        """获取指定ID对象的离散化顶点坐标"""
        try:
            return self.execute_command(
                'tessellate_object',
                object_id=object_id,
                max_angle_deg=max_angle_deg,
                max_length=max_length,
                prog_id=self._current_prog_id
            )
        except Exception as e:
            print(f"[TESSELLATE ERROR] 离散化对象失败: {str(e)}")
            return None

    def get_active_document(self) -> Any:
        """获取当前活动文档对象"""
        try:
            return self.execute_command('get_active_document')
        except Exception as e:
            print(f"[GET DOC ERROR] 获取活动文档失败: {str(e)}")
            return None

    def zoom_extents(self) -> bool:
        """缩放至范围"""
        try:
            return self.execute_command('zoom_extents', prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[ZOOM EXTENTS ERROR] 缩放至范围失败: {str(e)}")
            return False

    def enable_fast_mode(self) -> bool:
        """启用快速模式（关闭重绘等）"""
        try:
            self.execute_command('set_variable', var_name="REGENMODE", value=0, prog_id=self._current_prog_id)
            self.execute_command('set_variable', var_name="LAYEREVAL", value=0, prog_id=self._current_prog_id)
            self.execute_command('set_variable', var_name="UNDOCTL", value=0, prog_id=self._current_prog_id)
            return True
        except Exception as e:
            print(f"[FAST MODE ERROR] 启用快速模式失败: {str(e)}")
            return False

    def disable_fast_mode(self) -> bool:
        """禁用快速模式"""
        try:
            self.execute_command('set_variable', var_name="REGENMODE", value=1, prog_id=self._current_prog_id)
            self.execute_command('set_variable', var_name="LAYEREVAL", value=1, prog_id=self._current_prog_id)
            self.execute_command('set_variable', var_name="UNDOCTL", value=1, prog_id=self._current_prog_id)
            self.execute_command('regen', prog_id=self._current_prog_id, regen_type=0)  # acActiveViewport
            return True
        except Exception as e:
            print(f"[FAST MODE ERROR] 禁用快速模式失败: {str(e)}")
            return False

    def delete_points_in_polyline(self, pline_vertices, coord_mode="WCS", point_layer=None):
        """删除给定闭合多段线内部的所有点"""
        try:
            return self.execute_command('delete_points_in_polyline',
                                        pline_vertices=pline_vertices,
                                        coord_mode=coord_mode,
                                        point_layer=point_layer,
                                        prog_id=self._current_prog_id)
        except Exception as e:
            print(f"[DEL POINTS ERROR] 删除点失败: {str(e)}")
            return 0