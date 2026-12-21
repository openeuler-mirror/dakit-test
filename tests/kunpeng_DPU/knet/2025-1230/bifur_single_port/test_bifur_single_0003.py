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
from time import sleep
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import time
from conftest import BifurSinglePort


class TestBifurSingle0003(BaseTestCase):
    """
    description:内核流量转发测试
    test_case_name: 内核流量转发测试
    test_case_number: bifur_single_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口
    steps:
        S1.劫持启动redis，再启动一个内核redis进程，有预期结果E1
        S2.客户端对内核Redis打流set/get操作，有预期结果E2
        S3.客户端对劫持redis打流get/set操作，有预期结果E3
    results:
        E1.两个进程均启动成功，无tap口
        E2.打流成功
        E3.打流成功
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
        self.client_channel2 = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.taskset = "1-31"


    def test_bifur_single_0003(self):
        self.info("S1.劫持启动redis，再启动一个内核redis进程，有预期结果E1")
        buff = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(buff).is_not_equal_to("")

        self.info("E1.两个进程均启动成功，无tap口")
        buff = self.server_channel2.knet_start_redis_server(self.redis_ip, hijack=False, redis_port=self.redis_port+1)
        self.assert_that(buff).is_not_equal_to("")

        self.info("S2.客户端对内核Redis打流set/get操作，有预期结果E2")
        ret = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port + 1, self.taskset)
        sleep(2)

        self.info("E2.打流成功")
        self.assert_that(ret).is_not_none()

        self.info("S3.客户端对劫持redis打流get/set操作，有预期结果E3")
        ret = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port, self.taskset)
        sleep(2)

        self.info("E3.打流成功")
        self.assert_that(ret).is_not_none()

        # 额外测试: 同时对内核和用户Knet打流
        self.client_channel.knet_start_redis_benchmark(self.redis_ip,
                                                       t="set",
                                                       c=1000,
                                                       n=1000000,
                                                       r=1000000,
                                                       task_set=self.taskset,
                                                       redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip,
                                                       t="get",
                                                       c=1000,
                                                       n=1000000,
                                                       r=1000000,
                                                       task_set=self.taskset,
                                                       redis_port=self.redis_port+1)
        time.sleep(30)
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)
        ret = self.client_channel2.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)


    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()

