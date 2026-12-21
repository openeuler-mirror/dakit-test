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


class TestKnetBond001(BaseTestCase):
    """
    description:查看knet配置文件中，bond开关默认关闭，其余配置正常，客户端打流成功
    test_case_name: 查看knet配置文件中，bond开关默认关闭，其余配置正常，客户端打流成功
    test_case_number: knet_bond_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
        P3.knet配置好用户态bond
    steps:
        S1.服务端配置文件中bond_mode为4，bdf_nums，mac配置正确pf1，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S2.客户端iperf打流
    results:
        E1.iperf启动成功
        E2.打流成功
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
        self.info("P3.knet配置好用户态bond")
        self.server, self.server2, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server2)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_bond_001(self):
        self.info("S1.服务端配置文件中bond_mode为4，bdf_nums，mac配置正确pf1，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        knet_conf = self.server_channel.knet_get_env_config()
        self.assert_that(knet_conf["interface"]["user_bond_enable"]).is_equal_to(1)
        self.assert_that(knet_conf["interface"]["user_bond_mode"]).is_equal_to(4)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E1.iperf启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.客户端iperf打流")
        ret = self.client_channel.arping(self.ip, self.client_channel.int_info.logic)
        self.assert_that(ret).is_equal_to(0)

        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=1)
        time.sleep(15)

        self.info("E2.打流成功")
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
