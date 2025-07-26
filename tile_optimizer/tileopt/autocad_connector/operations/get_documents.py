# -*- coding: utf-8 -*-
"""
此操作用于获取AutoCAD中所有已打开的文档列表。
"""
from typing import List, Dict, Any
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str) -> Dict[str, Any]:
    """
    获取AutoCAD应用程序中所有打开的文档列表。
    采用“按需初始化、用后即弃”的COM上下文管理模式。

    Args:
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
    """
    pythoncom.CoInitialize()
    try:
        if not prog_id:
            return {'success': False, 'error': '未提供ProgID'}
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法连接到ProgID为 {prog_id} 的AutoCAD实例', 'details': _unwrap_com_error(e)}

        docs = acad_app.Documents
        doc_list: List[Dict[str, Any]] = []
        active_doc_obj = None

        # 安全地获取活动文档名称
        current_active_doc_name = ""
        try:
            if acad_app.ActiveDocument:
                current_active_doc_name = acad_app.ActiveDocument.Name
        except Exception:
            print("[GET_DOCS_OP WARNING] 无法获取当前活动文档名称。")

        # 遍历文档集合：直接迭代而不是按索引访问，避免部分版本 AutoCAD 对于非活动文档 `Item(i)` 抛出异常
        try:
            for doc in docs:
                try:
                    doc_name = doc.Name
                    is_active = (doc_name == current_active_doc_name)
                    doc_data = {
                        "name": doc_name,
                        "path": doc.FullName,
                        "is_active": is_active
                    }
                    doc_list.append(doc_data)
                    if is_active:
                        active_doc_obj = doc_data
                except Exception as inner_e:
                    print(f"[GET_DOCS_OP WARNING] 遍历文档时出错: {inner_e}")
                    continue
        except Exception as outer_e:
            # 某些 AutoCAD 版本不支持直接迭代 Documents，此时回退到旧的按索引访问方式
            print(f"[GET_DOCS_OP INFO] 直接迭代 Documents 失败，将回退到按索引访问: {outer_e}")
            for i in range(docs.Count):
                try:
                    doc = docs.Item(i)
                    doc_name = doc.Name
                    is_active = (doc_name == current_active_doc_name)
                    doc_data = {
                        "name": doc_name,
                        "path": doc.FullName,
                        "is_active": is_active
                    }
                    doc_list.append(doc_data)
                    if is_active:
                        active_doc_obj = doc_data
                except Exception as e:
                    print(f"[GET_DOCS_OP WARNING] 无法获取文档列表中的第 {i} 个文档: {str(e)}")
                    continue

        return {
            'success': True,
            'documents': doc_list,
            'active_document': active_doc_obj
        }
    except pythoncom.com_error as e:
        return {'success': False, 'error': '访问AutoCAD文档时发生COM错误', 'details': _unwrap_com_error(e)}
    except Exception as e:
        error_message = f"遍历AutoCAD文档时发生未知错误: {str(e)}"
        print(f"[GET_DOCS_OP ERROR] {error_message}")
        return {'success': False, 'error': error_message}
    finally:
        pythoncom.CoUninitialize()
