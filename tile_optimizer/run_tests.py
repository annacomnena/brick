#!/usr/bin/env python3
"""
砖块铺装优化系统测试运行器

运行所有单元测试并生成详细的测试报告。
"""

import os
import sys
import unittest
import time
from io import StringIO
import subprocess
import argparse

# 添加项目路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

def install_dependencies():
    """安装依赖项"""
    requirements_path = os.path.join(project_root, 'web_api', 'requirements.txt')
    if not os.path.exists(requirements_path):
        print(f"警告: requirements.txt 文件未找到于 {requirements_path}")
        return
    
    print(f"正在从 {requirements_path} 安装依赖项...")
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', requirements_path])
        print("依赖项安装成功。")
    except subprocess.CalledProcessError as e:
        print(f"错误: 依赖项安装失败: {e}")
        sys.exit(1)

def discover_and_run_tests(install_deps=True):
    """发现并运行所有测试"""
    if install_deps:
        install_dependencies()
    print("=" * 70)
    print("砖块铺装优化系统 - 单元测试运行器")
    print("=" * 70)
    
    # 测试目录
    test_dir = os.path.join(project_root, 'tests')
    
    if not os.path.exists(test_dir):
        print(f"错误: 测试目录不存在: {test_dir}")
        return False
    
    # 发现测试
    print(f"正在从目录发现测试: {test_dir}")
    loader = unittest.TestLoader()
    
    try:
        # 发现所有测试
        suite = loader.discover(test_dir, pattern='test_*.py')
        
        # 统计测试数量
        test_count = suite.countTestCases()
        print(f"发现 {test_count} 个测试用例")
        
        if test_count == 0:
            print("警告: 未发现任何测试用例")
            return False
        
        print("\n开始运行测试...")
        print("-" * 70)
        
        # 运行测试
        start_time = time.time()
        
        # 创建自定义测试结果收集器
        stream = StringIO()
        runner = unittest.TextTestRunner(
            stream=stream, 
            verbosity=2,
            buffer=True
        )
        
        result = runner.run(suite)
        end_time = time.time()
        
        # 输出测试过程信息
        test_output = stream.getvalue()
        print(test_output)
        
        # 生成测试报告
        generate_test_report(result, end_time - start_time)
        
        return len(result.failures) == 0 and len(result.errors) == 0
        
    except Exception as e:
        print(f"测试运行过程中发生错误: {e}")
        return False


def generate_test_report(result, duration):
    """生成详细的测试报告"""
    print("\n" + "=" * 70)
    print("测试结果报告")
    print("=" * 70)
    
    # 基本统计
    total_tests = result.testsRun
    failures = len(result.failures)
    errors = len(result.errors)
    skipped = len(result.skipped) if hasattr(result, 'skipped') else 0
    success = total_tests - failures - errors - skipped
    
    print(f"总测试数:     {total_tests}")
    print(f"成功:         {success}")
    print(f"失败:         {failures}")
    print(f"错误:         {errors}")
    print(f"跳过:         {skipped}")
    print(f"运行时间:     {duration:.2f} 秒")
    
    if total_tests > 0:
        success_rate = (success / total_tests) * 100
        print(f"成功率:       {success_rate:.1f}%")
    
    # 详细失败信息
    if failures > 0:
        print(f"\n失败的测试 ({failures}):")
        print("-" * 50)
        for i, (test, traceback) in enumerate(result.failures, 1):
            print(f"{i}. {test}")
            print(f"   {traceback.split('AssertionError:')[-1].strip() if 'AssertionError:' in traceback else '详见完整输出'}")
    
    # 详细错误信息
    if errors > 0:
        print(f"\n错误的测试 ({errors}):")
        print("-" * 50)
        for i, (test, traceback) in enumerate(result.errors, 1):
            print(f"{i}. {test}")
            error_line = traceback.split('\n')[-2] if '\n' in traceback else traceback
            print(f"   {error_line.strip()}")
    
    # 性能分析
    if duration > 0:
        tests_per_second = total_tests / duration
        print(f"\n性能指标:")
        print(f"测试速度:     {tests_per_second:.1f} 测试/秒")
        
        if duration > 10:
            print("注意: 测试运行时间较长，考虑优化测试性能")
        elif duration < 1:
            print("优秀: 测试运行速度很快")
    
    # 总体评估
    print(f"\n总体评估:")
    if failures == 0 and errors == 0:
        print("✅ 所有测试通过！系统质量良好。")
    elif failures + errors <= total_tests * 0.1:  # 失败率小于10%
        print("⚠️  大部分测试通过，但存在少量问题需要修复。")
    else:
        print("❌ 存在较多测试失败，需要重点关注和修复。")
    
    print("=" * 70)


def run_specific_module_tests():
    """运行特定模块的测试"""
    modules = {
        '1': ('evaluation', 'test_evaluation.py'),
        '2': ('geometry_utils', 'test_geometry_utils.py'),
        '3': ('direction_field', 'test_direction_field.py'),
        '4': ('grid_generator', 'test_grid_generator.py'),
        '5': ('all', '所有测试')
    }
    
    print("\n选择要运行的测试模块:")
    for key, (module, filename) in modules.items():
        print(f"{key}. {module} ({filename})")
    
    choice = input("\n请输入选择 (1-5): ").strip()
    
    if choice not in modules:
        print("无效选择")
        return False
    
    if choice == '5':
        return discover_and_run_tests(install_deps=True)
    
    module_name, filename = modules[choice]
    test_file = os.path.join(project_root, 'tests', filename)
    
    if not os.path.exists(test_file):
        print(f"测试文件不存在: {test_file}")
        return False
    
    print(f"\n运行 {module_name} 模块测试...")
    
    # 导入并运行特定测试
    try:
        loader = unittest.TestLoader()
        suite = loader.discover(os.path.dirname(test_file), pattern=filename)
        
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)
        
        return len(result.failures) == 0 and len(result.errors) == 0
        
    except Exception as e:
        print(f"运行测试时发生错误: {e}")
        return False


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="砖块铺装优化系统测试运行器",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""用法示例:
  python run_tests.py                # 运行所有测试 (默认安装依赖)
  python run_tests.py --no-install   # 运行所有测试 (跳过安装)
  python run_tests.py --interactive  # 进入交互式模式
"""
    )
    parser.add_argument(
        '--interactive',
        action='store_true',
        help='交互式选择测试模块'
    )
    parser.add_argument(
        '--no-install',
        action='store_true',
        help='跳过依赖项安装'
    )
    
    args = parser.parse_args()

    if args.interactive:
        return run_specific_module_tests()
    
    return discover_and_run_tests(install_deps=not args.no_install)


if __name__ == '__main__':
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n运行测试时发生未预期错误: {e}")
        sys.exit(1)

