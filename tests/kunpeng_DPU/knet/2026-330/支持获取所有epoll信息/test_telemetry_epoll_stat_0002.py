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
import re
from conftest import TelemetryEpollStat


class TestTelemetryEpollStat0002(BaseTestCase):
    """
    description: 支持获取所有epoll信息错误命令校验
    test_case_name: 支持获取所有epoll信息错误命令校验
    test_case_number: telemetry_epoll_stat_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行redis，有预期结果E1
        S2.不带socket_fd_cnt输入/knet/stack/epoll_stat,pid 0 256 0，有预期结果E2
        S3.不带start_socket_fd输入/knet/stack/epoll_stat,pid 0 256，有预期结果E3
        S4.不带epoll_fd_cnt输入/knet/stack/epoll_stat,pid 0，有预期结果E4
        S5.不带start_epoll_fd输入/knet/stack/epoll_stat,pid，有预期结果E5
        S6.输入超过count最大值/knet/stack/epoll_stat,pid 0 256 0 256+1，有预期结果E6
        S7.输入超过count最大值/knet/stack/epoll_stat,pid 0 256+1 0 256，有预期结果E7
    results:
        E1.启动成功
        E2.获取失败，返回null
        E3.获取失败，返回null
        E4.获取失败，返回null
        E5.获取失败，返回null
        E6.获取失败，返回null
        E7.获取失败，返回null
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

    def test_telemetry_epoll_stat_0002(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.不带socket_fd_cnt输入/knet/stack/epoll_stat,pid 0 256 0，有预期结果E2")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid, 0, 256, 0, None)

        self.info("E2.获取失败，返回null")
        self.assert_that(diction).is_none()

        self.info("S3.不带start_socket_fd输入/knet/stack/epoll_stat,pid 0 256，有预期结果E2")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid, 0, 256, None, None)

        self.info("E3.获取失败，返回null")
        self.assert_that(diction).is_none()

        self.info("S4.不带epoll_fd_cnt输入/knet/stack/epoll_stat,pid 0，有预期结果E4")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid, 0, None, None, None)

        self.info("E4.获取失败，返回null")
        self.assert_that(diction).is_none()

        self.info("S5.不带start_epoll_fd输入/knet/stack/epoll_stat,pid，有预期结果E5")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid, 0, None, None, None)

        self.info("E5.获取失败，返回null")
        self.assert_that(diction).is_none()

        self.info("S6.输入超过count最大值/knet/stack/epoll_stat,pid 0 256 0 256+1，有预期结果E6")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid, 0, 256, 0, 256 + 1)

        self.info("E6.获取失败，返回null")
        self.assert_that(diction).is_none()

        self.info("S7.输入超过count最大值/knet/stack/epoll_stat,pid 0 256+1 0 256，有预期结果E7")
        diction = TelemetryEpollStat.get_epoll_stat(self.telemetry_channel, pid, 0, 256 + 1, 0, 256)

        self.info("E7.获取失败，返回null")
        self.assert_that(diction).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
