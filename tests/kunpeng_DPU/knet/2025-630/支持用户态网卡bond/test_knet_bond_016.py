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


class TestKnetBond016(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，开启dpdk-telemetry功能有流量正常进入队列
    test_case_name: knet配置文件中，bond配置正常，开启dpdk-telemetry功能有流量正常进入队列
    test_case_number: knet_bond_016
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac
        S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.服务端打开telemetry工具：dpdk-telemetry.py -f knet -i 1，/ethdev/stats,0，客户端打流
    results:
        E1.配置成功
        E2.iperf启动成功
        E3.telemetry工具启动成功，打流时有流量正常进入队列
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

    def test_knet_bond_016(self):
        self.info("S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E2.iperf启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.服务端打开telemetry工具：dpdk-telemetry.py -f knet -i 1，/ethdev/stats,0，客户端打流")
        ret = self.server_channel2.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        self.client_channel.knet_start_iperf3_benchmark(self.ip, self.port, run_time=10, pktlen=65535, processes=1)
        time.sleep(15)

        self.info("E3.telemetry工具启动成功，打流时有流量正常进入队列")
        data = self.server_channel2.knet_telemetry_get_item("/ethdev/stats", "2")
        self.assert_that(data).is_not_none()
        self.assert_that(data["q_ipackets"][0]).is_greater_than(100)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
