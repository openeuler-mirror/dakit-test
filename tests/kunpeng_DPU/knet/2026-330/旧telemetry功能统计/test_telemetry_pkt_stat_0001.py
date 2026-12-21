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


class TestTelemetryPktStat0001(BaseTestCase):
    """
    description:旧telemetry统计信息单进程下获取包统计数据字段检查
    test_case_name: 旧telemetry统计信息单进程下获取包统计数据字段检查
    test_case_number: telemetry_pkt_stat_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.构造触发所有字段增长（约55个），命令/knet/stack/pkt_stat, pid检查增长是否符合预期，有预期结果E1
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

        self.key = "pkt_stat"

    def test_telemetry_pkt_stat_0001(self):
        self.info("S1.构造触发所有字段增长（约55个），命令/knet/stack/pkt_stat, pid检查增长是否符合预期，有预期结果E1")
        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -l -k {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(cmd)
        self.server_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        # 客户端发送一个arp报文
        cmd = f"arping -I {self.client_channel.int_info.logic} -c 1 {self.ip}"
        self.client_channel.knet_send_cmd(cmd)
        self.client_channel.knet_recv_output()

        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["EthInPkts"]).is_equal_to(1)
        self.assert_that(stats1["ArpDeliverPkts"]).is_equal_to(1)
        self.assert_that(stats1["UptoCtrlPlanePkts"]).is_equal_to(1)

        # 再发送一个arp报文
        cmd = f"arping -I {self.client_channel.int_info.logic} -c 1 {self.ip}"
        self.client_channel.knet_send_cmd(cmd)
        self.client_channel.knet_recv_output()

        self.info("E1.增长均符合预期")
        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["EthInPkts"]).is_equal_to(2)
        self.assert_that(stats1["ArpDeliverPkts"]).is_equal_to(2)
        self.assert_that(stats1["UptoCtrlPlanePkts"]).is_equal_to(2)

        self.stop_process()

        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -l -k {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(cmd)
        self.server_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        # 客户端nc链接
        self.client_channel.knet_send_cmd(f"nc {self.ip} {self.port}")
        self.client_channel.knet_recv_output()

        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["NetInPkts"]).is_equal_to(2)
        self.assert_that(stats1["NonFragDelverPkts"]).is_equal_to(2)
        self.assert_that(stats1["NetOutPkts"]).is_equal_to(1)
        self.assert_that(stats1["EthOutPkts"]).is_equal_to(1)
        self.assert_that(stats1["TcpInPkts"]).is_equal_to(2)
        self.assert_that(stats1["SndBufInPkts"]).is_equal_to(0)
        self.assert_that(stats1["SndBufOutPkts"]).is_equal_to(0)
        self.assert_that(stats1["RcvBufInPkts"]).is_equal_to(0)
        self.assert_that(stats1["RcvBufOutPkts"]).is_equal_to(0)

        # 客户端发送"123"
        self.client_channel.knet_send_cmd("123")
        self.client_channel.knet_recv_output()

        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["NetInPkts"]).is_equal_to(3)
        self.assert_that(stats1["NonFragDelverPkts"]).is_equal_to(3)
        self.assert_that(stats1["NetOutPkts"]).is_equal_to(2)
        self.assert_that(stats1["EthOutPkts"]).is_equal_to(2)
        self.assert_that(stats1["TcpInPkts"]).is_equal_to(3)
        self.assert_that(stats1["SndBufInPkts"]).is_equal_to(0)
        self.assert_that(stats1["SndBufOutPkts"]).is_equal_to(0)
        self.assert_that(stats1["RcvBufInPkts"]).is_equal_to(1)
        self.assert_that(stats1["RcvBufOutPkts"]).is_equal_to(1)

        # 服务端发送"321"
        self.server_channel.knet_send_cmd("123")
        self.server_channel.knet_recv_output()

        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["NetInPkts"]).is_equal_to(4)
        self.assert_that(stats1["NonFragDelverPkts"]).is_equal_to(4)
        self.assert_that(stats1["NetOutPkts"]).is_equal_to(3)
        self.assert_that(stats1["EthOutPkts"]).is_equal_to(3)
        self.assert_that(stats1["TcpInPkts"]).is_equal_to(4)
        self.assert_that(stats1["SndBufInPkts"]).is_equal_to(2)
        self.assert_that(stats1["SndBufOutPkts"]).is_equal_to(1)
        self.assert_that(stats1["RcvBufInPkts"]).is_equal_to(1)
        self.assert_that(stats1["RcvBufOutPkts"]).is_equal_to(1)

        self.stop_process()

        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")

        pids, _ = self.telemetry_channel.get_process_pid("iperf3")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        # 打udp报文64包长10个包
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_bytes=640, pktlen=64, processes=1, udp=True)
        self.client_channel.knet_recv_output(wait_time=3)
        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["UdpInPkts"]).is_equal_to(11)
        self.assert_that(stats1["UdpOutPkts"]).is_equal_to(1)

        # 再次打流，这次加-R反向打
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_bytes=640, pktlen=64, processes=1, udp=True, reverse=True)
        self.client_channel.knet_recv_output(wait_time=3)
        stats1 = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats1).is_not_none()
        self.assert_that(stats1["UdpInPkts"]).is_equal_to(12)
        self.assert_that(stats1["UdpOutPkts"]).is_equal_to(12)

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
