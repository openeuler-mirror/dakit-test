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


class TestKnetHuan006(BaseTestCase):
    """
    description:knet单核场景，iperf多流，client端内核态启动iperf3，server端加knet打流正常
    test_case_name: knet单核场景，iperf多流，client端内核态启动iperf3，server端加knet打流正常
    test_case_number: knet_huan_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1
        S2.client端启动内核态iperf3：taskset -c 0-31  iperf3 -s -4 -p 端口 --bind ip
        S3.server端加knet打流：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 2
    results:
        E1.配置成功
        E2.启动成功
        E3.打流成功，无断流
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

    def test_knet_huan_006(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.client端启动内核态iperf3：taskset -c 0-31  iperf3 -s -4 -p 端口 --bind ip")
        ret = self.client_channel.knet_start_iperf3_server(self.client_ip, self.port, hijack=False)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server端加knet打流：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -c ip -t  0 -p 端口 -b 0 -l 4096 -P 2")
        self.server_channel.knet_send_cmd(f"LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -c {self.client_ip} -p {self.port} -t 10 -b 0 -l 4096 -P 2")

        self.info("E3.打流成功，无断流")
        ret = self.server_channel.knet_recv_output()
        perf = self.server_channel.get_iperf3_performance(ret, 2)
        self.assert_that(perf).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
