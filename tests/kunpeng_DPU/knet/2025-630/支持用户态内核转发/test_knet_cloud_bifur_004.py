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
from lib.dpu.get_env import env


class TestKnetCloudBifur004(BaseTestCase):
    """
    description:knet单核场景，服务端knet配置文件bond配置开启，客户端组bond，用户态和内核态均可以正常打流
    test_case_name: knet单核场景，服务端knet配置文件bond配置开启，客户端组bond，用户态和内核态均可以正常打流
    test_case_number: knet_cloud_bifur_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为1，bdf_num1和bdf_num2配置正确，mac配置为pf1的mac，bifur_enable为2
        S2.server端加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.server不加knet劫持启动iperf：taskset -c 0-31 iperf3 -s -4 -p 端口2 --bind ip
        S4.客户端同时对用户态和内核态iperf打流
        S5.中断用户态iperf服务端，保留内核态
        S6.再次启动用户态iperf服务端，客户端打流
    results:
        E1.配置成功
        E2.iperf启动成功
        E3.iperf启动成功
        E4.内核态和用户态同时打流正常，无断流
        E5.用户态iperf进程断开，打流断开，内核态进程不断开，流量为0
        E6.用户态iperf启动成功，客户端打流正常，无断流，内核态流量正常拉起
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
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

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cloud_bifur_004(self):
        self.info("S1.服务端配置文件中bond_enable为1，bdf_num1和bdf_num2配置正确，mac配置为pf1的mac，bifur_enable为2")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2
        # 配置用户态bond
        self.server_channel2.knet_get_self_int_info_by_pci(env.attr.get("server_pf1"))
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel2.int_info)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["user_bond_mode"] = 4
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, self.server_channel2.int_info.pci]

        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1

        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server不加knet劫持启动iperf：taskset -c 0-31 iperf3 -s -4 -p 端口2 --bind ip")
        ret = self.server_channel2.knet_start_iperf3_server(self.ip, self.port + 1, hijack=False)

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端同时对用户态和内核态iperf打流")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)
        self.client_channel2.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=2)

        self.info("E4.用户态和内核态均可正常打流无断流")
        perf1 = self.get_perfromance(self.client_channel)
        perf2 = self.get_perfromance(self.client_channel2)
        self.assert_that(perf1).is_greater_than(0)
        self.assert_that(perf2).is_greater_than(0)

        self.info("S5.中断用户态iperf服务端，保留内核态")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(2)

        self.info("E5.内核态iperf进程断开，打流断开，用户态进程打流正常")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)
        perf1 = self.get_perfromance(self.client_channel)
        self.assert_that(perf1).is_greater_than(0)

        self.info("S6.再次启动用户态iperf服务端，客户端打流")
        ret = self.server_channel2.knet_start_iperf3_server(self.ip, self.port + 1, hijack=False)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(2)
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)
        self.client_channel2.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=2)

        self.info("E6.内核态进程和用户态进程正常打流无断流")
        perf1 = self.get_perfromance(self.client_channel)
        perf2 = self.get_perfromance(self.client_channel2)
        self.assert_that(perf1).is_greater_than(0)
        self.assert_that(perf2).is_greater_than(0)

    def get_perfromance(self, channel: KnetChannel):
        ret = channel.knet_recv_output(wait_time=15)
        perf = channel.get_iperf3_performance(ret, 2)

        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_unbind_dpdk_port(self.server_channel2.int_info)

        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
