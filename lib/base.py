# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import logging
import pytest
import traceback
import logging
from typing import Any


class AssertThat:
    def __init__(self, actual):
        self.actual = actual

    def _print_traceback(self, msg):
        print("-----------------------------------------------------")
        stack = traceback.extract_stack()
        for frame in stack[-5:]:
            print(f"{frame.filename}:{frame.lineno} in {frame.name}")
            print(f"  {frame.line}")
        print("-----------------------------------------------------")
        print("ASSERT ERROR:")
        print(msg)
        raise AssertionError

    def is_none(self):
        """断言为None"""
        if self.actual is not None:
            self._print_traceback(f"Expected not None, but got None")
        return self

    def is_not_none(self):
        """断言不为None"""
        if self.actual is None:
            self._print_traceback(f"Expected not None, but got None")
        return self

    def is_equal_to(self, expected):
        """断言等于"""
        if self.actual != expected:
            self._print_traceback(f"Expected\n{expected}\nis equal to {self.actual}")
        return self

    def is_less_than(self, expected):
        """断言小于"""
        if self.actual >= expected:
            self._print_traceback(f"Expected\n{self.actual}\nto be less than {expected}")
        return self
    
    def is_between(self, left, right):
        """断言在某个范围内"""
        if self.actual < left or self.actual > right:
            self._print_traceback(f"Expected\n{self.actual}\nto be between {left} and {right}")
        return self

    def is_greater_than(self, expected):
        """断言大于"""
        if self.actual <= expected:
            self._print_traceback(f"Expected\n{self.actual}\nto be greater than {expected}")
        return self

    def is_not_equal_to(self, expected):
        """断言不等于"""
        if self.actual == expected:
            self._print_traceback(f"Expected\n{expected}\nis not equal to {self.actual}")
        return self

    def is_true(self):
        """断言为True"""
        if not bool(self.actual):
            self._print_traceback(f"Expected True, but got {self.actual}")
        return self

    def contains(self, item):
        """断言包含"""
        if item not in self.actual:
            self._print_traceback(f"Expected\n{self.actual}\nto contain {item}")
        return self

    def does_not_contain(self, item):
        """断言不包含"""
        if item in self.actual:
            self._print_traceback(f"Expected\n{self.actual}\nnot to contain {item}")
        return self

    def is_not_empty(self):
        """断言不包含"""
        if not self.actual:
            self._print_traceback(f"Expected empty")
        return self

    def is_empty(self):
        """断言为空"""
        if self.actual:
            self._print_traceback(f"Expected empty but not")
        return self

    def is_greater_than_or_equal_to(self, expected):
        """断言大于等于"""
        if self.actual < expected:
            self._print_traceback(f"Expected\n{self.actual}\nto be greater than {expected}")
        return self


class BaseTestCase:
    """Pytest 测试基类
    - 提供 self.info() 等日志方法
    - 通过类属性实现测试方法间共享变量
    """

    # ========== 日志功能 ==========
    def setup_method(self, method):
        self._logger = logging.getLogger(self.__class__.__name__)
        # 使用 method.__name__ 获取测试方法名
        # self._logger.info(f"========== {method.__name__} 开始 ==========")

    def teardown(self):
        pass
        # self._logger.info(f"========== {method.__name__} 结束 ==========\n")

    def info(self, msg: str, *args, **kwargs):
        self._logger.info(msg, *args, **kwargs)

    def debug(self, msg: str, *args, **kwargs):
        """打印 DEBUG 级别日志"""
        self._logger.debug(msg, *args, **kwargs)

    def warning(self, msg: str, *args, **kwargs):
        """打印 WARNING 级别日志"""
        self._logger.warning(msg, *args, **kwargs)

    def error(self, msg: str, *args, **kwargs):
        """打印 ERROR 级别日志"""
        self._logger.error(msg, *args, **kwargs)

    # 也可以提供辅助方法获取/设置共享变量
    @classmethod
    def get_shared(cls, name: str, default: Any = None) -> Any:
        """安全获取类级别共享变量"""
        return getattr(cls, name, default)

    @classmethod
    def set_shared(cls, name: str, value: Any):
        """设置类级别共享变量"""
        setattr(cls, name, value)

    @staticmethod
    def assert_that(actual):
        """
        断言
        """
        return AssertThat(actual)