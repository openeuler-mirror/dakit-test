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
import time


class TestKnetCothread009(BaseTestCase):
    """
    description:knet多核场景，开启cothread，开启内核转发，业务启动成功，打流成功
    test_case_name: knet多核场景，开启cothread，开启内核转发，业务启动成功，打流成功
    test_case_number: knet_cothread_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为4，bifur_enable为1，cothread为1
        S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 1
        S3.服务端启动内核态iperf： iperf3 -s -4 -p 端口2 --bind ip
        S4.客户端分别启动共线程demo和内核态iperf打流
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.用户态demo和内核态iperf打流正常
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
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.tperf_knetco = os.path.join(self.server_channel.remote_items_path, "tperf_knetco")
        self.tperf_os = os.path.join(self.server_channel.remote_items_path, "tperf_os")

        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

    def test_knet_cothread_009(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为4，bifur_enable为2，cothread为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.接管后启动共线程demo服务：tperf_knetco -s -l <ip> -p <port> -n 1")
        cmd = f"taskset -c 8-15 {self.tperf_knetco} -s -l {self.ip} -p {self.port} -n 4"
        ret = self.server_channel.knet_channel_start_process(cmd, "Listening on")

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.服务端启动内核态iperf： iperf 3-s -4 -p 端口2 --bind ip")
        ret = self.server_channel2.knet_start_iperf3_server(self.ip, self.port + 6, hijack=False)

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端分别启动共线程demo和内核态iperf打流")
        self.client_channel.knet_send_cmd(f"{self.tperf_os} -l {self.client_channel.int_info.ip} -c {self.ip} -p {self.port} -n 1 -N 1 -m 4096 -t write -d 15 -i")
        self.client_channel2.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port + 6} -t 15 -b 0 -l 4096 -P 4")

        time.sleep(20)
        ret1 = self.client_channel.knet_recv_output()
        ret2 = self.client_channel2.knet_recv_output()

        self.info("E4.用户态demo和内核态iperf打流正常")
        perf = self.client_channel.get_tperf_performance(ret1)
        self.assert_that(perf).is_greater_than(0)
        perf = self.client_channel.get_iperf3_performance(ret2, 2)
        self.assert_that(perf).is_greater_than(1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
