#!/usr/bin/env python3
"""
砖块铺装优化系统 Benchmark 测试

用于测试系统性能和验证整个系统能否正常运行
包含：
1. 核心算法性能测试
2. API接口功能测试
3. 系统健康检查
4. 压力测试
"""

import time
import json
import requests
import statistics
import sys
import os
from typing import Dict, List, Any, Tuple
from datetime import datetime
import concurrent.futures
import threading

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(__file__))

from tileopt.optimizer import TileOptimizer
from tileopt.presets import get_tile_presets, get_weight_presets, get_optimization_params


class BenchmarkRunner:
    """Benchmark测试运行器"""
    
    def __init__(self, api_base_url: str = "http://localhost:5000"):
        self.api_base_url = api_base_url
        self.optimizer = TileOptimizer()
        self.results = {}
        
    def run_all_tests(self) -> Dict[str, Any]:
        """运行所有测试"""
        print("=" * 60)
        print("砖块铺装优化系统 Benchmark 测试")
        print("=" * 60)
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()
        
        # 1. 系统健康检查
        print("1. 系统健康检查...")
        health_results = self.check_system_health()
        self.results['health'] = health_results
        
        # 2. 核心算法性能测试 (CPU)
        print("\n2. 核心算法性能测试 (CPU)...")
        algorithm_results = self.test_algorithm_performance()
        self.results['algorithm_cpu'] = algorithm_results

        # 3. 核心算法性能测试 (GPU)
        print("\n3. 核心算法性能测试 (GPU)...")
        gpu_algorithm_results = self.test_gpu_algorithm_performance()
        self.results['algorithm_gpu'] = gpu_algorithm_results
        
        # 4. API接口测试
        print("\n4. API接口测试...")
        api_results = self.test_api_endpoints()
        self.results['api'] = api_results
        
        # 5. 压力测试
        print("\n5. 压力测试...")
        stress_results = self.test_stress()
        self.results['stress'] = stress_results
        
        # 6. 生成报告
        print("\n6. 生成测试报告...")
        self.generate_report()
        
        return self.results
    
    def check_system_health(self) -> Dict[str, Any]:
        """系统健康检查"""
        health = {
            'dependencies': {},
            'modules': {},
            'data_integrity': {},
            'overall_status': 'UNKNOWN'
        }
        
        # 检查依赖库
        print("  检查依赖库...")
        dependencies = ['numpy', 'shapely', 'flask', 'flask_cors']
        for dep in dependencies:
            try:
                __import__(dep)
                health['dependencies'][dep] = 'OK'
                print(f"    ✓ {dep}")
            except ImportError:
                health['dependencies'][dep] = 'MISSING'
                print(f"    ✗ {dep} - 缺失")
        
        # 检查核心模块
        print("  检查核心模块...")
        modules = [
            'tileopt.optimizer',
            'tileopt.presets', 
            'tileopt.geometry_utils',
            'tileopt.evaluation'
        ]
        for module in modules:
            try:
                __import__(module)
                health['modules'][module] = 'OK'
                print(f"    ✓ {module}")
            except ImportError as e:
                health['modules'][module] = f'ERROR: {str(e)}'
                print(f"    ✗ {module} - {str(e)}")
        
        # 检查预设数据完整性
        print("  检查预设数据...")
        try:
            tile_presets = get_tile_presets()
            weight_presets = get_weight_presets()
            
            health['data_integrity']['tile_presets'] = len(tile_presets)
            health['data_integrity']['weight_presets'] = len(weight_presets)
            print(f"    ✓ 砖块预设: {len(tile_presets)}个")
            print(f"    ✓ 权重预设: {len(weight_presets)}个")
        except Exception as e:
            health['data_integrity']['error'] = str(e)
            print(f"    ✗ 预设数据错误: {str(e)}")
        
        # 总体状态评估
        failed_deps = [k for k, v in health['dependencies'].items() if v != 'OK']
        failed_modules = [k for k, v in health['modules'].items() if v != 'OK']
        
        if not failed_deps and not failed_modules and 'error' not in health['data_integrity']:
            health['overall_status'] = 'HEALTHY'
            print("  ✓ 系统健康状态: 良好")
        else:
            health['overall_status'] = 'UNHEALTHY'
            print("  ✗ 系统健康状态: 异常")
        
        return health
    
    def test_algorithm_performance(self) -> Dict[str, Any]:
        """测试核心算法性能"""
        results = {
            'test_cases': [],
            'summary': {}
        }
        
        # 定义测试用例
        test_cases = [
            {
                'name': '小型矩形区域',
                'polygon': [(0, 0), (1000, 0), (1000, 800), (0, 800)],
                'tile_preset': '200x200',
                'expected_time': 2.0  # 预期时间（秒）
            },
            {
                'name': '中型L形区域',
                'polygon': [(0, 0), (1500, 0), (1500, 1000), (800, 1000), (800, 1500), (0, 1500)],
                'tile_preset': '200x200',
                'expected_time': 5.0
            },
            {
                'name': '复杂多边形区域',
                'polygon': [(0, 0), (2000, 0), (2000, 800), (1600, 800), (1600, 1200), 
                           (1200, 1200), (1200, 1600), (0, 1600)],
                'tile_preset': '100x100',
                'expected_time': 8.0
            }
        ]
        
        tile_presets = get_tile_presets()
        weight_presets = get_weight_presets()
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"  测试用例 {i}: {test_case['name']}")
            
            try:
                # 准备参数
                opt_params = get_optimization_params(tile_preset=test_case['tile_preset'])
                opt_params.eval_weights = weight_presets['平衡']

                # 执行优化
                start_time = time.time()
                result = self.optimizer.optimize(
                    polygon=test_case['polygon'],
                    opt_params=opt_params,
                    method='grid'
                )
                execution_time = time.time() - start_time
                
                # 记录结果
                test_result = {
                    'name': test_case['name'],
                    'execution_time': execution_time,
                    'expected_time': test_case['expected_time'],
                    'performance_ratio': execution_time / test_case['expected_time'],
                    'success': result is not None,
                    'metrics': result.best_metrics.to_dict() if result and result.best_metrics else {}
                }
                
                results['test_cases'].append(test_result)
                
                status = "✓" if execution_time <= test_case['expected_time'] * 1.5 else "⚠"
                print(f"    {status} 执行时间: {execution_time:.2f}s (预期: {test_case['expected_time']}s)")
                
                if result and result.best_metrics:
                    metrics = result.best_metrics
                    print(f"      材料利用率: {1 - metrics.waste_ratio:.1%}")
                    print(f"      覆盖率: {metrics.coverage_ratio:.1%}")
                
            except Exception as e:
                print(f"    ✗ 测试失败: {str(e)}")
                results['test_cases'].append({
                    'name': test_case['name'],
                    'error': str(e),
                    'success': False
                })
        
        # 生成汇总统计
        successful_tests = [t for t in results['test_cases'] if t.get('success', False)]
        if successful_tests:
            execution_times = [t['execution_time'] for t in successful_tests]
            results['summary'] = {
                'total_tests': len(test_cases),
                'successful_tests': len(successful_tests),
                'success_rate': len(successful_tests) / len(test_cases),
                'avg_execution_time': statistics.mean(execution_times),
                'median_execution_time': statistics.median(execution_times),
                'max_execution_time': max(execution_times),
                'min_execution_time': min(execution_times)
            }
            
            print(f"  汇总: {len(successful_tests)}/{len(test_cases)} 测试通过")
            print(f"  平均执行时间: {results['summary']['avg_execution_time']:.2f}s")
        
        return results
    
    def test_gpu_algorithm_performance(self) -> Dict[str, Any]:
        """测试 GPU 加速的核心算法性能"""
        results = {
            'test_cases': [],
            'summary': {}
        }
        
        # 检查 GPU 环境
        try:
            # 从重构后的正确位置导入
            from tileopt.gpu.gpu_optimizer import GPU_ENABLED
            if not GPU_ENABLED:
                print("  ⚠ GPU 环境不可用，跳过 GPU 性能测试。")
                results['summary']['status'] = 'SKIPPED'
                return results
        except (ImportError, ModuleNotFoundError):
            print("  ⚠ GPU 模块导入失败，跳过 GPU 性能测试。")
            results['summary']['status'] = 'SKIPPED'
            return results

        print("  [GPU] 开始 GPU 算法性能测试...")

        test_cases = [
            {
                'name': '小型矩形区域 (grid_gpu)',
                'polygon': [(0, 0), (1000, 0), (1000, 800), (0, 800)],
                'tile_preset': '200x200',
                'method': 'grid_gpu',
                'expected_time': 0.5
            },
            {
                'name': '中型L形区域 (random_gpu)',
                'polygon': [(0, 0), (1500, 0), (1500, 1000), (800, 1000), (800, 1500), (0, 1500)],
                'tile_preset': '200x200',
                'method': 'random_gpu',
                'expected_time': 1.0
            },
        ]
        
        weight_presets = get_weight_presets()
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"  测试用例 {i}: {test_case['name']}")
            
            try:
                opt_params = get_optimization_params(tile_preset=test_case['tile_preset'])
                opt_params.eval_weights = weight_presets['平衡']

                start_time = time.time()
                result = self.optimizer.optimize(
                    polygon=test_case['polygon'],
                    opt_params=opt_params,
                    method=test_case['method']
                )
                execution_time = time.time() - start_time
                
                test_result = {
                    'name': test_case['name'],
                    'execution_time': execution_time,
                    'expected_time': test_case['expected_time'],
                    'success': result is not None,
                    'metrics': result.best_metrics.to_dict() if result and result.best_metrics else {}
                }
                
                results['test_cases'].append(test_result)
                
                status = "✓" if execution_time <= test_case['expected_time'] * 2.0 else "⚠"
                print(f"    {status} 执行时间: {execution_time:.3f}s (预期: {test_case['expected_time']}s)")
                
            except Exception as e:
                import traceback
                print(f"    ✗ 测试失败: {str(e)}")
                traceback.print_exc()
                results['test_cases'].append({
                    'name': test_case['name'],
                    'error': str(e),
                    'success': False
                })
        
        successful_tests = [t for t in results['test_cases'] if t.get('success', False)]
        if successful_tests:
            execution_times = [t['execution_time'] for t in successful_tests]
            results['summary'] = {
                'total_tests': len(test_cases),
                'successful_tests': len(successful_tests),
                'avg_execution_time': statistics.mean(execution_times)
            }
            print(f"  汇总: {len(successful_tests)}/{len(test_cases)} GPU 测试通过")
        
        return results
    def test_api_endpoints(self) -> Dict[str, Any]:
        """测试API接口"""
        results = {
            'endpoints': {},
            'overall_status': 'UNKNOWN'
        }
        
        # 测试健康检查端点
        print("  测试 /api/health...")
        try:
            response = requests.get(f"{self.api_base_url}/api/health", timeout=5)
            results['endpoints']['/api/health'] = {
                'status_code': response.status_code,
                'response_time': response.elapsed.total_seconds(),
                'success': response.status_code == 200
            }
            if response.status_code == 200:
                print("    ✓ 健康检查端点正常")
            else:
                print(f"    ✗ 健康检查端点异常: {response.status_code}")
        except Exception as e:
            results['endpoints']['/api/health'] = {'error': str(e), 'success': False}
            print(f"    ✗ 健康检查端点错误: {str(e)}")
        
        # 测试预设数据端点
        print("  测试 /api/presets...")
        try:
            response = requests.get(f"{self.api_base_url}/api/presets", timeout=5)
            results['endpoints']['/api/presets'] = {
                'status_code': response.status_code,
                'response_time': response.elapsed.total_seconds(),
                'success': response.status_code == 200
            }
            if response.status_code == 200:
                data = response.json()
                print(f"    ✓ 预设数据端点正常 (砖块: {len(data.get('tile_presets', {}))}, 权重: {len(data.get('weight_presets', {}))})")
            else:
                print(f"    ✗ 预设数据端点异常: {response.status_code}")
        except Exception as e:
            results['endpoints']['/api/presets'] = {'error': str(e), 'success': False}
            print(f"    ✗ 预设数据端点错误: {str(e)}")
        
        # 测试优化端点
        print("  测试 /api/optimize...")
        try:
            test_data = {
                'polygon': [(0, 0), (1000, 0), (1000, 800), (0, 800)],
                'tile_preset': '200x200',
                'weight_preset': '平衡',
                'optimization_params': {
                    'method': 'grid_search',
                    'max_iterations': 100
                }
            }
            
            start_time = time.time()
            response = requests.post(
                f"{self.api_base_url}/api/optimize",
                json=test_data,
                timeout=30
            )
            response_time = time.time() - start_time
            
            results['endpoints']['/api/optimize'] = {
                'status_code': response.status_code,
                'response_time': response_time,
                'success': response.status_code == 200
            }
            
            if response.status_code == 200:
                result_data = response.json()
                print(f"    ✓ 优化端点正常 (响应时间: {response_time:.2f}s)")
                if 'result' in result_data and 'metrics' in result_data['result']:
                    metrics = result_data['result']['metrics']
                    print(f"      材料利用率: {metrics.get('material_efficiency', 0):.1%}")
            else:
                print(f"    ✗ 优化端点异常: {response.status_code}")
                if response.text:
                    print(f"      错误信息: {response.text[:100]}...")
                    
        except Exception as e:
            results['endpoints']['/api/optimize'] = {'error': str(e), 'success': False}
            print(f"    ✗ 优化端点错误: {str(e)}")
        
        # 评估总体状态
        successful_endpoints = sum(1 for ep in results['endpoints'].values() if ep.get('success', False))
        total_endpoints = len(results['endpoints'])
        
        if successful_endpoints == total_endpoints:
            results['overall_status'] = 'ALL_PASS'
            print(f"  ✓ API测试: {successful_endpoints}/{total_endpoints} 端点正常")
        else:
            results['overall_status'] = 'PARTIAL_FAIL'
            print(f"  ⚠ API测试: {successful_endpoints}/{total_endpoints} 端点正常")
        
        return results
    
    def test_stress(self) -> Dict[str, Any]:
        """压力测试"""
        results = {
            'concurrent_requests': {},
            'memory_usage': {},
            'overall_status': 'UNKNOWN'
        }
        
        print("  并发请求测试...")
        
        def make_request():
            """发送单个请求"""
            try:
                test_data = {
                    'polygon': [(0, 0), (800, 0), (800, 600), (0, 600)],
                    'tile_preset': '200x200',
                    'weight_preset': '平衡',
                    'optimization_params': {
                        'method': 'random_search',
                        'max_iterations': 50
                    }
                }
                
                start_time = time.time()
                response = requests.post(
                    f"{self.api_base_url}/api/optimize",
                    json=test_data,
                    timeout=15
                )
                response_time = time.time() - start_time
                
                return {
                    'success': response.status_code == 200,
                    'response_time': response_time,
                    'status_code': response.status_code
                }
            except Exception as e:
                return {
                    'success': False,
                    'error': str(e),
                    'response_time': None
                }
        
        # 测试不同并发级别
        concurrent_levels = [1, 3, 5]
        
        for level in concurrent_levels:
            print(f"    测试 {level} 个并发请求...")
            
            start_time = time.time()
            with concurrent.futures.ThreadPoolExecutor(max_workers=level) as executor:
                futures = [executor.submit(make_request) for _ in range(level)]
                request_results = [future.result() for future in concurrent.futures.as_completed(futures)]
            total_time = time.time() - start_time
            
            successful_requests = sum(1 for r in request_results if r.get('success', False))
            response_times = [r['response_time'] for r in request_results if r.get('response_time')]
            
            results['concurrent_requests'][f'{level}_concurrent'] = {
                'total_requests': level,
                'successful_requests': successful_requests,
                'success_rate': successful_requests / level,
                'total_time': total_time,
                'avg_response_time': statistics.mean(response_times) if response_times else None,
                'max_response_time': max(response_times) if response_times else None
            }
            
            print(f"      成功率: {successful_requests}/{level} ({successful_requests/level:.1%})")
            if response_times:
                print(f"      平均响应时间: {statistics.mean(response_times):.2f}s")
        
        # 评估压力测试结果
        all_success_rates = [r['success_rate'] for r in results['concurrent_requests'].values()]
        if all_success_rates and min(all_success_rates) >= 0.8:
            results['overall_status'] = 'PASS'
            print("  ✓ 压力测试通过")
        else:
            results['overall_status'] = 'FAIL'
            print("  ✗ 压力测试失败")
        
        return results
    
    def test_single_algorithm_case(self) -> Dict[str, Any]:
        """快速单一算法测试用例"""
        results = {
            'test_cases': [],
            'summary': {}
        }
        
        try:
            # 简单测试用例
            tile_presets = get_tile_presets()
            weight_presets = get_weight_presets()
            
            # 准备参数
            opt_params = get_optimization_params(tile_preset='200x200')
            opt_params.eval_weights = weight_presets['平衡']

            # 小型矩形区域
            polygon = [(0, 0), (800, 0), (800, 600), (0, 600)]
            
            start_time = time.time()
            result = self.optimizer.optimize(
                polygon=polygon,
                opt_params=opt_params,
                method='grid'
            )
            execution_time = time.time() - start_time
            
            test_result = {
                'name': '快速测试用例',
                'execution_time': execution_time,
                'success': result is not None,
                'metrics': result.best_metrics.to_dict() if result and result.best_metrics else {}
            }
            
            results['test_cases'].append(test_result)
            results['summary'] = {
                'total_tests': 1,
                'successful_tests': 1 if result else 0,
                'success_rate': 1.0 if result else 0.0,
                'avg_execution_time': execution_time
            }
            
        except Exception as e:
            results['test_cases'].append({
                'name': '快速测试用例',
                'error': str(e),
                'success': False
            })
            results['summary'] = {
                'total_tests': 1,
                'successful_tests': 0,
                'success_rate': 0.0
            }
        
        return results
    
    def test_algorithm_stress(self) -> Dict[str, Any]:
        """算法压力测试（不涉及API）"""
        results = {
            'concurrent_algorithms': {},
            'overall_status': 'UNKNOWN'
        }
        
        def run_single_optimization():
            """运行单次优化"""
            try:
                tile_presets = get_tile_presets()
                weight_presets = get_weight_presets()
                
                # 准备参数
                opt_params = get_optimization_params(tile_preset='200x200')
                opt_params.eval_weights = weight_presets['平衡']
                polygon = [(0, 0), (600, 0), (600, 400), (0, 400)]
                
                start_time = time.time()
                result = self.optimizer.optimize(
                    polygon=polygon,
                    opt_params=opt_params,
                    method='random',
                    num_samples=50
                )
                execution_time = time.time() - start_time
                
                return {
                    'success': result is not None,
                    'execution_time': execution_time
                }
            except Exception as e:
                return {
                    'success': False,
                    'error': str(e)
                }
        
        # 测试并发算法执行
        concurrent_levels = [1, 2, 3]
        
        for level in concurrent_levels:
            start_time = time.time()
            with concurrent.futures.ThreadPoolExecutor(max_workers=level) as executor:
                futures = [executor.submit(run_single_optimization) for _ in range(level)]
                algorithm_results = [future.result() for future in concurrent.futures.as_completed(futures)]
            total_time = time.time() - start_time
            
            successful_runs = sum(1 for r in algorithm_results if r.get('success', False))
            execution_times = [r['execution_time'] for r in algorithm_results if 'execution_time' in r]
            
            results['concurrent_algorithms'][f'{level}_concurrent'] = {
                'total_runs': level,
                'successful_runs': successful_runs,
                'success_rate': successful_runs / level,
                'total_time': total_time,
                'avg_execution_time': statistics.mean(execution_times) if execution_times else None
            }
        
        # 评估结果
        all_success_rates = [r['success_rate'] for r in results['concurrent_algorithms'].values()]
        if all_success_rates and min(all_success_rates) >= 0.8:
            results['overall_status'] = 'PASS'
        else:
            results['overall_status'] = 'FAIL'
        
        return results
    
    def generate_report(self) -> None:
        """生成测试报告"""
        print("\n" + "=" * 60)
        print("测试报告汇总")
        print("=" * 60)
        
        # 系统健康状态
        health = self.results.get('health', {})
        print(f"系统健康状态: {health.get('overall_status', 'UNKNOWN')}")
        
        # 算法性能
        algorithm = self.results.get('algorithm', {})
        if 'summary' in algorithm:
            summary = algorithm['summary']
            print(f"算法测试: {summary.get('successful_tests', 0)}/{summary.get('total_tests', 0)} 通过")
            print(f"平均执行时间: {summary.get('avg_execution_time', 0):.2f}s")
        
        # API状态
        api = self.results.get('api', {})
        print(f"API测试状态: {api.get('overall_status', 'UNKNOWN')}")
        
        # 压力测试
        stress = self.results.get('stress', {})
        print(f"压力测试状态: {stress.get('overall_status', 'UNKNOWN')}")
        
        # 总体评估
        print("\n总体评估:")
        issues = []
        
        if health.get('overall_status') != 'HEALTHY':
            issues.append("系统健康检查未通过")
        
        if algorithm.get('summary', {}).get('success_rate', 0) < 1.0:
            issues.append("部分算法测试失败")
        
        if api.get('overall_status') not in ['ALL_PASS']:
            issues.append("API接口测试未完全通过")
        
        if stress.get('overall_status') != 'PASS':
            issues.append("压力测试未通过")
        
        if not issues:
            print("✓ 系统运行正常，所有测试通过")
        else:
            print("⚠ 发现以下问题:")
            for issue in issues:
                print(f"  - {issue}")
        
        # 保存详细报告
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        report_file = f"benchmark_report_{timestamp}.json"
        
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(self.results, f, indent=2, ensure_ascii=False)
            print(f"\n详细报告已保存至: {report_file}")
        except Exception as e:
            print(f"\n保存报告失败: {str(e)}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='砖块铺装优化系统 Benchmark 测试')
    parser.add_argument('--api-url', default='http://localhost:5000', 
                       help='API服务器地址 (默认: http://localhost:5000)')
    parser.add_argument('--skip-api', action='store_true',
                       help='跳过API测试（仅测试核心算法）')
    parser.add_argument('--only-gpu', action='store_true',
                       help='仅运行GPU性能测试')
    
    args = parser.parse_args()
    
    # 创建benchmark运行器
    runner = BenchmarkRunner(api_base_url=args.api_url)
    
    if args.only_gpu:
        print("仅运行 GPU 性能测试...")
        gpu_results = runner.test_gpu_algorithm_performance()
        runner.results = {'algorithm_gpu': gpu_results}
        # Manually generate a simplified report for the GPU test
        print("\n--- GPU Test Report ---")
        summary = runner.results.get('algorithm_gpu', {}).get('summary', {})
        if summary.get('status') == 'SKIPPED':
            print("Status: SKIPPED")
        else:
            print(f"Status: {summary.get('successful_tests', 0)}/{summary.get('total_tests', 0)} tests passed.")
            if summary.get('avg_execution_time'):
                print(f"Average Execution Time: {summary['avg_execution_time']:.3f}s")
    elif args.skip_api:
        print("跳过API测试，仅运行核心算法测试...")
        # 只运行算法测试
        health_results = runner.check_system_health()
        algorithm_results = runner.test_algorithm_performance()
        gpu_algorithm_results = runner.test_gpu_algorithm_performance()
        runner.results = {
            'health': health_results,
            'algorithm_cpu': algorithm_results,
            'algorithm_gpu': gpu_algorithm_results
        }
        runner.generate_report()
    else:
        # 运行完整测试
        runner.run_all_tests()


if __name__ == '__main__':
    main()
