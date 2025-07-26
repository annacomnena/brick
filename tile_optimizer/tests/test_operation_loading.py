import unittest
import sys
import os

# 将项目根目录添加到Python路径中，以支持绝对路径导入
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

class TestOperationLoading(unittest.TestCase):
    """
    专门测试AutoCAD操作模块的动态加载和注册机制。
    """

    def test_all_operations_load_successfully(self):
        """
        验证所有操作模块是否都能无错误地导入，并被正确注册到COMMAND_MAP中。
        这个测试对于捕获循环导入等问题至关重要。
        """
        print("\n--- Running Operation Loading Test ---")
        try:
            # 在测试内部进行导入，以确保我们获取最新的模块状态并触发加载逻辑
            from tileopt.autocad_connector.operations import COMMAND_MAP
            
            # 检查COMMAND_MAP是否被成功填充
            print("--- Checking Registered Operations ---")
            registered_ops = list(COMMAND_MAP.keys())
            print(f"Found {len(registered_ops)} registered operations.")
            for op in registered_ops:
                print(f"  [OK] {op}")
            print("------------------------------------")

            # 关键断言：检查之前出问题的操作是否已成功注册
            self.assertIn('get_active_selection', COMMAND_MAP,
                          "关键操作 'get_active_selection' 未能成功注册！")
            
            # 抽查其他几个操作以确保整体机制正常
            self.assertIn('connect', COMMAND_MAP, "'connect' 操作未能注册！")
            self.assertIn('draw_polygon', COMMAND_MAP, "'draw_polygon' 操作未能注册！")

            print("\n[SUCCESS] All critical operations are registered.")

        except ImportError as e:
            self.fail(f"操作模块加载失败，出现导入错误 (ImportError):\n{e}")
        except Exception as e:
            import traceback
            self.fail(f"操作模块加载过程中出现未知异常:\n{traceback.format_exc()}")

if __name__ == '__main__':
    unittest.main()
