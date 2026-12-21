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


class TestKnetCloudBifur005(BaseTestCase):
    """
    description:knet单核场景，iperf单流，关闭kernel_fdir，用户态iperf和内核态正常启动，内核态打流无流量
    test_case_name: knet单核场景，iperf单流，关闭kernel_fdir，用户态iperf和内核态正常启动，内核态打流无流量
    test_case_number: knet_cloud_bifur_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为2，bifur_enable为0
        S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.server端不加劫持启动iperf3：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip
        S4.client端对用户态iperf打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1
        S5.client端对内核态iperf打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.用户态可正常打流无断流
        E5.内核态无流量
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

    def test_knet_cloud_bifur_005(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为2，kernel_fdir为0")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server端不加劫持启动iperf3：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip")
        ret = self.server_channel2.knet_start_iperf3_server(self.ip, self.port + 1, hijack=False)

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(5)

        self.info("S4.client端对用户态iperf打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)

        self.info("E4.用户态可正常打流无断流")
        perf1 = self.get_perfromance(self.client_channel)
        self.assert_that(perf1).is_greater_than(0)

        self.info("S5.client端对内核态iperf打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 1")
        # 用nc检测能不能通
        ret = self.client_channel.test_remote_tcp_port(self.ip, self.port + 1)

        self.info("E5.内核态无流量")
        self.assert_that(ret).is_equal_to(-1)

    def get_perfromance(self, channel: KnetChannel):
        ret = channel.knet_recv_output(wait_time=15)
        perf = channel.get_iperf3_performance(ret, 2)

        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
