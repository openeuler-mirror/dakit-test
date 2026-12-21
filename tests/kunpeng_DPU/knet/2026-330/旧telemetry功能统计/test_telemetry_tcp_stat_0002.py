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


class TestTelemetryTcpStat0002(BaseTestCase):
    """
    description:旧telemetry统计信息多进程下获取tcp统计数据字段检查
    test_case_name: 旧telemetry统计信息多进程下获取tcp统计数据字段检查
    test_case_number: telemetry_tcp_stat_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.构造触发所有字段增长（约78个），命令/knet/stack/tcp_stat, pid检查增长是否符合预期，有预期结果E1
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

        self.key = "tcp_stat"

    def test_telemetry_tcp_stat_0002(self):
        self.info("S1.构造触发所有字段增长（约78个），命令/knet/stack/tcp_stat, pid检查增长是否符合预期，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        self.server_channel.knet_recv_output()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -k -l {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        client_cmd = f"nc {self.ip} {self.port}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.client_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()

        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(1)
        self.assert_that(tcp_stats["TcpUserAccept"]).is_equal_to(1)

        self.info("E1.增长均符合预期")
        self.client_channel2.knet_send_cmd(client_cmd)
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).does_not_contain("Connection refused")

        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(2)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(2)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(2)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(4)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["TcpUserAccept"]).is_equal_to(2)

        self.stop_process()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -l -k {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        ret = self.server_channel.knet_recv_output()

        client_cmd = f"hping3 -S -p {self.port} -c 1 {self.ip}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.server_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()

        self.assert_that(tcp_stats["Closed"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(1)
        self.assert_that(tcp_stats["SynRecvConnDrops"]).is_equal_to(1)

        client_cmd = f"hping3 -S -p {self.port} -c 1 {self.ip}"
        self.client_channel.knet_send_cmd(client_cmd)
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).does_not_contain("failed")

        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Closed"]).is_equal_to(2)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(4)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["SynRecvConnDrops"]).is_equal_to(2)

        self.stop_process()

        client_cmd = f"nc -l -k {self.client_ip} {self.port}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.client_channel.knet_recv_output()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc {self.client_ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["ConnAttempt"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(1)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["TcpSndSyn"]).is_equal_to(1)

        self.stop_process()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -k -l {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        client_cmd = f"nc {self.ip} {self.port}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.server_channel.knet_recv_output()

        self.telemetry_channel.knet_send_cmd("ps -ef | grep nc")
        self.telemetry_channel.knet_recv_output()
        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(1)
        self.assert_that(tcp_stats["TcpUserAccept"]).is_equal_to(1)

        # 客户端发送字符串"123"
        self.client_channel.knet_send_cmd("123")
        self.server_channel.knet_recv_output()

        # 获取更新后的TCP统计信息
        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["DelayedAck"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(2)
        self.assert_that(tcp_stats["RcvBytes"]).is_equal_to(4)
        self.assert_that(tcp_stats["RcvBytesPassive"]).is_equal_to(4)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(3)
        self.assert_that(tcp_stats["RcvPkts"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["TcpRcvOutBytes"]).is_equal_to(4)

        # 客户端再次发送字符串"123"
        self.client_channel.knet_send_cmd("123")
        self.server_channel.knet_recv_output()

        # 获取更新后的TCP统计信息
        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["DelayedAck"]).is_equal_to(2)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(3)
        self.assert_that(tcp_stats["RcvBytes"]).is_equal_to(8)
        self.assert_that(tcp_stats["RcvBytesPassive"]).is_equal_to(8)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(4)
        self.assert_that(tcp_stats["RcvPkts"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(3)
        self.assert_that(tcp_stats["TcpRcvOutBytes"]).is_equal_to(8)

        # 服务端发送字符串"123"
        self.server_channel.knet_send_cmd("123")
        self.server_channel.knet_recv_output()

        # 获取最终TCP统计信息
        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["DelayedAck"]).is_equal_to(2)
        self.assert_that(tcp_stats["RcvAckBytes"]).is_equal_to(4)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(4)
        self.assert_that(tcp_stats["RcvBytes"]).is_equal_to(8)
        self.assert_that(tcp_stats["RcvBytesPassive"]).is_equal_to(8)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(5)
        self.assert_that(tcp_stats["RcvPkts"]).is_equal_to(2)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndBytes"]).is_equal_to(4)
        self.assert_that(tcp_stats["SndBytesPassive"]).is_equal_to(4)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndPkts"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(4)
        self.assert_that(tcp_stats["TcpRcvOutBytes"]).is_equal_to(8)

        self.stop_process()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -k -l {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        # 启动客户端hping3发送3条RST包
        client_cmd = f"hping3 -c 3 -R -p {self.port} {self.ip}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.client_channel.knet_recv_output()

        # 获取nc进程PID
        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]

        # 启动telemetry监控
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        # 获取更新后的TCP统计信息
        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(3)
        self.assert_that(tcp_stats["RcvInvalidRST"]).is_equal_to(3)
        self.assert_that(tcp_stats["DropCtlPkts"]).is_equal_to(3)

        self.stop_process()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -k -l {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        # 启动客户端nc连接
        client_cmd = f"nc {self.ip} {self.port}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.server_channel.knet_recv_output()

        # 获取nc进程PID
        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]

        # 启动telemetry监控
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        # 获取初始TCP统计信息
        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(2)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(1)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(1)
        self.assert_that(tcp_stats["TcpUserAccept"]).is_equal_to(1)

        # 客户端Ctrl+C断开连接
        self.client_channel.knet_channel_stop_process()
        time.sleep(2)

        # 获取断开后的TCP统计信息
        tcp_stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(tcp_stats).is_not_none()
        self.assert_that(tcp_stats["Accepts"]).is_equal_to(1)
        self.assert_that(tcp_stats["Closed"]).is_equal_to(1)
        self.assert_that(tcp_stats["Connects"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvAckBytes"]).is_equal_to(1)
        self.assert_that(tcp_stats["RcvAckPkts"]).is_equal_to(3)
        self.assert_that(tcp_stats["RcvTotal"]).is_equal_to(4)
        self.assert_that(tcp_stats["RcvFIN"]).is_equal_to(1)
        self.assert_that(tcp_stats["RTTUpdated"]).is_equal_to(2)
        self.assert_that(tcp_stats["SndCtl"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndAcks"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndTotal"]).is_equal_to(3)
        self.assert_that(tcp_stats["SndFIN"]).is_equal_to(1)
        self.assert_that(tcp_stats["TcpUserAccept"]).is_equal_to(1)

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
