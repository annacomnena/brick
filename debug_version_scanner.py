import time
import sys
import os

# 将 tileopt 模块的父目录添加到 Python 路径中
# 这使得我们可以像在实际应用中那样导入它
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.join(script_dir, 'tile_optimizer')
sys.path.insert(0, project_root)

try:
    from tileopt.autocad_connector.utils import scan_for_autocad_versions
except ImportError as e:
    print(f"无法导入模块，请确保此脚本位于项目根目录中。")
    print(f"错误: {e}")
    sys.exit(1)

def main():
    """
    一个独立的脚本，用于测试和调试 scan_for_autocad_versions 函数的性能和准确性。
    """
    print("开始扫描 AutoCAD 版本...")
    
    start_time = time.perf_counter()
    
    try:
        versions = scan_for_autocad_versions()
    except Exception as e:
        print(f"\n在调用 scan_for_autocad_versions 时发生严重错误:")
        print(f"错误类型: {type(e).__name__}")
        print(f"错误信息: {e}")
        versions = []
        
    end_time = time.perf_counter()
    
    duration = end_time - start_time
    
    print(f"\n扫描完成，耗时: {duration:.4f} 秒")
    
    if versions:
        print("\n找到以下 AutoCAD 版本:")
        for i, version in enumerate(versions):
            print(f"  {i+1}. 名称: {version.get('name', 'N/A')}")
            print(f"     ProgID: {version.get('prog_id', 'N/A')}")
    else:
        print("\n未找到任何已安装的 AutoCAD 版本。")

if __name__ == "__main__":
    main()