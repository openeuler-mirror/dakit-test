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
import os


class TestKnetBond007(BaseTestCase):
    """
    description:knet配置文件中，开启lro和tso，客户端打流正常
    test_case_name: knet配置文件中，开启lro和tso，客户端打流正常
    test_case_number: knet_bond_007
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac，开启lro和tso和checksum
        S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.客户端iperf打流
        S4.断开iperf服务端进程，修改mac配置为pf2的mac
        S5.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S6.客户端iperf打流
    results:
        E1.配置成功
        E2.iperf启动成功
        E3.iperf打流成功，性能bond会超过单卡上限速率25G，无断流
        E4.配置成功
        E5.启动成功
        E6.iperf打流成功，性能bond会超过单卡上限速率25G，无断流
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.server2, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server2)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.client_channel.knet_set_temp_port(self.client_channel.int_info)

    def test_knet_bond_007(self):
        self.info("S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac，开启lro和tso和checksum")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 8
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-8"
        self.knet_comm_conf["dpdk"]["queue_num"] = 8
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.iperf启动成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, task_set="1-15", wait_time=10)

        self.info("E2.iperf启动成功")
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(10)
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()
        ret = self.client_channel.test_remote_tcp_port(self.ip, self.port)
        self.assert_that(ret).is_equal_to(0)

        self.info("S3.客户端iperf打流")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, task_set="1-15", run_time=10, pktlen=65535, processes=8)
        time.sleep(15)

        self.info("E3.iperf打流成功，性能bond会超过单卡上限速率25G，无断流")
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 8)
        self.assert_that(perf).is_greater_than(25)

        self.info("S4.断开iperf服务端进程，修改mac配置为pf2的mac")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)
        self.knet_comm_conf["interface"]["mac"] = self.server_channel2.int_info.mac
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E4.iperf启动成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S5.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, task_set="1-15", wait_time=10)

        self.info("E5.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        # 等待lacp协商
        time.sleep(90)
        self.client_channel.knet_send_cmd(f"arping -I {self.client_channel.int_info.logic} -c 1 {self.ip}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("Received 1 response(s)")

        self.info("S6.客户端iperf打流")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=8)
        time.sleep(15)

        self.info("E6.iperf打流成功，性能bond会超过单卡上限速率25G，无断流")
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 8)
        self.assert_that(perf).is_greater_than(25)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
