# -*- coding: utf-8 -*-
"""h3_body_check.py — 已废弃别名（2026-11-03 收编）

H3 六段式校验唯一权威已统一为同目录 `check_h3.py`（其内部已集成上游
validate_prompt.py 官方规格校验，即本文件原来的职责）。

本文件仅保留为兼容别名：所有调用自动转交 `check_h3.py`，避免改动既有命令与编排器。
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "check_h3.py")


def main():
    if not os.path.isfile(TARGET):
        print("[FAIL] check_h3.py 不存在")
        return 2
    print("[deprecated] h3_body_check.py 已废弃，转交 check_h3.py"
          "（H3 六段式唯一权威，已含官方规格校验）")
    r = subprocess.run([sys.executable, TARGET] + sys.argv[1:],
                       capture_output=False)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
