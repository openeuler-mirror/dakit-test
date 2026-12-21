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
from conftest import TelemetryNetStat


class TestTelemetryNetStat0004(BaseTestCase):
    """
    description: 支持获取所有连接信息单进程下udp所有连接信息范围检查
    test_case_name: 支持获取所有连接信息单进程下udp所有连接信息范围检查
    test_case_number: telemetry_net_stat_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行iperf3，有预期结果E1
        S2.输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2
        S3.客户端iperf3 udp 1并发打流，打流时输入命令/knet/stack/net_stat,pid 1 3获取fd为1以上的链接信息，有预期结果E3
        S4.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 1 2获取fd为1以上的链接信息，有预期结果E4
        S5.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 1 3获取fd为1以上的链接信息，有预期结果E5
        S6.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 1 6获取fd为1以上的链接信息，有预期结果E6
        S7.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 200 100获取fd为200以上的链接信息，有预期结果E7
    results:
        E1.启动成功
        E2.获取到0个udp连接信息（可能有tcp信息）
        E3.获取到1个udp连接信息
        E4.获取到0个udp连接信息
        E5.获取到1个udp连接信息
        E6.获取到4个udp连接信息
        E7.没获取到，返回空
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

    def test_telemetry_net_stat_0004(self):
        self.info("S1.服务端劫持运行iperf3，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("iperf")
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.输入命令/knet/stack/net_stat,pid 0 256获取所有连接信息，有预期结果E2")
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 0, 256)

        self.info("E2.获取到0个udp连接信息（可能有tcp信息）")
        ret = TelemetryNetStat.get_udp_fd_count(diction)
        self.assert_that(ret).is_equal_to(0)

        self.info("S3.客户端iperf3 udp 1并发打流，打流时输入命令/knet/stack/net_stat,pid 1 3获取fd为1以上的链接信息，有预期结果E3")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, processes=1, udp=True)
        time.sleep(2)
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 1, 3)

        self.info("E3.获取到1个udp连接信息")
        ret = TelemetryNetStat.get_udp_fd_count(diction)
        self.assert_that(ret).is_equal_to(1)

        self.client_channel.knet_channel_stop_process()

        self.info("S4.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 1 2获取fd为1以上的链接信息，有预期结果E4")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, processes=4, udp=True)
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 1, 2)

        self.info("E4.获取到0个udp连接信息")
        ret = TelemetryNetStat.get_udp_fd_count(diction)
        self.assert_that(ret).is_equal_to(0)

        self.info("S5.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 1 3获取fd为1以上的链接信息，有预期结果E5")
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 1, 3)

        self.info("E5.获取到1个udp连接信息")
        ret = TelemetryNetStat.get_udp_fd_count(diction)
        self.assert_that(ret).is_equal_to(1)

        self.info("S6.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 1 6获取fd为1以上的链接信息，有预期结果E6")
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 1, 6)

        self.info("E6.获取到4个udp连接信息")
        ret = TelemetryNetStat.get_udp_fd_count(diction)
        self.assert_that(ret).is_equal_to(4)

        self.info("S7.客户端iperf3 udp 4并发打流，打流时输入命令/knet/stack/net_stat,pid 200 100获取fd为200以上的链接信息，有预期结果E7")
        diction, _ = TelemetryNetStat.get_netstat_info(self.telemetry_channel, pid, 200, 100)

        self.info("E7.没获取到，返回空")
        self.assert_that(diction).is_empty()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

