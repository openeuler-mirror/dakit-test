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


class TestKnetCfg001(BaseTestCase):
    """
    description:配置文件k-net默认参数配置校验
    test_case_name: 配置文件k-net默认参数配置校验
    test_case_number: k-net_cfg_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.查看默认配置文件中的参数
    results:
        E1.参数正确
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

        self.params = [
            "version", "common", "interface", "hw_offload", "proto_stack", "dpdk"
        ]

    def test_knet_cfg_001(self):
        self.server_channel.knet_open_rpm_uninstall()
        time.sleep(3)
        self.server_channel.knet_open_rpm_install()

        self.info("S1.查看默认配置文件中的参数")
        env_json = self.server_channel.knet_get_env_config()
        self.assert_that(env_json).is_not_none()

        default_json = self.server_channel.knet_get_default_config()

        # 判断两个json里的值都是否一致
        ret = self.compare_json(default_json, env_json)

        self.info("E1.参数正确")
        self.assert_that(ret).is_equal_to(True)

    def compare_json(self, json1: dict, json2: dict) -> bool:
        # 递归对比两个json数据是否一致
        if json1.keys() != json2.keys():
            self.server_channel.knet_print_failed(f"json数据不匹配:{json1}\n{json2}")
            return False

        for key in json1:
            val1 = json1[key]
            val2 = json2[key]
            
            if isinstance(val1, dict) and isinstance(val2, dict):
                if not self.compare_json(val1, val2):
                    return False
            elif isinstance(val1, list) and isinstance(val2, list):
                if len(val1) != len(val2):
                    return False
                for item1, item2 in zip(val1, val2):
                    if isinstance(item1, dict) and isinstance(item2, dict):
                        if not self.compare_json(item1, item2):
                            return False
                    elif item1 != item2:
                        self.server_channel.knet_print_failed(f"json数据不匹配:{json1}\n{json2}")
                        return False
            elif val1 != val2:
                self.server_channel.knet_print_failed(f"json数据不匹配:{json1}\n{json2}")
                return False

        return True

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.info("清理环境")
