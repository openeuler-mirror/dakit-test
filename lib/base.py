# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

import logging
import pytest
import traceback
import logging
from typing import Any
import inspect
import platform
import socket
import subprocess
import threading
import time


class AssertThat:
    """链式断言对象，失败时抛出带定位信息的 AssertionError。

    用法: self.assert_that(actual).is_equal_to(expected)
    """

    def __init__(self, actual):
        self.actual = actual

    @staticmethod
    def _fail(msg: str) -> None:
        # 跳过 _fail 和断言方法两层，定位到用例中真正写断言的那一行
        frame = inspect.currentframe().f_back.f_back
        where = f"{frame.f_code.co_filename}:{frame.f_lineno}"
        raise AssertionError(f"{msg}\n  at {where}") from None

    def is_none(self):
        """断言为 None"""
        if self.actual is not None:
            self._fail(f"Expected None, but got {self.actual!r}")
        return self

    def is_not_none(self):
        """断言不为 None"""
        if self.actual is None:
            self._fail("Expected not None, but got None")
        return self

    def is_equal_to(self, expected):
        """断言相等"""
        if self.actual != expected:
            self._fail(f"Expected: {expected!r}\nActual:   {self.actual!r}")
        return self

    def is_not_equal_to(self, expected):
        """断言不相等"""
        if self.actual == expected:
            self._fail(f"Expected NOT equal to: {expected!r}\nActual: {self.actual!r}")
        return self

    def is_less_than(self, expected):
        """断言小于"""
        if not self.actual < expected:
            self._fail(f"Expected {self.actual!r} < {expected!r}")
        return self

    def is_less_than_or_equal_to(self, expected):
        """断言小于等于"""
        if not self.actual <= expected:
            self._fail(f"Expected {self.actual!r} <= {expected!r}")
        return self

    def is_greater_than(self, expected):
        """断言大于"""
        if not self.actual > expected:
            self._fail(f"Expected {self.actual!r} > {expected!r}")
        return self

    def is_greater_than_or_equal_to(self, expected):
        """断言大于等于"""
        if not self.actual >= expected:
            self._fail(f"Expected {self.actual!r} >= {expected!r}")
        return self

    def is_between(self, left, right):
        """断言 left <= actual <= right"""
        if not left <= self.actual <= right:
            self._fail(f"Expected {left!r} <= {self.actual!r} <= {right!r}")
        return self

    def is_true(self):
        """断言为真"""
        if not self.actual:
            self._fail(f"Expected truthy, but got {self.actual!r}")
        return self

    def is_false(self):
        """断言为假（新增）"""
        if self.actual:
            self._fail(f"Expected falsy, but got {self.actual!r}")
        return self

    def contains(self, *items):
        """断言包含"""
        for i in items:
            if i not in self.actual:
                self._fail(f"Expected\n{self.actual}\nto contain {i}")
        return self

    def does_not_contain(self, *items):
        """断言不包含"""
        for i in items:
            if i in self.actual:
                self._fail(f"Expected\n{self.actual}\nnot contain {i}")
        return self

    def is_empty(self):
        """断言为空"""
        if self.actual:
            self._fail(f"Expected empty, but got {self.actual!r}")
        return self

    def is_not_empty(self):
        """断言非空"""
        if not self.actual:
            self._fail("Expected non-empty, but got empty")
        return self


class BaseTestCase:
    """Pytest 测试基类
    - 提供 self.info() 等日志方法
    - 通过类属性实现测试方法间共享变量
    """
    def _tcp_open(self, ip, port, timeout=2.0):
        try:
            with socket.create_connection((ip, port), timeout=timeout):
                return True
        except OSError:
            return False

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

    def ping_once(self, ip, timeout=1.0, interface=None):
        """
        执行机对 ip 发 1 个 ICMP 包，最多等 timeout 秒。
        不发重试、不循环、不无限等；超时/无 ping 命令都返回 False。
        interface: Linux 用 -I（网卡名或源 IP），Windows 用 -S（源 IP）
        """
        timeout = max(0.2, float(timeout))
        if platform.system().lower().startswith("win"):
            cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000))]
            if interface:
                cmd += ["-S", interface]
        else:
            # iputils 的 -W 是“等回包”的秒数；取整避免老版本不认小数
            cmd = ["ping", "-c", "1", "-W", str(max(1, int(round(timeout))))]
            if interface:
                cmd += ["-I", interface]
        cmd.append(ip)
        try:
            return subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout + 1,          # 双保险：进程本身也不会挂死
            ).returncode == 0
        except Exception:
            self.error("ping对端时发生错误")
            return False

    def wait_remote_reboot(self, ip, down_timeout=180, up_timeout=900, interval=3,
                        require_port=22, interface=None):
        """
        等待 ip 对应环境完成重启并恢复。
        down_timeout : 等它断开的上限(s)
        up_timeout   : 等它恢复的上限(s)；None = 一直等
        require_port : 恢复判定除 ping 外还要 TCP 可达的端口；None = 只看 ping
        返回 True/False；失败原因打在日志里。
        """
        start = time.monotonic()

        # 阶段一：等它真的断开
        self.info(f"[wait] 等待 {ip} 断开（上限 {down_timeout}s）...")
        deadline = start + down_timeout
        while time.monotonic() < deadline:
            if not self.ping_once(ip, 1.0, interface):
                break
            time.sleep(interval)
        else:
            self.info(f"[wait] {down_timeout}s 内 {ip} 一直可达，无法确认已重启")
            return False

        # 阶段二：等它恢复
        self.info(f"[wait] {ip} 已断开，等待恢复"
            f"{'（上限 %ds）' % up_timeout if up_timeout else '（不设上限）'}...")
        deadline = None if up_timeout is None else time.monotonic() + up_timeout
        last_log = time.monotonic()
        while deadline is None or time.monotonic() < deadline:
            ping_ok = self.ping_once(ip, 1.0, interface)
            if ping_ok and (require_port is None or self._tcp_open(ip, require_port)):
                self.info(f"[wait] {ip} 已恢复，耗时 {time.monotonic() - start:.0f}s")
                return True
            now = time.monotonic()
            if now - last_log >= 30:       # 别每 3 秒刷一行
                state = "ping通但端口未起" if ping_ok else "仍不可达"
                self.info(f"[wait] {state}，已等 {now - start:.0f}s")
                last_log = now
            time.sleep(interval)

        self.info(f"[wait] {up_timeout}s 内 {ip} 未恢复")
        return False