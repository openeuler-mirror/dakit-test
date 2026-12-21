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
from resources.DPU.system_fuc.knet.knet_telemetry_api import knetTelemetryApi
import time


class TestTelemetryPbufStat0001(BaseTestCase):
    """
    description:旧telemetry统计信息单进程下获取pbuf统计数据字段检查
    test_case_name: 旧telemetry统计信息单进程下获取pbuf统计数据字段检查
    test_case_number: telemetry_pbuf_stat_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.构造触发所有字段增长（约4个），命令/knet/stack/pbuf_stat, pid检查增长是否符合预期，有预期结果E1
    results:
        E1.增长均符合预期
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.key = "pbuf_stat"

    def test_telemetry_pbuf_stat_0001(self):
        self.info("S1.构造触发所有字段增长（约4个），命令/knet/stack/pbuf_stat, pid检查增长是否符合预期，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")

        pids, _ = self.telemetry_channel.get_process_pid("iperf3")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["ipFragPktNum"]).is_equal_to(0)
        self.assert_that(stats1["tcpReassPktNum"]).is_equal_to(0)
        self.assert_that(stats1["sendBufPktNum"]).is_equal_to(0)
        self.assert_that(stats1["recvBufPktNum"]).is_equal_to(0)

        # 打2000包长udp报文
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_bytes=2000, pktlen=2000, processes=1, udp=True)
        self.client_channel.knet_recv_output(wait_time=3)

        self.info("E1.增长均符合预期")
        stats2 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats2).is_not_none()
        self.assert_that(stats2["ipFragPktNum"]).is_equal_to(2)
        self.assert_that(stats2["tcpReassPktNum"]).is_equal_to(0)
        self.assert_that(stats2["recvBufPktNum"]).is_equal_to(0)

        # 打4096包长udp报文
        self.client_channel2.knet_start_iperf3_benchmark(self.ip, self.port, run_bytes=4096, pktlen=4096, processes=1, udp=True)
        self.client_channel2.knet_recv_output(wait_time=3)
        stats3 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats3).is_not_none()
        self.assert_that(stats3["ipFragPktNum"]).is_equal_to(5)
        self.assert_that(stats3["tcpReassPktNum"]).is_equal_to(0)
        self.assert_that(stats3["recvBufPktNum"]).is_equal_to(0)

    def stop_process(self):
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.client_channel2.knet_channel_stop_process()

    def teardown_method(self):
        self.stop_process()
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
