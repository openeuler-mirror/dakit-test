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
from conftest import TelemetryPortUsage


class TestTelemetryPortUsage0009(BaseTestCase):
    """
    description: 网卡带宽包率单进程劫单网口流分叉，包率和带宽一致性校验
    test_case_name: 网卡带宽包率单进程劫单网口流分叉，包率和带宽一致性校验
    test_case_number: knet_usage_port_0009
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程单网口开启流分叉
    steps:
        S1.使用iperf3打流10秒4096包长1并发，有预期结果E1
        S2.使用iperf3打流10秒4096包长1并发，在打流中统计其中5秒内包率和带宽，有预期结果E2
    results:
        E1.获取到当前带宽性能
        E2.iperf3打流带宽性能与统计rx的一致，且性能无明显下降(0.9系数)
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程单网口开启流分叉")
        self.server, self.client, self.server2 = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        if not self.server_channel.check_env_bifur_enable():
            self.server_channel.knet_print_failed("环境未使能流分叉功能!")

        if self.server_channel.knet_set_single_bifur(self.server_channel.int_info):
            self.server_channel.knet_print_failed("环境使能单网口流分叉功能失败!")

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_task_set = f"{numa_min}-{numa_max}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["def_sendbuf"] = 1048576
        self.knet_comm_conf["proto_stack"]["def_recvbuf"] = 1048576
        self.server_channel.knet_set_config(self.knet_comm_conf)


    def test_telemetry_port_usage_0009(self):
        self.info("S1.使用iperf3打流10秒4096包长1并发，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, task_set=self.server_task_set)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip,
                                                        self.iperf3_port,
                                                        self.client_task_set,
                                                        run_time=10,
                                                        pktlen=4096,
                                                        processes=1)
        time.sleep(10)

        self.info("E1.获取到当前带宽性能")
        ret = self.client_channel.knet_recv_output()
        perf1 = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf1).is_greater_than(0)

        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S2.使用iperf3打流10秒4096包长1并发，在打流中统计其中5秒内包率和带宽，有预期结果E2")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port, task_set=self.server_task_set)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip,
                                                        self.iperf3_port,
                                                        self.client_task_set,
                                                        run_time=10,
                                                        pktlen=4096,
                                                        processes=1)
        time.sleep(2)

        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 5)
        self.assert_that(ret).is_not_none()
        avgs = TelemetryPortUsage.get_all_bytes_and_pkts_avg(ret)
        self.assert_that(avgs).is_not_none()

        self.info("E2.iperf3打流带宽性能与统计rx的一致，且性能无明显下降(0.9系数)")
        ret = self.client_channel.knet_recv_output()
        perf2 = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf2).is_greater_than(0)

        # 获取到0~5秒的平均rx性能与iperf打流性能基本一致
        self.assert_that(avgs[2]).is_between(0.9 * perf2, 1.1 * perf2)
        # 第二次打流与第一次性能基本一致
        self.assert_that(perf2).is_greater_than(0.9 * perf1)


    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
