#!/usr/bin/env python3
"""
砖/板铺装优化系统命令行入口

提供完整的优化流程：
1. 参数配置
2. 优化执行
3. 结果评估
4. CAD输出
"""

import os
import sys
import json
import argparse
import time
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tileopt import (
    geometry_utils, grid_generator, tiling_algorithms, 
    evaluation, optimizer, cad_interface, presets
)


def load_polygon_from_file(file_path: str):
    """
    从文件加载多边形数据
    
    支持格式：
    - JSON: [[x1,y1], [x2,y2], ...]
    - TXT: 每行一个点 "x,y"
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            if file_path.endswith('.json'):
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    if isinstance(data[0], list) and len(data[0]) == 2:
                        return [(float(p[0]), float(p[1])) for p in data]
            else:
                # 文本格式
                points = []
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        parts = line.split(',')
                        if len(parts) >= 2:
                            x = float(parts[0].strip())
                            y = float(parts[1].strip())
                            points.append((x, y))
                return points
    except Exception as e:
        print(f"加载多边形文件失败: {e}")
        return None


def create_sample_polygon():
    """创建示例多边形（矩形房间）"""
    # 5m × 4m 的矩形房间（单位：毫米）
    return [
        (0, 0),
        (5000, 0),
        (5000, 4000),
        (0, 4000)
    ]


def print_progress(completed: int, total: int, best_score: float):
    """打印优化进度"""
    progress = completed / total * 100
    bar_length = 30
    filled_length = int(bar_length * completed // total)
    bar = '█' * filled_length + '-' * (bar_length - filled_length)
    
    print(f'\r进度: [{bar}] {progress:.1f}% ({completed}/{total}) 最佳评分: {best_score:.3f}', end='')
    if completed == total:
        print()  # 换行


def main():
    parser = argparse.ArgumentParser(description='砖/板铺装优化系统')
    
    # 输入参数
    parser.add_argument('--polygon', '-p', type=str, 
                       help='多边形文件路径 (JSON/TXT格式)')
    parser.add_argument('--sample', action='store_true',
                       help='使用示例多边形（5m×4m矩形）')
    
    # 砖块参数
    parser.add_argument('--tile-preset', type=str, default='300x600',
                       help='砖块规格预设')
    parser.add_argument('--tile-width', type=float,
                       help='砖块宽度（毫米）')
    parser.add_argument('--tile-height', type=float,
                       help='砖块高度（毫米）')
    parser.add_argument('--gap', type=float, default=2,
                       help='砖缝间隙（毫米）')
    
    # 优化参数
    parser.add_argument('--method', type=str, choices=['grid', 'random', 'genetic'], 
                       default='grid', help='优化方法')
    parser.add_argument('--preset', type=str, default='标准',
                       help='优化预设 (快速/标准/精细/极致)')
    parser.add_argument('--samples', type=int, default=1000,
                       help='随机搜索采样数量')
    parser.add_argument('--workers', type=int,
                       help='并行工作进程数')
    
    # 评估权重
    parser.add_argument('--weight-preset', type=str, default='平衡',
                       help='评估权重预设')
    
    # 输出参数
    parser.add_argument('--output', '-o', type=str, default='output',
                       help='输出目录')
    parser.add_argument('--cad', action='store_true',
                       help='输出到AutoCAD')
    parser.add_argument('--dxf', action='store_true',
                       help='导出DXF文件')
    parser.add_argument('--report', action='store_true', default=True,
                       help='生成评估报告')
    
    # 其他选项
    parser.add_argument('--list-presets', action='store_true',
                       help='列出所有可用预设')
    parser.add_argument('--scenario', type=str,
                       help='应用场景预设')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='详细输出')
    
    args = parser.parse_args()
    
    # 列出预设
    if args.list_presets:
        print("可用预设：")
        presets_info = presets.list_available_presets()
        for category, preset_list in presets_info.items():
            print(f"\n{category}:")
            for preset_name in preset_list:
                desc = presets.get_preset_description(category, preset_name)
                print(f"  {preset_name}: {desc}")
        return
    
    # 加载多边形
    if args.sample:
        polygon = create_sample_polygon()
        print("使用示例多边形（5m×4m矩形）")
    elif args.polygon:
        polygon = load_polygon_from_file(args.polygon)
        if polygon is None:
            print("错误: 无法加载多边形文件")
            return
        print(f"已加载多边形，顶点数: {len(polygon)}")
    else:
        print("错误: 请指定多边形文件 (--polygon) 或使用示例 (--sample)")
        return
    
    # 验证多边形
    if len(polygon) < 3:
        print("错误: 多边形至少需要3个顶点")
        return
    
    polygon_area = geometry_utils.polygon_area(polygon)
    print(f"多边形面积: {polygon_area/1000000:.2f} m²")
    
    # 配置优化参数
    if args.scenario:
        # 使用场景预设
        config = presets.get_recommended_config(polygon_area, args.scenario)
        scenario_config = presets.get_scenario_config(args.scenario)
        opt_params = presets.get_optimization_params(
            scenario_config["optimization_preset"],
            scenario_config["tile_preset"]
        )
        opt_params.eval_weights = scenario_config["weights"]
        print(f"使用场景预设: {args.scenario}")
    else:
        # 手动配置
        custom_params = {}
        
        # 砖块尺寸
        if args.tile_width and args.tile_height:
            custom_params['tile_width'] = args.tile_width
            custom_params['tile_height'] = args.tile_height
        else:
            tile_spec = presets.get_tile_preset(args.tile_preset)
            custom_params['tile_width'] = tile_spec['width']
            custom_params['tile_height'] = tile_spec['height']
        
        # 工作进程数
        if args.workers:
            custom_params['max_workers'] = args.workers
        
        opt_params = presets.get_optimization_params(
            args.preset, args.tile_preset, custom_params
        )
        
        # 设置评估权重
        opt_params.eval_weights = presets.WEIGHT_PRESETS[args.weight_preset]
    
    # 更新砖缝
    opt_params.gap_range = (args.gap, args.gap)
    opt_params.gap_steps = 1
    
    print(f"砖块尺寸: {opt_params.tile_width}×{opt_params.tile_height} mm")
    print(f"优化方法: {args.method}")
    print(f"参数组合数: {opt_params.get_total_combinations()}")
    
    # 创建输出目录
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 执行优化
    print("\n开始优化...")
    start_time = time.time()
    
    if args.method == 'random':
        result = optimizer.random_search_optimization(
            polygon, opt_params, args.samples, print_progress
        )
    elif args.method == 'genetic':
        result = optimizer.genetic_search_optimization(
            polygon, opt_params, progress_callback=print_progress
        )
    else:
        result = optimizer.grid_search_optimization(
            polygon, opt_params, print_progress
        )
    
    optimization_time = time.time() - start_time
    
    # 输出结果
    print(f"\n优化完成，耗时: {optimization_time:.2f}秒")
    print(f"最佳评分: {result.best_metrics.composite_score:.3f}")
    
    # 生成报告
    if args.report:
        report = evaluation.generate_evaluation_report(
            result.best_metrics, f"最佳方案 ({args.method}优化)"
        )
        
        report_file = output_dir / "optimization_report.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)
        
        print(f"\n{report}")
        print(f"报告已保存: {report_file}")
    
    # 保存结果数据
    result_file = output_dir / "optimization_result.json"
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
    print(f"结果数据已保存: {result_file}")
    
    # 保存最佳参数
    params_file = output_dir / "best_parameters.json"
    with open(params_file, 'w', encoding='utf-8') as f:
        json.dump(result.best_params, f, ensure_ascii=False, indent=2)
    print(f"最佳参数已保存: {params_file}")
    
    # CAD输出
    if args.cad:
        print("\n准备输出到AutoCAD...")
        cad = None
        try:
            cad = cad_interface.CADInterface()
            if cad.connect_autocad():
                if cad.create_new_document():
                    if cad.draw_layout(result.best_layout, polygon):
                        dwg_file = output_dir / "best_layout.dwg"
                        cad.save_document(str(dwg_file))
                        print(f"AutoCAD文件已保存: {dwg_file}")
                    else:
                        print("CAD绘制失败")
                else:
                    print("创建CAD文档失败")
            else:
                print("连接AutoCAD失败")
        except Exception as e:
            print(f"输出到AutoCAD时发生错误: {e}")
        finally:
            if cad:
                cad.close()

    # 导出DXF文件（独立于CAD连接）
    if args.dxf:
        print("\n准备导出DXF文件...")
        dxf_file = output_dir / "best_layout.dxf"
        if cad_interface.export_layout_to_dxf(result.best_layout, polygon, str(dxf_file)):
            print(f"DXF文件已导出: {dxf_file}")
        else:
            print("DXF导出失败")
    
    # 质量检查
    thresholds = evaluation.check_quality_thresholds(result.best_metrics)
    if not thresholds['all_ok']:
        print("\n⚠️  质量警告:")
        if not thresholds['waste_ratio_ok']:
            print(f"  - 材料浪费率过高: {result.best_metrics.waste_ratio:.1%}")
        if not thresholds['full_tile_ratio_ok']:
            print(f"  - 整砖比例过低: {result.best_metrics.full_tile_ratio:.1%}")
        if not thresholds['coverage_ratio_ok']:
            print(f"  - 覆盖率过低: {result.best_metrics.coverage_ratio:.1%}")
        if not thresholds['complexity_ok']:
            print(f"  - 施工复杂度过高: {result.best_metrics.complexity_score:.3f}")
    else:
        print("\n✅ 质量检查通过，所有指标达标")
    
    print(f"\n优化完成！输出目录: {output_dir.absolute()}")


if __name__ == "__main__":
    main()
