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
import time
from conftest import BifurSinglePort


class TestBifurSingle0004(BaseTestCase):
    """
    description:本地环回打流测试
    test_case_name: 本地环回打流测试
    test_case_number: bifur_single_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口
    steps:
        S1.劫持启动redis服务端，有预期结果E1
        S2.服务端环境下，对本地redis ip打流，有预期结果E2
    results:
        E1.启动成功，无tap口
        E2.打流成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.taskset = "1-31"

    def test_bifur_single_0004(self):
        self.info("S1.劫持启动redis服务端，有预期结果E1")
        buff = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功，无tap口")
        self.assert_that(buff).is_not_equal_to("")
        self.server_channel2.knet_send_cmd("ip a | grep tap0")
        buff = self.server_channel2.knet_recv_output(pure_output=True)
        self.assert_that(buff).is_equal_to("")

        self.info("S2.服务端环境下，对本地redis ip打流，有预期结果E2")
        ret = BifurSinglePort.redis_benchmark(self.server_channel2, self.redis_ip, self.redis_port, self.taskset)

        self.info("E2.打流成功")
        self.assert_that(ret).is_not_none()

        self.server_channel.knet_channel_stop_process()

        # 额外测试1:用户态绑定全0地址,本地打全0地址
        time.sleep(3)
        buff = self.server_channel.knet_start_redis_server("0.0.0.0", redis_port=self.redis_port)
        self.assert_that(buff).is_not_equal_to("")

        ret = BifurSinglePort.redis_benchmark(self.server_channel2, "0.0.0.0", self.redis_port, self.taskset)
        self.assert_that(ret).is_not_none()

        # 额外测试2:用户态绑定全0地址,对端打实际网口的地址
        ret = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port, self.taskset)
        self.assert_that(ret).is_not_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()

