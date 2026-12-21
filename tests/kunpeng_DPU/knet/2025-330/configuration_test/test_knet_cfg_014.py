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
import copy
import time


class TestKnetCfg014(BaseTestCase):
    """
    description:配置k-net的配置文件中ip，mac，interface_name 配置错误场景
    test_case_name: 配置k-net的配置文件中ip，mac，interface_name 配置错误场景
    test_case_number: k-net_cfg_014
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.配置ip为非网口实际ip（其余参数均正常）
        S2.保存并启动knet+redis
        S3.配置mac为非网口实际mac（其余参数均正常）
        S4.保存并启动knet+redis
        S5.配置interface_name为非网口实际绑定设备号（其余参数均正常）
        S6.保存并启动knet+redis
    results:
        E1.可配置成功
        E2.knet+redis启动报错
        E3.可配置成功
        E4.knet+redis启动报错
        E5.可配置成功
        E6.knet+redis启动报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.配置好相关用户态协议栈")
        self.info("P2.配置好redis服务，相关组网已搭建完成")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.knet_log_path = self.server_channel.knet_log_path

    def test_knet_cfg_014(self):
        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")
        time.sleep(2)
        self.server_channel.knet_send_cmd("systemctl restart rsyslog")

        self.info("S1.配置ip为非网口实际ip（其余参数均正常）")
        cur_conf = copy.deepcopy(self.knet_comm_conf)
        cur_conf["interface"]["ip"] = "192.167.255.255"

        self.info("E1.可配置成功")
        ret = self.server_channel.knet_set_config(cur_conf)
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.保存并启动knet+redis")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E2.knet+redis启动报错")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("ERR")

        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")

        self.info("S3.配置mac为非网口实际mac（其余参数均正常）")
        cur_conf = copy.deepcopy(self.knet_comm_conf)
        cur_conf["interface"]["mac"] = "FF:FF:FF:FF:FF:FF"

        self.info("E3.可配置成功")
        ret = self.server_channel.knet_set_config(cur_conf)
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.保存并启动knet+redis")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E4.knet+redis启动报错")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("ERR")
        self.assert_that(log).contains("do not match actual mac")

        self.server_channel.knet_send_cmd(f"echo 0 > {self.knet_log_path}")

        self.info("S5.配置interface_name为非网口实际绑定设备号（其余参数均正常）")
        cur_conf = copy.deepcopy(self.knet_comm_conf)
        cur_conf["interface"]["bdf_nums"] = ["FF88:FF:FF.0"]

        self.info("E5.可配置成功")
        ret = self.server_channel.knet_set_config(cur_conf)
        self.assert_that(ret).is_equal_to(0)

        self.info("S6.保存并启动knet+redis")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E6.knet+redis启动报错")
        self.assert_that(ret).is_equal_to("")
        log = self.server_channel.knet_get_log_info()
        self.assert_that(log).contains("ERR")
        self.assert_that(log).contains("Nic get device id failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
