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


class TestKnetHuan007(BaseTestCase):
    """
    description:knet单核场景，服务端knet配置文件bond配置开启，用户态启动iperf，内核态打流
    test_case_name: knet单核场景，服务端knet配置文件bond配置开启，用户态启动iperf，内核态打流
    test_case_number: knet_huan_007
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1
        S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.server端打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 2
        S4.打流过程中客户端中断打流
        S5.打流过程中服务端中断打流
    results:
        E1.配置成功
        E2.启动成功
        E3.打流成功，无断流
        E4.客户端中断成功，服务端正常
        E5.服务端客户端均中断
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
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001
        self.client_ip = self.client_channel.int_info.ip

        self.knet_comm_conf = self.server_channel.knet_comm_conf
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
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)


    def test_knet_huan_007(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server端打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口 -b 0 -l 65535 -P 1")
        self.server_channel2.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=1)
        time.sleep(15)

        self.info("E3.打流成功，无断流")
        ret = self.server_channel2.knet_recv_output()
        perf = self.server_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

        self.info("S4.打流过程中客户端中断打流")
        self.server_channel.knet_recv_output(wait_time=3)
        self.server_channel2.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=1)
        time.sleep(1)
        self.server_channel2.knet_channel_stop_process()
        ret = self.server_channel.knet_recv_output(wait_time=6)

        self.info("E4.客户端中断成功，服务端正常")
        self.assert_that(ret).contains("Server listening on")

        self.info("S5.打流过程中服务端信号2,3,15中断打流")
        self.server_channel.knet_recv_output(wait_time=3)
        self.server_channel2.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=1)
        time.sleep(1)
        self.server_channel.knet_channel_stop_process()
        ret = self.server_channel2.knet_recv_output(wait_time=6)

        self.info("E5.服务端客户端均中断")
        self.assert_that(ret).contains("the server has terminated")


    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_unbind_dpdk_port(self.server_channel2.int_info)

        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
