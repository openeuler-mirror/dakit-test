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


class TestTelemetryFdCount0006(BaseTestCase):
    """
    description: 支持获取句柄个数多进程下获取udp句柄个数检查
    test_case_name: 支持获取句柄个数多进程下获取udp句柄个数检查
    test_case_number: telemetry_fd_count_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行iperf3进程1和进程2，有预期结果E1
        S2.查看udp个数/knet/stack/fd_count,进程2pid udp，有预期结果E2
        S3.客户端iperf3对进程2打流4并发，打流时查看udp个数/knet/stack/fd_count,进程1pid udp，有预期结果E3
        S4.打流时查看udp个数/knet/stack/fd_count,进程2pid udp，有预期结果E4
        S5.等待客户端打完，查看udp个数/knet/stack/fd_count,进程2pid udp，有预期结果E5
        S6.客户端iperf3对进程1打流8并发，打流时查看udp个数/knet/stack/fd_count,进程1pid udp，有预期结果E6
        S7.等待客户端打完，查看udp个数/knet/stack/fd_count,进程1pid udp，有预期结果E7
    results:
        E1.启动成功
        E2.个数为0
        E3.个数为0
        E4.个数为4
        E5.个数为0
        E6.个数为8
        E7.个数为0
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
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 12480
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.server_channel2.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")

    def test_telemetry_fd_count_0006(self):
        self.info("S1.服务端劫持运行iperf3进程1和进程2，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.server_channel2.knet_start_iperf3_server(self.ip, self.port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("iperf")
        pid1 = pids[0]
        pid2 = pids[1]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.查看udp个数/knet/stack/fd_count,进程2pid udp，有预期结果E2")
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid1, "udp")

        self.info("E2.个数为0")
        self.assert_that(count).is_equal_to(0)

        self.info("S3.客户端iperf3对进程2打流4并发，打流时查看udp个数/knet/stack/fd_count,进程1pid udp，有预期结果E3")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=4, udp=True)
        time.sleep(2)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid1, "udp")

        self.info("E3.个数为0")
        self.assert_that(count).is_equal_to(0)

        self.info("S4.打流时查看udp个数/knet/stack/fd_count,进程2pid udp，有预期结果E4")
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "udp")

        self.info("E4.个数为4")
        self.assert_that(count).is_equal_to(4)

        self.info("S5.等待客户端打完，查看tcp个数/knet/stack/fd_count,进程2pid tcp，有预期结果E5")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 4)
        self.assert_that(perf).is_greater_than(0)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "udp")

        self.info("E5.个数为0")
        self.assert_that(count).is_equal_to(0)

        self.info("S6.客户端iperf3对进程1打流8并发，打流时查看udp个数/knet/stack/fd_count,进程1pid udp，有预期结果E6")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=8, udp=True)
        time.sleep(2)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "udp")

        self.info("E6.个数为8")
        self.assert_that(count).is_equal_to(8)

        self.info("S7.等待客户端打完，查看udp个数/knet/stack/fd_count,进程1pid udp，有预期结果E7")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 8)
        self.assert_that(perf).is_greater_than(0)
        count = TelemetryEpollStat.get_fd_count(self.telemetry_channel, pid2, "udp")

        self.info("E7.个数为0")
        self.assert_that(count).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

