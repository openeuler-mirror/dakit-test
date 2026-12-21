# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import time
from conftest import TelemetrySockInfo


class TestTelemetrySockInfo0002(BaseTestCase):
    """
    description: 支持查看单个连接的详细信息错误命令校验
    test_case_name: 支持查看单个连接的详细信息错误命令校验
    test_case_number: telemetry_sock_info_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行redis，有预期结果E1
        S2.输入命令/knet/stack/net_stat,pid tcp获取所有连接信息，有预期结果E2
        S3.不带pid获取连接信息对应fd的信息/knet/stack/socket_info,fd，有预期结果E3
        S4.输入错误命令/knet/stack/socket_info,pid,fd，有预期结果E4
    results:
        E1.启动成功
        E2.获取到1个连接信息
        E3.获取失败，返回null
        E4.获取失败，返回null
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_sock_info_0002(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.输入命令/knet/stack/net_stat,pid tcp获取所有连接信息，有预期结果E2")
        fd_list, _ = TelemetrySockInfo.get_netstat_fd_list(self.telemetry_channel, pid, 0, 256)

        self.info("E2.获取到1个连接信息")
        self.assert_that(len(fd_list)).is_equal_to(1)
        # 查看一下监听fd信息

        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, fd_list[0])

        self.info("S3.不带pid获取连接信息对应fd的信息/knet/stack/socket_info,fd，有预期结果E3")
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, None)

        self.info("E3.获取失败，返回null")
        self.assert_that(sock_info).is_none()

        self.info("S4.输入错误命令/knet/stack/socket_info,pid,fd，有预期结果E4")
        sock_info = TelemetrySockInfo.get_socket_info(self.telemetry_channel, pid, f",{fd_list[0]}")

        self.info("E4.获取失败，返回null")
        self.assert_that(sock_info).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

