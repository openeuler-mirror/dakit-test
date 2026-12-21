# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from lib.dpu.get_env import env
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re
import time


class TestBondBifur0006(BaseTestCase):
    """
    description:配置文件测试
    test_case_name: 配置文件测试
    test_case_number: bond_bifur_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.使能流分叉功能，模板三
    steps:
        S1.配置文件配置bifur_enable=1. user_bond_enable=1，劫持启动redis，有预期结果E1
        S2.配置文件配置bifur_enable=1. bdf_nums=["网口1"，"网口2”]，劫持启动redis，有预期结果E2
        S3.配置文件配置bifur_enable=1. bdf_nums=["网口1”]或["网口2”]，劫持启动redis，有预期结果E3
        S4.配置文件配置bifur_enable=1. bdf_nums=["其他非slave网口”]，劫持启动redis，有预期结果E4
    results:
        E1.启动失败，log报错
        E2.启动失败，log报错
        E3.启动成功
        E4.启动失败，log报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 15
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.使能流分叉功能，模板三")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamax + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamax + 15}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_bond_bifur_0006(self):
        self.info("S1.配置文件配置bifur_enable=1. user_bond_enable=1，劫持启动redis，有预期结果E1")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["bdf_nums"] = ["0000:01:00.1", "0000:01:00.0"]
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.启动失败，log报错")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, task_set=self.server_taskset)
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("bifur_enable enable, user_bond_enable cannot be enabled")

        self.info("S2.配置文件配置bifur_enable=1. bdf_nums=[\"网口1\"，\"网口2”]，劫持启动redis，有预期结果E2")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 0
        self.knet_comm_conf["interface"]["bdf_nums"] = ["0000:01:00.1", "0000:01:00.0"]
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E2.启动失败，log报错")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, task_set=self.server_taskset)
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("Bond is not enabled, bdf count should to be 1")

        self.info("S3.配置文件配置bifur_enable=1. bdf_nums=[\"网口1”]或[\"网口2”]，劫持启动redis，有预期结果E3")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 0
        self.knet_comm_conf["interface"]["bdf_nums"] = [f"{self.server_channel.int_info.pci}"]
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.启动成功")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, task_set=self.server_taskset)
        self.assert_that(ret).is_not_equal_to("")

        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S4.配置文件配置bifur_enable=1. bdf_nums=[\"其他非slave网口”]，劫持启动redis，有预期结果E4")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 0
        self.knet_comm_conf["interface"]["bdf_nums"] = ["0000:bd:00.0"]
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E4.启动失败，log报错")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, task_set=self.server_taskset)
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        if "Nic get device id failed" not in log and "bifur_enable enable but nic function not support" not in log:
            self.assert_that(1).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel2.knet_channel_close()
