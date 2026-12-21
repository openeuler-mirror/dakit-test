# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
import copy
from resources.DPU.system_fuc.knet.knet_api import KnetChannel, knet_default_config_list


class TestKnetCfg004(BaseTestCase):
    """
    description:配置k-net的配置文件参数低于最小值
    test_case_name: 配置k-net的配置文件参数低于最小值
    test_case_number: k-net_cfg_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.配置所有k-net的配置低于最小值
        S2.保存并重启redis，查看服务情况
    results:
        E1.配置成功
        E2.启动失败，日志有报错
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
        self.redis_conf = self.server_channel.redis_conf
        self.knet_log_path = self.server_channel.knet_log_path

    def test_knet_cfg_004(self):
        self.info("S1.配置所有k-net的配置低于最小值")
        for config in knet_default_config_list:
            key1 = config[0]
            if key1 == "version":
                continue
            key2 = config[1]
            value_type = config[2]

            if value_type != int:
                continue
            self.server_channel.knet_print(f"当前配置项: {key2}")

            # 配置所有int类型的配置为最小值 - 1
            invalid_value = config[4] - 1
            cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
            cur_knet_conf[key1][key2] = invalid_value

            self.info("E1.配置成功")
            self.server_channel.knet_send_cmd(f"echo 0 > {self.server_channel.knet_log_path}")
            ret = self.server_channel.knet_set_config(cur_knet_conf)
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.保存并重启redis，查看服务情况")
            ret = self.server_channel.knet_start_redis_server(self.redis_ip, wait_time=3)
            self.assert_that(ret).is_equal_to("")

            self.info("E2.启动失败，日志有报错")
            self.server_channel.knet_send_cmd(f"tail -n 20 {self.knet_log_path}")
            ret = self.server_channel.knet_recv_output()
            self.assert_that(ret).contains("ERR")
            self.assert_that(ret).contains("out of")
            self.assert_that(ret).contains(f"cJSON get value {key1}:{key2} failed")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
