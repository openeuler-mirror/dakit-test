# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel, knet_default_config_list
import copy


class TestKnetCfg003(BaseTestCase):
    """
    description:配置k-net的配置文件参数为最大值
    test_case_name: 配置k-net的配置文件参数为最大值
    test_case_number: k-net_cfg_003
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.配置所有k-net的配置为最大值
        S2.启动redis，查看日志
    results:
        E1.可配置成功
        E2.启动后日志没有报out of range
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
        self.server_channel2 = KnetChannel(self.server)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.redis_conf = self.server_channel.redis_conf
        self.knet_log_path = self.server_channel.knet_log_path

    def test_knet_cfg_003(self):
        self.info("S1.配置所有k-net的配置为最大值")
        for config in knet_default_config_list:
            key1 = config[0]
            if key1 == "version":
                continue
            key2 = config[1]
            value_type = config[2]
            max_value = config[5]

            if value_type != int:
                continue
            self.server_channel.knet_print(f"当前配置项: {key2}")

            # 配置所有int类型的配置为最大值
            cur_knet_conf = copy.deepcopy(self.knet_comm_conf)
            cur_knet_conf[key1][key2] = max_value

            if key2 == "def_sendbuf" or key2 == "def_recvbuf":
                cur_knet_conf[key1]["max_sendbuf"] = max_value
                cur_knet_conf[key1]["max_recvbuf"] = max_value

            self.info("E1.可配置成功")
            self.server_channel.knet_send_cmd(f"echo 0 > {self.server_channel.knet_log_path}")
            ret = self.server_channel.knet_set_config(cur_knet_conf)
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.启动redis，查看日志")
            ret = self.server_channel.knet_start_redis_server(self.redis_ip, wait_time=3)

            self.info("E2.启动后日志没有报out of range")
            self.server_channel2.knet_send_cmd(f"tail -n 20 {self.knet_log_path}")
            ret = self.server_channel2.knet_recv_output()
            self.assert_that(ret).does_not_contain("out of")

            self.server_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
