# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

# -*- coding: utf-8 -*-
# !/usr/bin/python

try:
    from pytest_testkit.lib.common.log import logger as _logger
except Exception:  # pragma: no cover - 脱离 pytest_testkit 时降级为 logging
    import logging

    _logger = logging.getLogger(__name__)
    if not _logger.handlers:
        _h = logging.StreamHandler()
        _h.setFormatter(logging.Formatter("[%(asctime)s][%(levelname)s][%(module)s] %(message)s"))
        _logger.addHandler(_h)
        _logger.setLevel(logging.INFO)
        _logger.propagate = False


# 失败信息前的分隔标识, 与原有 knet_print_failed 的输出保持兼容
FAILED_TAG = "----- ERROR -----"


def _format(msg, *args):
    """
    统一格式化入参

    - 只传一个参数: 直接转 str, 保持 f-string / 已拼接字符串的原样输出
    - 传了附加参数: 按 % 风格格式化; 格式化失败则退化为空格拼接, 避免打印本身抛异常
    """
    if not args:
        return msg if isinstance(msg, str) else str(msg)
    try:
        return msg % args
    except Exception:
        return " ".join(str(item) for item in (msg,) + args)


class DpuLogging:
    """终端打印统一入口, 以单例 output 的形式在各处使用"""
    @staticmethod
    def info(msg, *args):
        """普通信息打印"""
        _logger.info(_format(msg, *args))

    @staticmethod
    def failed(msg, *args):
        """失败/异常信息打印, 输出 ERROR 级别并带统一前缀"""
        _logger.error("%s\n%s" % (FAILED_TAG, _format(msg, *args)))

    @staticmethod
    def warn(msg, *args):
        """警告信息打印"""
        _logger.warning(_format(msg, *args))

    @staticmethod
    def debug(msg, *args):
        """调试信息打印"""
        _logger.debug(_format(msg, *args))

    # ---- 语义化别名, 便于不同模块迁移时选择贴切的命名 ----
    @staticmethod
    def error(msg, *args):
        """同 failed, 便于惯用 error 命名的调用方迁移"""
        DpuLogging.failed(msg, *args)

    @staticmethod
    def print(msg, *args):
        """同 info, 便于 print 风格调用迁移"""
        DpuLogging.info(msg, *args)

dpu_logging = DpuLogging()
