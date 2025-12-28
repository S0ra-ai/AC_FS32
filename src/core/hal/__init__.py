'''
:brief 硬件调用
'''

import sys
if sys.platform[:3] == 'win':
    from .hal_win import *
else:
    raise ImportError(f"Unsupported platform: {sys.platform}")