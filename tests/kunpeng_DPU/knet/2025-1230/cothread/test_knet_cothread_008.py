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
import os


class TestKnetCothread008(BaseTestCase):
    """
    description:knet单核场景，开启cothread，telemetry使能正常
    test_case_name: knet单核场景，开启cothread，telemetry使能正常
    test_case_number: knet_cothread_008
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，cothread为1
        S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 1
        S3.服务端打开telemetry工具：dpdk-telemetry.py -f knet -i 1，/ethdev/stats,0
        S4.客户端启动共线程demo打流：tperf_os -l <local_ip> -c <remote_ip> -p <remote_port> -n 1 -N 1 -m 4096 -t write -d 15 -i
    results:
        E1.配置成功
        E2.启动成功
        E3.telemetry工具开启成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.tperf_knetco = os.path.join(self.server_channel.remote_items_path, "tperf_knetco")
        self.tperf_os = os.path.join(self.server_channel.remote_items_path, "tperf_os")

        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

    def test_knet_cothread_008(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，cothread为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 1")
        cmd = f"taskset -c 8-15 {self.tperf_knetco} -s -l {self.ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, "Listening on")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.服务端打开telemetry工具：dpdk-telemetry.py -f knet -i 1，/ethdev/stats,0")
        ret = self.server_channel2.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端启动共线程demo打流：tperf_os -l <local_ip> -c <remote_ip> -p <remote_port> -n 1 -N 1 -m 4096 -t write -d 15 -i")
        self.client_channel.knet_send_cmd(f"{self.tperf_os} -l {self.client_channel.int_info.ip} -c {self.ip} -p {self.port} -n 2 -N 2 -m 4096 -t write -d 15 -i")

        self.info("E3.打流正常，有流量进入队列")
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_tperf_performance(ret)
        self.assert_that(perf).is_greater_than(0)

        json_data = self.server_channel2.knet_telemetry_get_item("/ethdev/stats", "0")
        q_ipackets = json_data["q_ipackets"]
        first = True
        for packet in q_ipackets:
            if first == 0:
                # 只有第一个队列有流量
                self.assert_that(packet).is_greater_than(1000)
                first = False
                continue
            self.assert_that(packet).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
