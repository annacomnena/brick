#!/usr/bin/env python3
"""
修正 pythonocc-core 导入语句的脚本

根据正确的导入方式，批量修正 geometry_adapter.py 中的所有导入语句。
"""

import re
import os

def fix_occ_imports():
    """修正 OCC 导入语句"""
    
    # 定义正确的导入映射
    import_fixes = {
        # 基础几何
        'from OCC.Core import gp_Pnt': 'from OCC.Core.gp import gp_Pnt',
        'from OCC.Core import gp_Vec': 'from OCC.Core.gp import gp_Vec', 
        'from OCC.Core import gp_Dir': 'from OCC.Core.gp import gp_Dir',
        'from OCC.Core import gp_Ax1': 'from OCC.Core.gp import gp_Ax1',
        'from OCC.Core import gp_Trsf': 'from OCC.Core.gp import gp_Trsf',
        'from OCC.Core import gp_GTrsf': 'from OCC.Core.gp import gp_GTrsf',
        
        # 构建器 API
        'from OCC.Core import BRepBuilderAPI_MakePolygon': 'from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon',
        'from OCC.Core import BRepBuilderAPI_MakeFace': 'from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeFace',
        'from OCC.Core import BRepBuilderAPI_Transform': 'from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform',
        'from OCC.Core import BRepBuilderAPI_GTransform': 'from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_GTransform',
        'from OCC.Core import BRepBuilderAPI_MakeVertex': 'from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeVertex',
        
        # 布尔运算 API
        'from OCC.Core import BRepAlgoAPI_Common': 'from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common',
        'from OCC.Core import BRepAlgoAPI_Fuse': 'from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse',
        'from OCC.Core import BRepAlgoAPI_Cut': 'from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut',
        
        # 属性计算
        'from OCC.Core import GProp_GProps': 'from OCC.Core.GProp import GProp_GProps',
        'from OCC.Core import BRepGProp_Face': 'from OCC.Core.BRepGProp import BRepGProp_Face',
        
        # 拓扑探索
        'from OCC.Core import TopExp_Explorer': 'from OCC.Core.TopExp import TopExp_Explorer',
        'from OCC.Core import TopAbs_VERTEX': 'from OCC.Core.TopAbs import TopAbs_VERTEX',
        'from OCC.Core import TopAbs_FACE': 'from OCC.Core.TopAbs import TopAbs_FACE',
        'from OCC.Core import TopAbs_IN': 'from OCC.Core.TopAbs import TopAbs_IN',
        'from OCC.Core import TopAbs_ON': 'from OCC.Core.TopAbs import TopAbs_ON',
        
        # 其他模块
        'from OCC.Core import BRep_Tool': 'from OCC.Core.BRep import BRep_Tool',
        'from OCC.Core import Bnd_Box': 'from OCC.Core.Bnd import Bnd_Box',
        'from OCC.Core import BRepBndLib': 'from OCC.Core.BRepBndLib import BRepBndLib',
        'from OCC.Core import BRepClass_FaceClassifier': 'from OCC.Core.BRepClass import BRepClass_FaceClassifier',
        'from OCC.Core import BRepCheck_Analyzer': 'from OCC.Core.BRepCheck import BRepCheck_Analyzer',
        'from OCC.Core import BRepExtrema_DistShapeShape': 'from OCC.Core.BRepExtrema import BRepExtrema_DistShapeShape',
        'from OCC.Core import BRepOffsetAPI_MakeOffsetShape': 'from OCC.Core.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape',
        'from OCC.Core import GeomAbs_Arc': 'from OCC.Core.GeomAbs import GeomAbs_Arc',
    }
    
    # 读取文件
    file_path = '../tileopt/geometry_adapter.py'
    if not os.path.exists(file_path):
        print(f"文件不存在: {file_path}")
        return False
    
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 应用修正
    modified = False
    for old_import, new_import in import_fixes.items():
        if old_import in content:
            content = content.replace(old_import, new_import)
            modified = True
            print(f"修正: {old_import} -> {new_import}")
    
    # 处理复合导入语句
    # 例如: from OCC.Core import gp_Pnt, gp_Vec, gp_Dir
    compound_patterns = [
        (r'from OCC\.Core import (gp_Pnt, gp_Vec, gp_Dir)', 
         'from OCC.Core.gp import gp_Pnt, gp_Vec, gp_Dir'),
        (r'from OCC\.Core import (BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace)',
         'from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace'),
        (r'from OCC\.Core import (BRepAlgoAPI_Cut, BRepAlgoAPI_Common, BRepAlgoAPI_Fuse)',
         'from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Common, BRepAlgoAPI_Fuse'),
        (r'from OCC\.Core import (GProp_GProps, BRepGProp_Face)',
         'from OCC.Core.GProp import GProp_GProps\\nfrom OCC.Core.BRepGProp import BRepGProp_Face'),
    ]
    
    for pattern, replacement in compound_patterns:
        if re.search(pattern, content):
            content = re.sub(pattern, replacement, content)
            modified = True
            print(f"修正复合导入: {pattern}")
    
    # 写回文件
    if modified:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ 已修正 {file_path} 中的导入语句")
        return True
    else:
        print("❌ 没有发现需要修正的导入语句")
        return False

def print_correct_imports():
    """打印正确的导入语句示例"""
    print("\n=== 正确的 pythonocc-core 导入方式 ===")
    print("""
# 基础几何
from OCC.Core.gp import gp_Pnt, gp_Vec, gp_Dir, gp_Ax1, gp_Trsf, gp_GTrsf

# 构建器 API  
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_Transform, BRepBuilderAPI_GTransform,
    BRepBuilderAPI_MakeVertex
)

# 布尔运算 API
from OCC.Core.BRepAlgoAPI import (
    BRepAlgoAPI_Common, BRepAlgoAPI_Fuse, BRepAlgoAPI_Cut
)

# 属性计算
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import BRepGProp_Face

# 拓扑探索
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_VERTEX, TopAbs_FACE, TopAbs_IN, TopAbs_ON

# 其他常用模块
from OCC.Core.BRep import BRep_Tool
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import BRepBndLib
from OCC.Core.BRepClass import BRepClass_FaceClassifier
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.BRepExtrema import BRepExtrema_DistShapeShape
from OCC.Core.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
""")

if __name__ == "__main__":
    print("修正 pythonocc-core 导入语句")
    print("=" * 50)
    
    success = fix_occ_imports()
    
    if success:
        print("\n🎉 导入语句修正完成！")
    else:
        print("\n⚠️ 修正过程中可能存在问题")
    
    print_correct_imports()
