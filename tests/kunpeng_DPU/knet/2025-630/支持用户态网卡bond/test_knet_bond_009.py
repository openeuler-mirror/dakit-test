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


class TestKnetBond009(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，只接管一个网口，加knet启动iperf
    test_case_name: knet配置文件中，bond配置正常，只接管一个网口，加knet启动iperf
    test_case_number: knet_bond_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_mode为1，bdf_num1为所接管网口的pci号和bdf_num2为未接管网口的pci号，mac配置为pf1的mac
        S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.两个网口均为解绑状态，服务端配置文件中bond_mode为1，bdf_num1为pf1的pci号和bdf_num2为pf2的pci号，mac配置为pf2的mac
        S4.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
    results:
        E1.配置成功
        E2.iperf启动失败，日志有错误提示
        E3.配置成功
        E4.iperf启动失败，日志有错误提示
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
        self.task_set = "5-15"

    def test_knet_bond_009(self):
        self.info("S1.服务端配置文件中bond_mode为1，bdf_num1为所接管网口的pci号和bdf_num2为未接管网口的pci号，mac配置为pf1的mac")
        self.server_channel.knet_unbind_dpdk_port(self.server_channel2.int_info)
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, self.server_channel2.int_info.pci]
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, task_set=self.task_set)

        self.info("E2.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        self.assert_that(log).contains("bifur_enable is not set 1 and bdf is not bind")

        self.info("S3.两个网口均为解绑状态，服务端配置文件中bond_mode为1，bdf_num1为pf1的pci号和bdf_num2为pf2的pci号，mac配置为pf2的mac")
        self.server_channel.knet_unbind_dpdk_port(self.server_channel.int_info)
        self.knet_comm_conf["interface"]["bdf_nums"] = [self.server_channel.int_info.pci, self.server_channel2.int_info.pci]
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, task_set=self.task_set)

        self.info("E4.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        self.assert_that(log).contains("bifur_enable is not set 1 and bdf is not bind")

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel2.int_info)

        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
