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
from conftest import TelemetryEpollStat


class TestTelemetryFdCount0002(BaseTestCase):
    """
    description: 支持获取句柄个数单进程下获取udp句柄个数检查
    test_case_name: 支持获取句柄个数单进程下获取udp句柄个数检查
    test_case_number: telemetry_fd_count_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行iperf3，有预期结果E1
        S2.查看udp个数/knet/stack/fd_count,pid udp，有预期结果E2
        S3.客户端iperf3打流4并发，打流时查看udp个数/knet/stack/fd_count,pid udp，有预期结果E3
        S4.等待客户端打完，查看udp个数/knet/stack/fd_count,pid udp，有预期结果E4
        S5.客户端iperf3打流8并发，打流时查看udp个数/knet/stack/fd_count,pid udp，有预期结果E5
        S6.等待客户端打完，查看udp个数/knet/stack/fd_count,pid udp，有预期结果E6
    results:
        E1.启动成功
        E2.个数为0
        E3.个数为4
        E4.个数为0
        E5.个数为8
        E6.个数为0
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

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_fd_count_0002(self):
        self.info("S1.服务端劫持运行iperf3，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("iperf")
        pid = pids[0]

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.查看udp个数/knet/stack/fd_count,pid udp，有预期结果E2")
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid, "udp")

        self.info("E2.个数为0")
        self.assert_that(count).is_equal_to(0)

        self.info("S3.客户端iperf3打流4并发，打流时查看udp个数/knet/stack/fd_count,pid udp，有预期结果E3")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=4, udp=True)
        time.sleep(2)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid, "udp")

        self.info("E3.个数为4")
        self.assert_that(count).is_equal_to(4)

        self.info("S4.等待客户端打完，查看udp个数/knet/stack/fd_count,pid udp，有预期结果E4")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 4)
        self.assert_that(perf).is_greater_than(0)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid, "udp")

        self.info("E4.个数为0")
        self.assert_that(count).is_equal_to(0)

        self.info("S5.客户端iperf3打流8并发，打流时查看udp个数/knet/stack/fd_count,pid udp，有预期结果E5")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=8, udp=True)
        time.sleep(2)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid, "udp")

        self.info("E5.个数为8")
        self.assert_that(count).is_equal_to(8)

        self.info("S6.等待客户端打完，查看udp个数/knet/stack/fd_count,pid udp，有预期结果E6")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 8)
        self.assert_that(perf).is_greater_than(0)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid, "udp")

        self.info("E6.个数为0")
        self.assert_that(count).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

