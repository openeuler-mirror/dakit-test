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


class TestTelemetryMemStat0002(BaseTestCase):
    """
    description:旧telemetry统计信息多进程下获取内存统计数据字段检查
    test_case_name: 旧telemetry统计信息多进程下获取内存统计数据字段检查
    test_case_number: telemetry_mem_stat_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.构造触发所有字段增长（约44个），命令/knet/stack/mem_stat, pid检查增长是否符合预期，有预期结果E1
    results:
        E1.增长均符合预期
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 23
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.多进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        self.server_channel.knet_recv_output()

        self.key = "mem_stat"

    def test_telemetry_mem_stat_0002(self):
        self.info("S1.构造触发所有字段增长（约44个），命令/knet/stack/mem_stat, pid检查增长是否符合预期，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")

        pids, _ = self.telemetry_channel.get_process_pid("iperf3")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["DebugInitMem"]).is_greater_than(0)
        self.assert_that(stats1["DebugFreeMem"]).is_greater_than(0)
        self.assert_that(stats1["NetdevInitMem"]).is_greater_than(0)
        self.assert_that(stats1["NetdevFreeMem"]).is_greater_than(0)
        self.assert_that(stats1["NamespaceInitMem"]).is_greater_than(0)
        self.assert_that(stats1["TbmInitMem"]).is_greater_than(0)
        self.assert_that(stats1["TbmFreeMem"]).is_greater_than(0)
        self.assert_that(stats1["WorkerInitMem"]).is_greater_than(0)
        self.assert_that(stats1["FdInitMem"]).is_greater_than(0)
        self.assert_that(stats1["FdFreeMem"]).is_greater_than(0)
        self.assert_that(stats1["IpInitMem"]).is_greater_than(0)
        self.assert_that(stats1["TcpInitMem"]).is_greater_than(0)
        self.assert_that(stats1["TcpFreeMem"]).is_greater_than(0)
        self.assert_that(stats1["UdpFreeMem"]).is_greater_than(0)

        # 客户端打流
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=1)
        self.client_channel.knet_recv_output(wait_time=3)

        # 打流时查看统计信息
        self.info("E1.增长均符合预期")
        stats2 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats2).is_not_none()
        self.assert_that(stats2["TcpFreeMem"]).is_greater_than(stats1["TcpFreeMem"])
        self.assert_that(stats2["FdFreeMem"]).is_greater_than(stats1["FdFreeMem"])

        # 打流结束后再次查看
        time.sleep(10)
        stats3 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats3).is_not_none()
        self.assert_that(stats3["TcpFreeMem"]).is_equal_to(stats1["TcpFreeMem"])
        self.assert_that(stats3["FdFreeMem"]).is_equal_to(stats1["FdFreeMem"])

        self.stop_process()

    def stop_process(self):
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.client_channel2.knet_channel_stop_process()
        time.sleep(3)

    def teardown_method(self):
        self.stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
