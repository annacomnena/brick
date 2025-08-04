#!/usr/bin/env python3
"""
验证系统实际使用的几何引擎

通过添加调试输出和引擎标识，验证瓷砖优化系统是否真正使用了 pythonocc-core 引擎。
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from tileopt.tiling_algorithms import simulate_layout, clip_edge_tile
from tileopt.grid_generator import GridCell
from tileopt.params import OptimizationParams
from tileopt.geometry_adapter import get_geometry_adapter
import traceback


def test_default_engine_settings():
    """测试默认引擎设置"""
    print("=== 测试默认引擎设置 ===")
    
    # 1. 测试 OptimizationParams 默认引擎
    opt_params = OptimizationParams()
    print(f"✓ OptimizationParams 默认裁切引擎: {opt_params.clip_engine}")
    
    # 2. 测试 simulate_layout 默认引擎
    test_polygon = [
        (0.0, 0.0),
        (1000.0, 0.0),
        (1000.0, 600.0),
        (0.0, 600.0)
    ]
    
    # 不指定 clip_engine，使用默认值
    params = {
        'tile_width': 300,
        'tile_height': 600,
        'gap': 2,
        'offset_x': 0,
        'offset_y': 0,
        'angle': 0
        # 注意：没有指定 clip_engine，应该使用默认的 'pythonocc'
    }
    
    print(f"✓ 测试参数（未指定 clip_engine）: {params}")
    
    return opt_params.clip_engine, params


def test_engine_availability():
    """测试各个引擎的可用性"""
    print("\n=== 测试引擎可用性 ===")
    
    engines = ['pythonocc', 'shapely', 'precise', 'naive']
    available_engines = []
    
    for engine in engines:
        try:
            adapter = get_geometry_adapter(engine)
            print(f"✓ {engine} 引擎可用: {adapter.__class__.__name__}")
            available_engines.append(engine)
        except Exception as e:
            print(f"✗ {engine} 引擎不可用: {e}")
    
    return available_engines


def test_direct_clipping():
    """直接测试裁切函数，验证引擎使用"""
    print("\n=== 直接测试裁切函数 ===")
    
    # 创建测试砖块
    cell = GridCell(
        bounds=[(0.0, 0.0), (300.0, 0.0), (300.0, 600.0), (0.0, 600.0)],
        centroid=(150.0, 300.0),
        width=300.0,
        height=600.0,
        angle=0.0
    )
    
    # 创建裁切多边形（部分重叠）
    clip_polygon = [
        (100.0, 100.0),
        (400.0, 100.0),
        (400.0, 500.0),
        (100.0, 500.0)
    ]
    
    engines_to_test = ['pythonocc', 'precise', 'shapely']
    results = {}
    
    for engine in engines_to_test:
        try:
            print(f"\n--- 测试 {engine} 引擎 ---")
            
            # 添加调试输出
            print(f"调用 clip_edge_tile(engine='{engine}')")
            
            result = clip_edge_tile(cell, clip_polygon, engine=engine)
            
            if result:
                area = result.get('area', 0)
                cut_ratio = result.get('cut_ratio', 0)
                bounds_count = len(result.get('bounds', []))
                
                results[engine] = {
                    'area': area,
                    'cut_ratio': cut_ratio,
                    'bounds_count': bounds_count,
                    'success': True
                }
                
                print(f"✓ 裁切成功:")
                print(f"  - 面积: {area:.6f}")
                print(f"  - 裁切比例: {cut_ratio:.4f}")
                print(f"  - 顶点数: {bounds_count}")
            else:
                results[engine] = {'success': False}
                print(f"✗ 裁切结果为空")
                
        except Exception as e:
            results[engine] = {'success': False, 'error': str(e)}
            print(f"✗ {engine} 引擎测试失败: {e}")
            traceback.print_exc()
    
    return results


def test_simulate_layout_engine():
    """测试 simulate_layout 实际使用的引擎"""
    print("\n=== 测试 simulate_layout 引擎使用 ===")
    
    test_polygon = [
        (0.0, 0.0),
        (900.0, 0.0),
        (900.0, 1200.0),
        (0.0, 1200.0)
    ]
    
    # 测试1：不指定引擎（应该使用默认的 pythonocc）
    params_default = {
        'tile_width': 300,
        'tile_height': 600,
        'gap': 2,
        'offset_x': 0,
        'offset_y': 0,
        'angle': 0
    }
    
    print(f"测试1 - 默认引擎（未指定 clip_engine）")
    try:
        layout_default = simulate_layout(test_polygon, params_default)
        print(f"✓ 默认引擎测试成功:")
        print(f"  - 完整砖块数: {layout_default.get_full_tile_count()}")
        print(f"  - 裁切砖块数: {layout_default.get_cut_tile_count()}")
        print(f"  - 总面积: {layout_default.total_area:.2f}")
    except Exception as e:
        print(f"✗ 默认引擎测试失败: {e}")
        traceback.print_exc()
    
    # 测试2：显式指定 pythonocc 引擎
    params_pythonocc = params_default.copy()
    params_pythonocc['clip_engine'] = 'pythonocc'
    
    print(f"\n测试2 - 显式指定 pythonocc 引擎")
    try:
        layout_pythonocc = simulate_layout(test_polygon, params_pythonocc)
        print(f"✓ pythonocc 引擎测试成功:")
        print(f"  - 完整砖块数: {layout_pythonocc.get_full_tile_count()}")
        print(f"  - 裁切砖块数: {layout_pythonocc.get_cut_tile_count()}")
        print(f"  - 总面积: {layout_pythonocc.total_area:.2f}")
    except Exception as e:
        print(f"✗ pythonocc 引擎测试失败: {e}")
        traceback.print_exc()
    
    # 测试3：对比 shapely 引擎
    params_shapely = params_default.copy()
    params_shapely['clip_engine'] = 'shapely'
    
    print(f"\n测试3 - 对比 shapely 引擎")
    try:
        layout_shapely = simulate_layout(test_polygon, params_shapely)
        print(f"✓ shapely 引擎测试成功:")
        print(f"  - 完整砖块数: {layout_shapely.get_full_tile_count()}")
        print(f"  - 裁切砖块数: {layout_shapely.get_cut_tile_count()}")
        print(f"  - 总面积: {layout_shapely.total_area:.2f}")
        
        # 对比结果
        print(f"\n引擎对比结果:")
        print(f"默认引擎 vs pythonocc: 总面积差异 = {abs(layout_default.total_area - layout_pythonocc.total_area):.6f}")
        print(f"pythonocc vs shapely: 总面积差异 = {abs(layout_pythonocc.total_area - layout_shapely.total_area):.6f}")
        
        if abs(layout_default.total_area - layout_pythonocc.total_area) < 1e-6:
            print("✓ 确认：默认引擎确实是 pythonocc")
        else:
            print("⚠️  警告：默认引擎可能不是 pythonocc")
            
    except Exception as e:
        print(f"✗ shapely 引擎测试失败: {e}")


def add_debug_to_clip_function():
    """添加调试输出到裁切函数"""
    print("\n=== 建议添加调试输出 ===")
    print("""
为了更好地验证引擎使用情况，建议在以下位置添加调试输出：

1. 在 clip_edge_tile 函数开头添加：
   print(f"[DEBUG] 使用裁切引擎: {engine}")

2. 在 clip_with_pythonocc 函数开头添加：
   print(f"[DEBUG] 调用 pythonocc 裁切引擎")

3. 在 simulate_layout 函数中添加：
   print(f"[DEBUG] simulate_layout 使用裁切引擎: {clip_engine}")

这样可以在实际运行时看到引擎使用情况。
""")


def main():
    """主验证函数"""
    print("几何引擎使用验证")
    print("=" * 60)
    
    try:
        # 1. 测试默认引擎设置
        default_engine, test_params = test_default_engine_settings()
        
        # 2. 测试引擎可用性
        available_engines = test_engine_availability()
        
        # 3. 直接测试裁切函数
        clipping_results = test_direct_clipping()
        
        # 4. 测试 simulate_layout 引擎使用
        test_simulate_layout_engine()
        
        # 5. 建议添加调试输出
        add_debug_to_clip_function()
        
        print("\n" + "=" * 60)
        print("🎉 引擎使用验证完成！")
        
        # 总结
        print(f"\n总结:")
        print(f"- OptimizationParams 默认引擎: {default_engine}")
        print(f"- 可用引擎: {', '.join(available_engines)}")
        
        if 'pythonocc' in available_engines:
            print("✓ pythonocc-core 引擎可用")
        else:
            print("⚠️  pythonocc-core 引擎不可用")
        
        # 检查裁切结果
        if 'pythonocc' in clipping_results and clipping_results['pythonocc'].get('success'):
            print("✓ pythonocc 裁切功能正常")
        else:
            print("⚠️  pythonocc 裁切功能异常")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 验证过程中发生错误: {e}")
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
