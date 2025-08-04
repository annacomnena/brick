"""
几何库抽象层 (Geometry Adapter)

提供统一的几何操作接口，支持多种底层几何库实现：
- ShapelyAdapter: 基于 Shapely 的实现
- OCCAdapter: 基于 pythonocc-core 的实现

通过抽象层隔离上层算法与底层几何库的耦合，支持平滑迁移和引擎切换。
"""

from abc import ABC, abstractmethod
from typing import List, Tuple, Optional, Any, Union, Dict
from enum import Enum
import math


class GeometryEngineType(Enum):
    """几何引擎类型枚举"""
    SHAPELY = "shapely"
    PYTHONOCC = "pythonocc"


class GeometryObject:
    """几何对象包装类，用于在不同引擎间传递几何数据"""
    
    def __init__(self, native_object: Any, engine_type: GeometryEngineType, metadata: Optional[Dict] = None):
        self.native_object = native_object  # 底层几何库的原生对象
        self.engine_type = engine_type      # 引擎类型
        self.metadata = metadata or {}      # 附加元数据
    
    def __repr__(self):
        return f"GeometryObject(engine={self.engine_type.value}, type={type(self.native_object).__name__})"


class CurveSegment:
    """曲线段定义，支持原生曲线数据"""
    
    def __init__(self, segment_type: str, **params):
        self.type = segment_type  # 'LINE', 'ARC', 'CIRCLE', 'BEZIER' 等
        self.params = params      # 曲线参数


class GeometryAdapter(ABC):
    """几何库抽象基类
    
    定义所有几何操作的标准接口，具体实现由子类提供。
    """
    
    def __init__(self, engine_type: GeometryEngineType):
        self.engine_type = engine_type
    
    # === 基础几何对象创建 ===
    
    @abstractmethod
    def create_polygon(self, points: List[Tuple[float, float]], 
                      holes: Optional[List[List[Tuple[float, float]]]] = None) -> GeometryObject:
        """
        创建多边形
        
        Args:
            points: 外边界顶点列表
            holes: 孔洞列表，每个孔洞为顶点列表
            
        Returns:
            几何对象
        """
        pass
    
    @abstractmethod
    def create_polygon_from_curves(self, curve_segments: List[CurveSegment]) -> GeometryObject:
        """
        从曲线段创建多边形（支持原生曲线）
        
        Args:
            curve_segments: 曲线段列表
            
        Returns:
            几何对象
        """
        pass
    
    @abstractmethod
    def create_rectangle(self, center: Tuple[float, float], width: float, height: float, 
                        angle: float = 0.0) -> GeometryObject:
        """
        创建矩形
        
        Args:
            center: 中心点坐标
            width: 宽度
            height: 高度
            angle: 旋转角度（弧度）
            
        Returns:
            几何对象
        """
        pass
    
    # === 几何属性查询 ===
    
    @abstractmethod
    def get_area(self, geometry: GeometryObject) -> float:
        """获取几何体面积"""
        pass
    
    @abstractmethod
    def get_vertices(self, geometry: GeometryObject) -> List[Tuple[float, float]]:
        """获取几何体顶点列表"""
        pass
    
    @abstractmethod
    def get_bounds(self, geometry: GeometryObject) -> Tuple[float, float, float, float]:
        """获取几何体边界框 (min_x, min_y, max_x, max_y)"""
        pass
    
    @abstractmethod
    def get_centroid(self, geometry: GeometryObject) -> Tuple[float, float]:
        """获取几何体质心"""
        pass
    
    @abstractmethod
    def contains_point(self, geometry: GeometryObject, x: float, y: float) -> bool:
        """检查点是否在几何体内部"""
        pass
    
    # === 几何变换 ===
    
    @abstractmethod
    def translate(self, geometry: GeometryObject, dx: float, dy: float) -> GeometryObject:
        """平移几何体"""
        pass
    
    @abstractmethod
    def rotate(self, geometry: GeometryObject, angle: float, 
              origin: Optional[Tuple[float, float]] = None) -> GeometryObject:
        """
        旋转几何体
        
        Args:
            geometry: 几何对象
            angle: 旋转角度（弧度）
            origin: 旋转中心，None表示绕质心旋转
            
        Returns:
            旋转后的几何对象
        """
        pass
    
    @abstractmethod
    def scale(self, geometry: GeometryObject, scale_x: float, scale_y: float,
             origin: Optional[Tuple[float, float]] = None) -> GeometryObject:
        """缩放几何体"""
        pass
    
    # === 布尔运算 ===
    
    @abstractmethod
    def intersection(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        """计算两个几何体的交集"""
        pass
    
    @abstractmethod
    def union(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        """计算两个几何体的并集"""
        pass
    
    @abstractmethod
    def difference(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        """计算两个几何体的差集"""
        pass
    
    # === 几何关系判断 ===
    
    @abstractmethod
    def intersects(self, geom1: GeometryObject, geom2: GeometryObject) -> bool:
        """判断两个几何体是否相交"""
        pass
    
    @abstractmethod
    def contains(self, container: GeometryObject, contained: GeometryObject) -> bool:
        """判断一个几何体是否包含另一个"""
        pass
    
    @abstractmethod
    def contains_point(self, geometry: GeometryObject, point: Tuple[float, float]) -> bool:
        """判断几何体是否包含指定点"""
        pass
    
    @abstractmethod
    def overlaps(self, geom1: GeometryObject, geom2: GeometryObject) -> bool:
        """判断两个几何体是否重叠"""
        pass
    
    # === 距离计算 ===
    
    @abstractmethod
    def distance(self, geom1: GeometryObject, geom2: GeometryObject) -> float:
        """计算两个几何体之间的最短距离"""
        pass
    
    @abstractmethod
    def distance_to_point(self, geometry: GeometryObject, point: Tuple[float, float]) -> float:
        """计算几何体到点的最短距离"""
        pass
    
    # === 几何简化和优化 ===
    
    @abstractmethod
    def simplify(self, geometry: GeometryObject, tolerance: float) -> GeometryObject:
        """简化几何体，去除冗余顶点"""
        pass
    
    @abstractmethod
    def buffer(self, geometry: GeometryObject, distance: float) -> GeometryObject:
        """对几何体进行缓冲区操作"""
        pass
    
    # === 几何验证 ===
    
    @abstractmethod
    def is_valid(self, geometry: GeometryObject) -> bool:
        """检查几何体是否有效"""
        pass
    
    @abstractmethod
    def is_empty(self, geometry: GeometryObject) -> bool:
        """检查几何体是否为空"""
        pass
    
    # === 高级操作 ===
    
    @abstractmethod
    def snap_to_grid(self, geometry: GeometryObject, grid_size: float) -> GeometryObject:
        """将几何体吸附到网格"""
        pass
    
    @abstractmethod
    def tessellate(self, geometry: GeometryObject, tolerance: float) -> List[Tuple[float, float]]:
        """将几何体（包括曲线）离散化为顶点列表"""
        pass


class ShapelyAdapter(GeometryAdapter):
    """基于 Shapely 的几何适配器实现"""
    
    def __init__(self):
        super().__init__(GeometryEngineType.SHAPELY)
        
        # 延迟导入 Shapely
        try:
            from shapely.geometry import Polygon, Point
            from shapely.affinity import translate, rotate, scale
            from shapely.ops import unary_union
            self._shapely_available = True
        except ImportError:
            self._shapely_available = False
            raise ImportError("Shapely 库未安装，无法使用 ShapelyAdapter")
    
    def create_polygon(self, points: List[Tuple[float, float]], 
                      holes: Optional[List[List[Tuple[float, float]]]] = None) -> GeometryObject:
        from shapely.geometry import Polygon
        
        shapely_polygon = Polygon(points, holes)
        return GeometryObject(shapely_polygon, self.engine_type)
    
    def create_polygon_from_curves(self, curve_segments: List[CurveSegment]) -> GeometryObject:
        # Shapely 不支持原生曲线，将曲线离散化为顶点
        points = []
        for segment in curve_segments:
            if segment.type == 'LINE':
                points.extend([segment.params['start'], segment.params['end']])
            elif segment.type == 'ARC':
                # 将圆弧离散化
                arc_points = self._discretize_arc(
                    segment.params['center'],
                    segment.params['radius'],
                    segment.params['start_angle'],
                    segment.params['end_angle']
                )
                points.extend(arc_points)
            # 其他曲线类型的处理...
        
        return self.create_polygon(points)
    
    def _discretize_arc(self, center: Tuple[float, float], radius: float,
                       start_angle: float, end_angle: float, num_points: int = 20) -> List[Tuple[float, float]]:
        """将圆弧离散化为点列表"""
        points = []
        cx, cy = center
        
        angle_step = (end_angle - start_angle) / num_points
        for i in range(num_points + 1):
            angle = start_angle + i * angle_step
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            points.append((x, y))
        
        return points
    
    def create_rectangle(self, center: Tuple[float, float], width: float, height: float, 
                        angle: float = 0.0) -> GeometryObject:
        from shapely.geometry import box
        from shapely.affinity import rotate
        
        cx, cy = center
        half_w, half_h = width / 2, height / 2
        
        # 创建轴对齐的矩形
        rect = box(cx - half_w, cy - half_h, cx + half_w, cy + half_h)
        
        # 如果需要旋转
        if angle != 0:
            rect = rotate(rect, math.degrees(angle), origin=center)
        
        return GeometryObject(rect, self.engine_type)
    
    def get_area(self, geometry: GeometryObject) -> float:
        return geometry.native_object.area
    
    def get_vertices(self, geometry: GeometryObject) -> List[Tuple[float, float]]:
        return list(geometry.native_object.exterior.coords[:-1])
    
    def get_bounds(self, geometry: GeometryObject) -> Tuple[float, float, float, float]:
        return geometry.native_object.bounds
    
    def get_centroid(self, geometry: GeometryObject) -> Tuple[float, float]:
        centroid = geometry.native_object.centroid
        return (centroid.x, centroid.y)
    
    def contains_point(self, geometry: GeometryObject, x: float, y: float) -> bool:
        from shapely.geometry import Point
        point = Point(x, y)
        return geometry.native_object.contains(point) or geometry.native_object.touches(point)
    
    def translate(self, geometry: GeometryObject, dx: float, dy: float) -> GeometryObject:
        from shapely.affinity import translate
        
        translated = translate(geometry.native_object, xoff=dx, yoff=dy)
        return GeometryObject(translated, self.engine_type)
    
    def rotate(self, geometry: GeometryObject, angle: float, 
              origin: Optional[Tuple[float, float]] = None) -> GeometryObject:
        from shapely.affinity import rotate
        
        if origin is None:
            origin = 'centroid'
        
        rotated = rotate(geometry.native_object, math.degrees(angle), origin=origin)
        return GeometryObject(rotated, self.engine_type)
    
    def scale(self, geometry: GeometryObject, scale_x: float, scale_y: float,
             origin: Optional[Tuple[float, float]] = None) -> GeometryObject:
        from shapely.affinity import scale
        
        if origin is None:
            origin = 'centroid'
        
        scaled = scale(geometry.native_object, xfact=scale_x, yfact=scale_y, origin=origin)
        return GeometryObject(scaled, self.engine_type)
    
    def intersection(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        result = geom1.native_object.intersection(geom2.native_object)
        return GeometryObject(result, self.engine_type)
    
    def union(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        result = geom1.native_object.union(geom2.native_object)
        return GeometryObject(result, self.engine_type)
    
    def difference(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        result = geom1.native_object.difference(geom2.native_object)
        return GeometryObject(result, self.engine_type)

    def union_many(self, geometries: List[GeometryObject]) -> GeometryObject:
        """计算多个几何体的并集"""
        from shapely.ops import unary_union
        native_geoms = [g.native_object for g in geometries]
        result = unary_union(native_geoms)
        return GeometryObject(result, self.engine_type)
    
    def intersects(self, geom1: GeometryObject, geom2: GeometryObject) -> bool:
        return geom1.native_object.intersects(geom2.native_object)
    
    def contains(self, container: GeometryObject, contained: GeometryObject) -> bool:
        return container.native_object.contains(contained.native_object)
    
    def contains_point(self, geometry: GeometryObject, point: Tuple[float, float]) -> bool:
        from shapely.geometry import Point
        return geometry.native_object.contains(Point(point))
    
    def overlaps(self, geom1: GeometryObject, geom2: GeometryObject) -> bool:
        return geom1.native_object.overlaps(geom2.native_object)
    
    def distance(self, geom1: GeometryObject, geom2: GeometryObject) -> float:
        return geom1.native_object.distance(geom2.native_object)
    
    def distance_to_point(self, geometry: GeometryObject, point: Tuple[float, float]) -> float:
        from shapely.geometry import Point
        return geometry.native_object.distance(Point(point))
    
    def simplify(self, geometry: GeometryObject, tolerance: float) -> GeometryObject:
        simplified = geometry.native_object.simplify(tolerance)
        return GeometryObject(simplified, self.engine_type)
    
    def buffer(self, geometry: GeometryObject, distance: float) -> GeometryObject:
        buffered = geometry.native_object.buffer(distance)
        return GeometryObject(buffered, self.engine_type)
    
    def is_valid(self, geometry: GeometryObject) -> bool:
        return geometry.native_object.is_valid
    
    def is_empty(self, geometry: GeometryObject) -> bool:
        return geometry.native_object.is_empty
    
    def snap_to_grid(self, geometry: GeometryObject, grid_size: float) -> GeometryObject:
        from shapely.ops import snap
        # 简单实现：将顶点吸附到网格
        vertices = self.get_vertices(geometry)
        snapped_vertices = [
            (round(x / grid_size) * grid_size, round(y / grid_size) * grid_size)
            for x, y in vertices
        ]
        return self.create_polygon(snapped_vertices)
    
    def tessellate(self, geometry: GeometryObject, tolerance: float) -> List[Tuple[float, float]]:
        # Shapely 几何体已经是离散的，直接返回顶点
        return self.get_vertices(geometry)


class OCCAdapter(GeometryAdapter):
    """基于 pythonocc-core 的几何适配器实现"""
    
    def __init__(self):
        super().__init__(GeometryEngineType.PYTHONOCC)
        
        # 延迟导入 pythonocc-core
        try:
            from OCC.Core.gp import gp_Pnt, gp_Vec, gp_Dir
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
            from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Common, BRepAlgoAPI_Fuse
            from OCC.Core.GProp import GProp_GProps
            from OCC.Core.BRepGProp import BRepGProp_Face
            self._occ_available = True
        except ImportError:
            self._occ_available = False
            raise ImportError("pythonocc-core 库未安装，无法使用 OCCAdapter")
    
    def create_wire(self, points: List[Tuple[float, float]]) -> Any:
        """Creates an OCC TopoDS_Wire from a list of points."""
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
        
        polygon_builder = BRepBuilderAPI_MakePolygon()
        for x, y in points:
            polygon_builder.Add(gp_Pnt(x, y, 0.0))
        polygon_builder.Close()

        if not polygon_builder.IsDone():
            raise RuntimeError("Failed to create wire from points.")
        
        return polygon_builder.Wire()

    def create_face(self, outer_wire: Any, inner_wires: Optional[List[Any]] = None) -> Any:
        """Creates an OCC TopoDS_Face from an outer wire and optional inner wires (holes)."""
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeFace

        face_builder = BRepBuilderAPI_MakeFace(outer_wire)
        if inner_wires:
            for hole_wire in inner_wires:
                face_builder.Add(hole_wire)
        
        if not face_builder.IsDone():
            raise RuntimeError("Failed to build face from wires.")
            
        return face_builder.Face()

    def create_polygon(self, points: List[Tuple[float, float]],
                      holes: Optional[List[List[Tuple[float, float]]]] = None) -> GeometryObject:
        """Creates a polygon (face) with optional holes."""
        outer_wire = self.create_wire(points)
        
        hole_wires = []
        if holes:
            for hole_points in holes:
                hole_wires.append(self.create_wire(hole_points))
        
        face = self.create_face(outer_wire, hole_wires)
        return GeometryObject(face, self.engine_type)
    
    def create_polygon_from_curves(self, curve_segments: List[CurveSegment]) -> GeometryObject:
        # TODO: 实现原生曲线支持
        raise NotImplementedError("OCCAdapter 曲线支持尚未实现")
    
    def create_rectangle(self, center: Tuple[float, float], width: float, height: float, 
                        angle: float = 0.0) -> GeometryObject:
        """创建矩形几何体"""
        cx, cy = center
        half_w, half_h = width / 2.0, height / 2.0
        
        # 创建矩形顶点（逆时针方向）
        points = [
            (cx - half_w, cy - half_h),  # 左下
            (cx + half_w, cy - half_h),  # 右下
            (cx + half_w, cy + half_h),  # 右上
            (cx - half_w, cy + half_h)   # 左上
        ]
        
        # 创建基本矩形
        rectangle = self.create_polygon(points)
        
        # 如果需要旋转
        if abs(angle) > 1e-10:
            rectangle = self.rotate(rectangle, angle, center)
        
        return rectangle
    
    def create_point(self, x: float, y: float, z: float = 0.0) -> GeometryObject:
        """Creates a point geometry object (TopoDS_Vertex)."""
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        
        occ_point = gp_Pnt(x, y, z)
        vertex = BRepBuilderAPI_MakeVertex(occ_point).Vertex()
        return GeometryObject(vertex, self.engine_type)

    def transform_point(self, point_geom: GeometryObject, transform: Any) -> GeometryObject:
        """Applies a transformation to a point geometry object."""
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform

        if point_geom.engine_type != self.engine_type:
            raise TypeError("Mismatched geometry engine types.")

        # The transform object 'trsf' is expected to be a gp_Trsf
        transform_op = BRepBuilderAPI_Transform(point_geom.native_object, transform)
        if not transform_op.IsDone():
            raise RuntimeError("Point transformation failed.")
        
        result = transform_op.Shape()
        return GeometryObject(result, self.engine_type)

    def get_point_coordinates(self, point_geom: GeometryObject) -> Tuple[float, float, float]:
        """Extracts coordinates from a point geometry object."""
        from OCC.Core.BRep import BRep_Tool
        from OCC.Core.TopoDS import topods

        if point_geom.engine_type != self.engine_type:
            raise TypeError("Mismatched geometry engine types.")

        vertex = topods.Vertex(point_geom.native_object)
        point = BRep_Tool.Pnt(vertex)
        return (point.X(), point.Y(), point.Z())

    def get_area(self, geometry: GeometryObject) -> float:
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.BRepGProp import brepgprop
        
        props = GProp_GProps()
        brepgprop.SurfaceProperties(geometry.native_object, props)
        return props.Mass()
    
    def get_vertices(self, geometry: GeometryObject) -> List[Tuple[float, float]]:
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_WIRE, TopAbs_EDGE, TopAbs_VERTEX
        from OCC.Core.BRep import BRep_Tool
        from OCC.Core.TopoDS import topods
        from OCC.Core.BRepTools import BRepTools_WireExplorer
        
        vertices = []
        
        try:
            # 遍历所有的 Wire（线框）
            wire_explorer = TopExp_Explorer(geometry.native_object, TopAbs_WIRE)
            
            if wire_explorer.More():
                # 获取第一个（通常是外轮廓）Wire
                wire = topods.Wire(wire_explorer.Current())
                
                # 使用 WireExplorer 按正确顺序遍历边
                edge_explorer = BRepTools_WireExplorer(wire)
                
                while edge_explorer.More():
                    edge = edge_explorer.Current()
                    
                    # 获取边的起始顶点
                    vertex = topods.Vertex(edge_explorer.CurrentVertex())
                    point = BRep_Tool.Pnt(vertex)
                    
                    # 避免重复顶点（检查与最后一个顶点的距离）
                    new_point = (point.X(), point.Y())
                    if not vertices or self._distance_between_points(vertices[-1], new_point) > 1e-6:
                        vertices.append(new_point)
                    
                    edge_explorer.Next()
            
            # 如果没有找到 Wire，回退到原始方法（但去重）
            if not vertices:
                vertex_explorer = TopExp_Explorer(geometry.native_object, TopAbs_VERTEX)
                seen_points = set()
                
                while vertex_explorer.More():
                    vertex = vertex_explorer.Current()
                    point = BRep_Tool.Pnt(vertex)
                    point_tuple = (round(point.X(), 6), round(point.Y(), 6))
                    
                    if point_tuple not in seen_points:
                        vertices.append((point.X(), point.Y()))
                        seen_points.add(point_tuple)
                    
                    vertex_explorer.Next()
        
        except Exception as e:
            print(f"[OCCAdapter] get_vertices 出错，回退到简单方法: {e}")
            # 最简单的回退方法
            vertex_explorer = TopExp_Explorer(geometry.native_object, TopAbs_VERTEX)
            while vertex_explorer.More():
                vertex = vertex_explorer.Current()
                point = BRep_Tool.Pnt(vertex)
                vertices.append((point.X(), point.Y()))
                vertex_explorer.Next()
        
        return vertices
    
    def _distance_between_points(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """计算两点之间的距离"""
        return ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)**0.5
    
    def get_bounds(self, geometry: GeometryObject) -> Tuple[float, float, float, float]:
        from OCC.Core.Bnd import Bnd_Box
        from OCC.Core.BRepBndLib import BRepBndLib
        
        bbox = Bnd_Box()
        BRepBndLib.Add(geometry.native_object, bbox)
        
        xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
        return (xmin, ymin, xmax, ymax)
    
    def get_centroid(self, geometry: GeometryObject) -> Tuple[float, float]:
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.BRepGProp import BRepGProp_Face
        
        props = GProp_GProps()
        BRepGProp_Face(geometry.native_object, props)
        centroid = props.CentreOfMass()
        return (centroid.X(), centroid.Y())
    
    def contains_point(self, geometry: GeometryObject, x: float, y: float) -> bool:
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepClass import BRepClass_FaceClassifier
        from OCC.Core.TopAbs import TopAbs_IN, TopAbs_ON
        
        try:
            # 创建点
            point = gp_Pnt(x, y, 0.0)
            
            # 使用面分类器检查点是否在面内
            classifier = BRepClass_FaceClassifier()
            classifier.Perform(geometry.native_object, point, 1e-6)
            
            # 检查点的状态：IN（内部）或ON（边界上）都认为包含
            state = classifier.State()
            return state == TopAbs_IN or state == TopAbs_ON
            
        except Exception as e:
            # 如果pythonocc方法失败，回退到简单的边界框检查
            bounds = self.get_bounds(geometry)
            return (bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3])
    
    def translate(self, geometry: GeometryObject, dx: float, dy: float) -> GeometryObject:
        from OCC.Core.gp import gp_Vec, gp_Trsf
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
        
        # 创建平移变换
        trsf = gp_Trsf()
        vec = gp_Vec(dx, dy, 0.0)
        trsf.SetTranslation(vec)
        
        # 应用变换
        transform_op = BRepBuilderAPI_Transform(geometry.native_object, trsf)
        if not transform_op.IsDone():
            raise RuntimeError("平移变换失败")
        
        result = transform_op.Shape()
        return GeometryObject(result, self.engine_type)
    
    def rotate(self, geometry: GeometryObject, angle: float, 
              origin: Optional[Tuple[float, float]] = None) -> GeometryObject:
        from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Ax1, gp_Trsf
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
        
        # 设置旋转中心
        if origin is None:
            # 使用几何体质心作为旋转中心
            centroid = self.get_centroid(geometry)
            origin = centroid
        
        # 创建旋转轴（绕Z轴旋转）
        rotation_axis = gp_Ax1(gp_Pnt(origin[0], origin[1], 0.0), gp_Dir(0, 0, 1))
        
        # 创建旋转变换
        trsf = gp_Trsf()
        trsf.SetRotation(rotation_axis, angle)
        
        # 应用变换
        transform_op = BRepBuilderAPI_Transform(geometry.native_object, trsf)
        if not transform_op.IsDone():
            raise RuntimeError("旋转变换失败")
        
        result = transform_op.Shape()
        return GeometryObject(result, self.engine_type)
    
    def scale(self, geometry: GeometryObject, scale_x: float, scale_y: float,
             origin: Optional[Tuple[float, float]] = None) -> GeometryObject:
        from OCC.Core.gp import gp_Pnt, gp_GTrsf
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_GTransform
        
        # 设置缩放中心
        if origin is None:
            # 使用几何体质心作为缩放中心
            centroid = self.get_centroid(geometry)
            origin = centroid
        
        # 创建缩放变换矩阵
        gtrsf = gp_GTrsf()
        gtrsf.SetValue(1, 1, scale_x)
        gtrsf.SetValue(2, 2, scale_y)
        gtrsf.SetValue(3, 3, 1.0)
        
        # 处理缩放中心偏移
        if origin != (0.0, 0.0):
            # 先平移到原点，缩放，再平移回去
            ox, oy = origin
            gtrsf.SetValue(1, 4, ox * (1 - scale_x))
            gtrsf.SetValue(2, 4, oy * (1 - scale_y))
        
        # 应用变换
        transform_op = BRepBuilderAPI_GTransform(geometry.native_object, gtrsf)
        if not transform_op.IsDone():
            raise RuntimeError("缩放变换失败")
        
        result = transform_op.Shape()
        return GeometryObject(result, self.engine_type)
    
    def intersection(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
        
        intersection_op = BRepAlgoAPI_Common(geom1.native_object, geom2.native_object)
        intersection_op.Build()
        
        if not intersection_op.IsDone():
            raise RuntimeError("布尔交集运算失败")
        
        result = intersection_op.Shape()
        return GeometryObject(result, self.engine_type)
    
    def union(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse
        
        union_op = BRepAlgoAPI_Fuse(geom1.native_object, geom2.native_object)
        union_op.Build()
        
        if not union_op.IsDone():
            raise RuntimeError("布尔并集运算失败")
        
        result = union_op.Shape()
        return GeometryObject(result, self.engine_type)
    
    def difference(self, geom1: GeometryObject, geom2: GeometryObject) -> GeometryObject:
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut
        
        difference_op = BRepAlgoAPI_Cut(geom1.native_object, geom2.native_object)
        difference_op.Build()
        
        if not difference_op.IsDone():
            raise RuntimeError("布尔差集运算失败")
        
        result = difference_op.Shape()
        return GeometryObject(result, self.engine_type)
    
    def intersects(self, geom1: GeometryObject, geom2: GeometryObject) -> bool:
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
        
        try:
            intersection_op = BRepAlgoAPI_Common(geom1.native_object, geom2.native_object)
            intersection_op.Build()
            
            if not intersection_op.IsDone():
                return False
            
            result = intersection_op.Shape()
            
            # 检查结果是否为空
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_FACE
            explorer = TopExp_Explorer(result, TopAbs_FACE)
            return explorer.More()  # 如果有面，则相交
            
        except Exception:
            return False
    
    def contains(self, container: GeometryObject, contained: GeometryObject) -> bool:
        """判断一个几何体是否完全包含另一个几何体"""
        try:
            # 使用布尔运算检查包含关系
            # 如果 contained 完全在 container 内，则 container - contained 应该等于 container
            difference = self.difference(container, contained)
            container_area = self.get_area(container)
            difference_area = self.get_area(difference)
            
            # 如果面积相等，说明 contained 完全在 container 内
            return abs(container_area - difference_area) < 1e-10
            
        except Exception:
            return False
    
    def contains_point(self, geometry: GeometryObject, point: Tuple[float, float]) -> bool:
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepClass import BRepClass_FaceClassifier
        from OCC.Core.TopAbs import TopAbs_IN, TopAbs_ON, TopAbs_FACE
        from OCC.Core.TopExp import TopExp_Explorer
        
        test_point = gp_Pnt(point[0], point[1], 0.0)
        
        # 获取面
        explorer = TopExp_Explorer(geometry.native_object, TopAbs_FACE)
        if not explorer.More():
            return False
        
        face = explorer.Current()
        classifier = BRepClass_FaceClassifier(face, test_point, 1e-6)
        
        state = classifier.State()
        return state == TopAbs_IN or state == TopAbs_ON
    
    def overlaps(self, geom1: GeometryObject, geom2: GeometryObject) -> bool:
        """判断两个几何体是否重叠（相交但不包含）"""
        try:
            # 检查是否相交
            if not self.intersects(geom1, geom2):
                return False
            
            # 检查是否互相包含
            if self.contains(geom1, geom2) or self.contains(geom2, geom1):
                return False
            
            return True
        except Exception:
            return False
    
    def distance(self, geom1: GeometryObject, geom2: GeometryObject) -> float:
        """计算两个几何体之间的最短距离"""
        from OCC.Core.BRepExtrema import BRepExtrema_DistShapeShape
        
        try:
            dist_calc = BRepExtrema_DistShapeShape(geom1.native_object, geom2.native_object)
            dist_calc.Perform()
            
            if dist_calc.IsDone() and dist_calc.NbSolution() > 0:
                return dist_calc.Value()
            else:
                return float('inf')
        except Exception:
            return float('inf')
    
    def distance_to_point(self, geometry: GeometryObject, point: Tuple[float, float]) -> float:
        """计算几何体到点的最短距离"""
        from OCC.Core.gp import gp_Pnt
        from OCC.Core.BRepExtrema import BRepExtrema_DistShapeShape
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        
        try:
            # 创建点几何体
            test_point = gp_Pnt(point[0], point[1], 0.0)
            point_vertex = BRepBuilderAPI_MakeVertex(test_point).Vertex()
            
            # 计算距离
            dist_calc = BRepExtrema_DistShapeShape(geometry.native_object, point_vertex)
            dist_calc.Perform()
            
            if dist_calc.IsDone() and dist_calc.NbSolution() > 0:
                return dist_calc.Value()
            else:
                return float('inf')
        except Exception:
            return float('inf')
    
    def simplify(self, geometry: GeometryObject, tolerance: float) -> GeometryObject:
        raise NotImplementedError("OCCAdapter simplify 尚未实现")
    
    def buffer(self, geometry: GeometryObject, distance: float) -> GeometryObject:
        """对几何体进行缓冲区操作（简化实现）"""
        # 注意：OCC 的 buffer 操作比较复杂，这里提供一个简化版本
        # 实际使用中可能需要更精细的实现
        try:
            from OCC.Core.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
            from OCC.Core.GeomAbs import GeomAbs_Arc
            
            # 使用 OCC 的 offset 操作
            offset_op = BRepOffsetAPI_MakeOffsetShape()
            offset_op.PerformByJoin(geometry.native_object, distance, 1e-6)
            
            if offset_op.IsDone():
                result = offset_op.Shape()
                return GeometryObject(result, self.engine_type)
            else:
                raise RuntimeError("Buffer 操作失败")
                
        except Exception as e:
            # 如果 OCC buffer 失败，返回原几何体
            print(f"OCC buffer 操作失败: {e}，返回原几何体")
            return geometry
    
    def is_valid(self, geometry: GeometryObject) -> bool:
        from OCC.Core.BRepCheck import BRepCheck_Analyzer
        
        analyzer = BRepCheck_Analyzer(geometry.native_object)
        return analyzer.IsValid()
    
    def is_empty(self, geometry: GeometryObject) -> bool:
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_FACE
        
        explorer = TopExp_Explorer(geometry.native_object, TopAbs_FACE)
        return not explorer.More()  # 如果没有面，则为空
    
    def snap_to_grid(self, geometry: GeometryObject, grid_size: float) -> GeometryObject:
        raise NotImplementedError("OCCAdapter snap_to_grid 尚未实现")
    
    def tessellate(self, geometry: GeometryObject, tolerance: float) -> List[Tuple[float, float]]:
        raise NotImplementedError("OCCAdapter tessellate 尚未实现")


# === 工厂函数 ===

def get_geometry_adapter(engine: str = 'shapely') -> GeometryAdapter:
    """
    获取几何适配器实例
    
    Args:
        engine: 几何引擎名称 ('shapely' 或 'pythonocc')
        
    Returns:
        几何适配器实例
        
    Raises:
        ValueError: 不支持的引擎类型
        ImportError: 相关库未安装
    """
    engine = engine.lower()
    
    if engine == 'shapely':
        return ShapelyAdapter()
    elif engine == 'pythonocc':
        return OCCAdapter()
    else:
        raise ValueError(f"不支持的几何引擎: {engine}. 支持的引擎: 'shapely', 'pythonocc'")


def list_available_engines() -> List[str]:
    """
    列出可用的几何引擎
    
    Returns:
        可用引擎名称列表
    """
    available = []
    
    # 检查 Shapely
    try:
        import shapely
        available.append('shapely')
    except ImportError:
        pass
    
    # 检查 pythonocc-core
    try:
        import OCC
        available.append('pythonocc')
    except ImportError:
        pass
    
    return available


# === 便利函数 ===

def create_polygon_unified(points: List[Tuple[float, float]], 
                          holes: Optional[List[List[Tuple[float, float]]]] = None,
                          engine: str = 'shapely') -> GeometryObject:
    """
    统一的多边形创建函数
    
    Args:
        points: 外边界顶点列表
        holes: 孔洞列表
        engine: 几何引擎名称
        
    Returns:
        几何对象
    """
    adapter = get_geometry_adapter(engine)
    return adapter.create_polygon(points, holes)


def clip_polygons_unified(polygon1_points: List[Tuple[float, float]], 
                         polygon2_points: List[Tuple[float, float]],
                         engine: str = 'shapely') -> GeometryObject:
    """
    统一的多边形裁切函数
    
    Args:
        polygon1_points: 第一个多边形顶点列表
        polygon2_points: 第二个多边形顶点列表
        engine: 几何引擎名称
        
    Returns:
        裁切结果几何对象
    """
    adapter = get_geometry_adapter(engine)
    
    poly1 = adapter.create_polygon(polygon1_points)
    poly2 = adapter.create_polygon(polygon2_points)
    
    return adapter.intersection(poly1, poly2)
