"""设计规范脚本（scripts/design/）的测试。

那两个脚本是直接按文件路径运行的，互相不引用；测试先把那个目录放到模块搜索路径最前面，再按文件名引用。
"""
import os
import sys

DESIGN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'scripts', 'design')
if DESIGN_DIR not in sys.path:
    sys.path.insert(0, DESIGN_DIR)
