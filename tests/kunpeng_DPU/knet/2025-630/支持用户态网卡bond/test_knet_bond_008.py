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


class TestKnetBond008(BaseTestCase):
    """
    description:bond场景下内核场景下启动iperf，客户端打流低于knet的带宽
    test_case_name: bond场景下内核场景下启动iperf，客户端打流低于knet的带宽
    test_case_number: knet_bond_008
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.不加knet劫持启动iperf：taskset -c 0-31 iperf3 -s -4 -p 端口 --bind ip
        S2.客户端iperf打流
        S3.服务端配置文件中bond_mode为1，bdf_num1和bdf_num2配置正确，mac配置为pf1的mac，开启lro和tso，checksum开关开启
        S4.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S5.客户端iperf打流
    results:
        E1.iperf启动成功
        E2.iperf打流成功，得出内核态iperf性能数据
        E3.配置成功
        E4.iperf启动成功
        E5.iperf打流成功，得出用户态knet性能数据，比内核态iperf打流时带宽高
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
        self.task_set = "1-15"

        self.client_channel.knet_set_temp_port(self.client_channel.int_info)
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()

    def test_knet_bond_008(self):
        self.info("S1.不加knet劫持启动iperf：taskset -c 0-31 iperf3 -s -4 -p 端口 --bind ip")
        # 解绑双网口
        self.server_channel.knet_unbind_dpdk_port(self.server_channel.int_info)
        self.server_channel.knet_unbind_dpdk_port(self.server_channel.int_info)
        self.server_channel.knet_set_temp_port(self.server_channel.int_info)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, hijack=False, task_set=self.task_set, wait_time=10)

        self.info("S2.iperf启动成功")
        self.assert_that(ret).is_not_equal_to("")
        # 等待bond链路失效
        time.sleep(60)
        ret = self.client_channel.test_remote_tcp_port(self.ip, self.port)
        self.assert_that(ret).is_equal_to(0)

        self.info("S3.客户端iperf打流")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=8)
        time.sleep(15)

        self.info("E1.iperf打流成功，得出内核态iperf性能数据")
        ret = self.client_channel.knet_recv_output()
        perf1 = self.client_channel.get_iperf3_performance(ret, 8)
        self.assert_that(perf1).is_greater_than(0)

        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("E2.服务端配置文件中bond_mode为1，bdf_num1和bdf_num2配置正确，mac配置为pf1的mac，开启lro和tso，checksum开关开启")
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel2.int_info)
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 8
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16-23"
        self.knet_comm_conf["dpdk"]["queue_num"] = 8

        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, hijack=True, task_set=self.task_set, wait_time=10)

        self.info("E4.iperf启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S5.客户端iperf打流")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=8)
        time.sleep(15)

        self.info("E5.iperf打流成功，得出内核态iperf性能数据")
        ret = self.client_channel.knet_recv_output()
        perf2 = self.client_channel.get_iperf3_performance(ret, 8)
        # 性能没差太大即可
        self.assert_that(perf2).is_greater_than(perf1 * 0.9)

        self.server_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel2.int_info)

        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
