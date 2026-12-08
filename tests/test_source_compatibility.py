"""源码兼容性验收：每个 Python 文件都在 docstring 后启用延迟注解。"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path


class TestSourceCompatibility(unittest.TestCase):
    def test_docstring_then_future_annotations(self):
        root = Path(__file__).resolve().parents[1]
        paths = []
        for name in ("xuanos", "tests", "playground"):
            directory = root / name
            if directory.exists():
                paths.extend(directory.rglob("*.py"))

        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=path.relative_to(root)):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                self.assertTrue(tree.body, "文件不能为空")
                self.assertTrue(ast.get_docstring(tree), "缺少模块 docstring")
                self.assertGreater(len(tree.body), 1, "docstring 后缺少 future 导入")
                future = tree.body[1]
                self.assertIsInstance(future, ast.ImportFrom)
                self.assertEqual(future.module, "__future__")
                self.assertIn(
                    "annotations", [alias.name for alias in future.names]
                )


if __name__ == "__main__":
    unittest.main()
