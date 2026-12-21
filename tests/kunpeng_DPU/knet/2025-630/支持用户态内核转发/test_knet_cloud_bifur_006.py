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


class TestKnetCloudBifur006(BaseTestCase):
    """
    description:knet多核场景，iperf多流，内核态和用户态启动iperf3，打流正常
    test_case_name: knet多核场景，iperf多流，内核态和用户态启动iperf3，打流正常
    test_case_number: knet_cloud_bifur_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为4，bifur_enable为2
        S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口2 --bind ip
        S3.server端不加劫持启动iperf3：taskset -c 0-31 env iperf3 -s -4 -p 端口1 --bind ip
        S4.client端内核态和用户态同时打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 30，client端用户态打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口2 -b 0 -l 4096 -P 30
        S5.中断内核态iperf服务端进程，只保留用户态进程
        S6.再次启动内核态进程，打流
        S7.中断用户态iperf服务端进程，只保留内核态进程
        S8.再次启动用户态iperf
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.用户态和内核态均可正常打流无断流
        E5.内核态iperf进程断开，打流断开，用户态进程打流正常
        E6.内核态进程和用户态进程正常打流无断流
        E7.用户态iperf进程断开，打流断开，内核态进程不断开，流量为0
        E8.内核流量正常拉起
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

    def test_knet_cloud_bifur_006(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为4，kernel_fdir为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-4"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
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

        self.info("S4.client端内核态和用户态同时打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口1 -b 0 -l 4096 -P 30，client端用户态打流：taskset -c 0-31 iperf3 -c ip -t  0 -p 端口2 -b 0 -l 4096 -P 30")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)
        self.client_channel2.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=2)

        self.info("E4.用户态和内核态均可正常打流无断流")
        perf1 = self.get_perfromance(self.client_channel)
        perf2 = self.get_perfromance(self.client_channel2)
        self.assert_that(perf1).is_greater_than(0)
        self.assert_that(perf2).is_greater_than(0)

        self.info("S5.中断内核态iperf服务端进程，只保留用户态进程")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(2)

        self.info("E5.内核态iperf进程断开，打流断开，用户态进程打流正常")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)
        perf1 = self.get_perfromance(self.client_channel)
        self.assert_that(perf1).is_greater_than(0)

        self.info("S6.再次启动内核态进程，打流")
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

        self.info("S7.中断用户态iperf服务端进程，只保留内核态进程")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)
        self.client_channel2.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=2)
        time.sleep(2)
        self.server_channel.knet_channel_stop_process()

        self.info("E7.用户态iperf进程断开，打流断开，内核态进程不断开，流量为0")
        ret = self.client_channel.knet_recv_output(wait_time=15)
        self.assert_that(ret).contains("the server has terminated")

        self.client_channel2.knet_recv_output(wait_time=3)
        ret = self.client_channel2.knet_recv_output(wait_time=10)
        perf = self.client_channel2.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_equal_to(0)

        self.info("S8.再次启动用户态iperf")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)
        self.assert_that(ret).is_not_equal_to("")

        self.info("E8.内核流量正常拉起")
        self.client_channel2.knet_start_iperf3_benchmark(self.ip, self.port + 1, run_time=10, pktlen=4096, processes=2)
        time.sleep(2)
        perf = self.get_perfromance(self.client_channel2)
        self.assert_that(perf).is_greater_than(0)

    def get_perfromance(self, channel: KnetChannel):
        ret = channel.knet_recv_output(wait_time=15)
        perf = channel.get_iperf3_performance(ret, 2)

        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
