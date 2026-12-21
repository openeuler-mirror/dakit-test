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


class TestKnetPrivate0002(BaseTestCase):
    """
    description:sp配置epoll_data异常，iperf服务启动失败，redis启动失败
    test_case_name: sp配置epoll_data异常，iperf服务启动失败，redis启动失败
    test_case_number: knet_private_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置epoll_data为小数/负数/错误字符串/18446744073709551616，有预期结果E1
        S2.接管后服务端启动redis，有预期结果E2
    results:
        E1.配置成功
        E2.redis启动失败，有对应错误日志
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip


    def test_knet_private_0002(self):
        bad_config = [1.1, -1, "abc", 18446744073709551616, "1.1"]
        for item in bad_config:
            self.server_channel.knet_send_cmd(f"echo 0 > {self.server_channel.knet_log_path}")
            self.info("S1.配置epoll_data为小数/负数/错误字符串/18446744073709551616，有预期结果E1")
            self.knet_comm_conf["proto_stack"]["epoll_data"] = item
            ret = self.server_channel.knet_set_config(self.knet_comm_conf)

            self.info("E1.配置成功")
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.接管后服务端启动redis，有预期结果E2")
            ret = self.server_channel.knet_start_redis_server(self.redis_ip)

            self.info("E2.redis启动失败，有对应错误日志")
            self.assert_that(ret).is_equal_to("")
            ret = self.server_channel2.knet_get_log_info(20)
            self.assert_that(ret).contains("ERR")
            self.assert_that(ret).contains("cJSON get value proto_stack:epoll_data failed")

            self.server_channel.knet_channel_stop_process()
            self.client_channel.knet_channel_stop_process()
            time.sleep(3)


    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
