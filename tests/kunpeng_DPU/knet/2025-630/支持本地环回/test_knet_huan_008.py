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


class TestKnetHuan008(BaseTestCase):
    """
    description:knet单核场景，iperf多流，用户态启动iperf3，启动iperf时bind 0.0.0.0，ifconfig lo ，RX packets正常有新增包
    test_case_name: knet单核场景，iperf多流，用户态启动iperf3，启动iperf时bind 0.0.0.0，ifconfig lo ，RX packets正常有新增包
    test_case_number: knet_huan_008
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1
        S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind 0.0.0.0
        S3.server端打流：taskset -c 0-31 iperf3 -c 0.0.0.0 -t  0 -p 端口 -b 0 -l 4096 -P 2，服务端执行：ifconfig lo
        S4.server端打流：taskset -c 0-31 iperf3 -c tap口ip -t  0 -p 端口 -b 0 -l 4096 -P 2，服务端执行：ifconfig lo
    results:
        E1.配置成功
        E2.启动成功
        E3.打流失败，RX packets正常无新增包
        E4.打流成功，RX packets正常有新增包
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

        self.knet_comm_conf = self.server_channel.knet_comm_conf

    def test_knet_huan_008(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端加劫持启动iperf3：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind 0.0.0.0")
        ret = self.server_channel.knet_start_iperf3_server("0.0.0.0", self.port)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        stats0 = self.server_channel2.get_interface_packets_stats("lo")

        self.info("S3.server端打流：taskset -c 0-31 iperf3 -c 0.0.0.0 -t  0 -p 端口 -b 0 -l 4096 -P 2，服务端执行：ifconfig lo")
        self.server_channel2.knet_start_iperf3_benchmark("0.0.0.0", self.port, run_time=10, pktlen=4096, processes=2)
        time.sleep(15)

        self.info("E3.打流成功，RX packets正常有新增包")
        ret = self.server_channel2.knet_recv_output()
        perf = self.server_channel2.get_iperf3_performance(ret, 2)
        self.assert_that(perf).is_greater_than(0)
        stats1 = self.server_channel2.get_interface_packets_stats("lo")
        self.assert_that(stats1[0]).is_greater_than(stats0[0])

        self.info("S4.server端打流：taskset -c 0-31 iperf3 -c tap口ip -t  0 -p 端口 -b 0 -l 4096 -P 2，服务端执行：ifconfig lo")
        self.server_channel2.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=4096, processes=2)

        self.info("E4.打流成功，RX packets正常有新增包")
        ret = self.server_channel2.knet_recv_output()
        perf = self.server_channel2.get_iperf3_performance(ret, 2)
        self.assert_that(perf).is_greater_than(0)
        stats2 = self.server_channel2.get_interface_packets_stats("lo")
        self.assert_that(stats2[0]).is_greater_than(stats1[0])

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
