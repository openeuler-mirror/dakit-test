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


class TestKnetBond002(BaseTestCase):
    """
    description:knet配置文件中，bond_mode配置错误值，其余配置正常，iperf启动失败
    test_case_name: knet配置文件中，bond_mode配置错误值，其余配置正常，iperf启动失败
    test_case_number: knet_bond_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_mode为-1,3,5,3.9，bdf_nums，mac配置正确
        S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
        S3.删除bond_mode配置项，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip
    results:
        E1.配置成功
        E2.iperf启动失败，日志有错误提示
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

    def test_knet_bond_002(self):
        self.info("S1.服务端配置文件中bond_mode为-1,3,5,3.9，bdf_nums，mac配置正确")
        for err_param in [-1, 3, 5, 3.9]:
            self.knet_comm_conf["interface"]["user_bond_mode"] = err_param
            self.server_channel.knet_set_config(self.knet_comm_conf)

            self.info("S2.加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
            ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

            self.info("E1.iperf启动失败，日志有错误提示")
            self.assert_that(ret).is_equal_to("")
            log = self.server_channel2.knet_get_log_info()
            self.assert_that(log).contains("cJSON get value interface:user_bond_mode failed")

        self.info("S3.删除bond_mode配置项，加knet劫持启动iperf：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p 端口 --bind ip")
        self.knet_comm_conf["interface"]["user_bond_mode"] = 4
        self.knet_comm_conf["interface"].pop("user_bond_enable")
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E2.iperf启动失败，日志有错误提示")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel2.knet_get_log_info()
        self.assert_that(log).contains("cJSON get value interface:user_bond_enable failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
