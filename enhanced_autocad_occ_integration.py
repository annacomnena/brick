# -*- coding: utf-8 -*-
"""
Enhanced AutoCAD to OCC Integration Demo

This script demonstrates how to integrate the enhanced polyline coordinate extraction
with OCC curve reconstruction to create true geometric curves instead of tessellated approximations.
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'tile_optimizer'))

from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection
from tile_optimizer.tileopt.geom_occ.occ_adapters.cad_autocad_enhanced import EnhancedAutoCADImporter


class AutoCADOCCBridge:
    """
    Bridge class that connects enhanced AutoCAD extraction with OCC curve construction.
    
    This class demonstrates how to use the enhanced coordinate extraction to build
    proper OCC geometric curves instead of just tessellated approximations.
    """
    
    def __init__(self):
        self.autocad_manager = None
        self.occ_importer = EnhancedAutoCADImporter()
        self.connected = False
    
    def connect_to_autocad(self):
        """Initialize AutoCAD connection."""
        try:
            self.autocad_manager = AutoCADConnection()
            self.connected = True
            print("✓ AutoCAD连接已建立")
            return True
        except Exception as e:
            print(f"✗ AutoCAD连接失败: {e}")
            return False
    
    def extract_and_convert_polyline(self, object_id: int, method: str = "enhanced"):
        """
        Extract polyline data and convert to OCC curves using different methods.
        
        Args:
            object_id: AutoCAD object ID
            method: "basic", "enhanced_tessellated", or "enhanced_curves"
        
        Returns:
            Dict with conversion results and performance metrics
        """
        if not self.connected:
            return {"error": "Not connected to AutoCAD"}
        
        results = {
            "method": method,
            "success": False,
            "geometry": None,
            "metadata": {},
            "performance": {}
        }
        
        try:
            if method == "basic":
                # Traditional method: only vertices, straight lines
                coords_res = self.autocad_manager.get_polyline_coordinates(object_id)
                # 兼容新旧返回：优先dict{'success','data'}，否则退回list
                if isinstance(coords_res, dict):
                    if not coords_res.get("success", False):
                        results["error"] = coords_res.get("error", "获取多段线坐标失败")
                        return results
                    coords = coords_res.get("data", []) or []
                else:
                    coords = coords_res or []
                results["metadata"]["original_vertices"] = len(coords)
                results["metadata"]["total_points"] = len(coords)
                results["metadata"]["arc_segments"] = 0
                results["geometry"] = "Basic wire with straight segments only"
                
            elif method == "enhanced_tessellated":
                # Enhanced method: bulge processing with tessellation
                enhanced_result = self.autocad_manager.get_polyline_coordinates_enhanced(
                    object_id, max_angle_deg=10.0, max_length=100.0
                )
                
                if enhanced_result["success"]:
                    results["metadata"] = enhanced_result["metadata"]
                    results["geometry"] = f"Tessellated wire with {len(enhanced_result['data'])} points"
                else:
                    results["error"] = enhanced_result.get("error", "Unknown error")
                    return results
                    
            elif method == "enhanced_curves":
                # Enhanced method: true OCC curves (conceptual)
                enhanced_result = self.autocad_manager.get_polyline_coordinates_enhanced(
                    object_id, max_angle_deg=10.0, max_length=100.0
                )
                
                if enhanced_result["success"]:
                    results["metadata"] = enhanced_result["metadata"]
                    # In a full implementation, this would create actual OCC curves
                    results["geometry"] = "True OCC wire with circular arc segments"
                else:
                    results["error"] = enhanced_result.get("error", "Unknown error")
                    return results
            
            results["success"] = True
            
        except Exception as e:
            results["error"] = str(e)
        
        return results
    
    def compare_methods(self, object_id: int):
        """Compare all three methods for the same polyline."""
        print(f"\n=== 比较多段线处理方法 (ObjectID: {object_id}) ===")
        
        methods = ["basic", "enhanced_tessellated", "enhanced_curves"]
        results = {}
        
        for method in methods:
            print(f"\n测试方法: {method}")
            result = self.extract_and_convert_polyline(object_id, method)
            results[method] = result
            
            if result["success"]:
                metadata = result["metadata"]
                print(f"  ✓ 成功")
                print(f"  - 原始顶点数: {metadata.get('original_vertices', 'N/A')}")
                print(f"  - 总点数: {metadata.get('total_points', 'N/A')}")
                print(f"  - 圆弧段数: {metadata.get('arc_segments', 'N/A')}")
                print(f"  - 几何类型: {result['geometry']}")
            else:
                print(f"  ✗ 失败: {result.get('error', 'Unknown error')}")
        
        return results
    
    def demonstrate_workflow_differences(self):
        """演示不同工作流程的差异。"""
        print("\n" + "=" * 60)
        print("AutoCAD曲线处理工作流程对比")
        print("=" * 60)
        
        workflows = [
            {
                "name": "传统pyclipper路径",
                "steps": [
                    "1. AutoCAD多段线选择",
                    "2. 基础坐标提取 (仅顶点)",
                    "3. 直线段连接",
                    "4. 网格生成",
                    "5. pyclipper裁切处理"
                ],
                "pros": ["实现简单", "性能稳定"],
                "cons": ["丢失圆弧信息", "几何精度低", "复杂曲线失真"]
            },
            {
                "name": "增强pyclipper路径 (已实现)",
                "steps": [
                    "1. AutoCAD多段线选择",
                    "2. 增强坐标提取 (bulge处理)",
                    "3. 圆弧段自适应离散化",
                    "4. 高密度点网格生成",
                    "5. pyclipper精确裁切"
                ],
                "pros": ["保持几何精度", "支持复杂曲线", "向后兼容"],
                "cons": ["点数增加", "内存使用较高", "仍是近似方法"]
            },
            {
                "name": "增强OCC路径 (概念设计)",
                "steps": [
                    "1. AutoCAD多段线选择",
                    "2. 增强坐标提取 (bulge处理)",
                    "3. 真实OCC圆弧曲线构建",
                    "4. OCC几何运算",
                    "5. 精确布尔操作和分析"
                ],
                "pros": ["真实几何表示", "精确计算", "高效内存使用", "支持复杂操作"],
                "cons": ["实现复杂", "需要OCC深度集成", "学习曲线陡峭"]
            }
        ]
        
        for i, workflow in enumerate(workflows, 1):
            print(f"\n{i}. {workflow['name']}")
            print("-" * 40)
            
            print("处理步骤:")
            for step in workflow['steps']:
                print(f"   {step}")
            
            print(f"\n优点: {', '.join(workflow['pros'])}")
            print(f"缺点: {', '.join(workflow['cons'])}")
    
    def show_implementation_roadmap(self):
        """显示完整实现路线图。"""
        print("\n" + "=" * 60)
        print("OCC路径完整实现路线图")
        print("=" * 60)
        
        phases = [
            {
                "phase": "阶段1: 基础集成 (已完成)",
                "tasks": [
                    "✓ 增强版多段线坐标提取实现",
                    "✓ bulge值处理和圆弧离散化",
                    "✓ AutoCAD连接器集成",
                    "✓ 测试验证框架"
                ]
            },
            {
                "phase": "阶段2: OCC曲线构建 (设计完成)",
                "tasks": [
                    "✓ EnhancedAutoCADImporter类设计",
                    "✓ bulge到OCC圆弧转换算法",
                    "✓ 真实曲线构建方法",
                    "○ AutoCAD COM直接bulge访问"
                ]
            },
            {
                "phase": "阶段3: 完整实现 (待开发)",
                "tasks": [
                    "○ AutoCAD COM bulge提取实现",
                    "○ OCC圆弧边缘构建测试",
                    "○ 复杂多段线处理验证",
                    "○ 性能优化和错误处理"
                ]
            },
            {
                "phase": "阶段4: 系统集成 (待开发)",
                "tasks": [
                    "○ 与现有OCC工作流集成",
                    "○ 瓦片优化算法适配",
                    "○ 用户界面集成",
                    "○ 文档和示例更新"
                ]
            }
        ]
        
        for phase_info in phases:
            print(f"\n{phase_info['phase']}")
            print("-" * 50)
            for task in phase_info['tasks']:
                status = "✓" if task.startswith("✓") else "○"
                task_name = task[2:]  # Remove status symbol
                print(f"  {status} {task_name}")
    
    def disconnect(self):
        """断开AutoCAD连接。"""
        if self.autocad_manager:
            try:
                # AutoCAD manager会自动处理清理
                self.connected = False
                print("✓ AutoCAD连接已断开")
            except Exception as e:
                print(f"⚠ 断开连接时出现警告: {e}")


def main():
    """主演示函数。"""
    print("Enhanced AutoCAD to OCC Integration Demo")
    print("=" * 60)
    
    # 创建桥接器
    bridge = AutoCADOCCBridge()
    
    # 演示工作流程差异
    bridge.demonstrate_workflow_differences()
    
    # 显示实现路线图
    bridge.show_implementation_roadmap()
    
    print("\n" + "=" * 60)
    print("关键优势总结")
    print("=" * 60)
    
    advantages = [
        "🎯 几何精度: 从近似离散化提升到真实曲线表示",
        "⚡ 性能优化: 减少内存使用，提高计算效率",
        "🔧 功能扩展: 支持复杂的OCC几何运算和分析",
        "🔄 向后兼容: 保持与现有pyclipper路径的兼容性",
        "📈 可扩展性: 为未来的高级几何处理奠定基础"
    ]
    
    for advantage in advantages:
        print(f"  {advantage}")
    
    print("\n下一步建议:")
    print("1. 实现AutoCAD COM的直接bulge值访问")
    print("2. 完成OCC圆弧边缘构建和测试")
    print("3. 集成到现有的瓦片优化工作流中")
    print("4. 性能基准测试和优化")
    
    # 如果在AutoCAD环境中，可以尝试连接测试
    print(f"\n注意: 实际测试需要运行中的AutoCAD实例")
    print("使用方法:")
    print("```python")
    print("bridge = AutoCADOCCBridge()")
    print("if bridge.connect_to_autocad():")
    print("    results = bridge.compare_methods(object_id=12345)")
    print("    bridge.disconnect()")
    print("```")


if __name__ == "__main__":
    main()
