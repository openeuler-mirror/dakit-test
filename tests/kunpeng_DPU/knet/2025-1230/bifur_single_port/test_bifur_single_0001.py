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
import re
import time
from conftest import BifurSinglePort


class TestBifurSingle0001(BaseTestCase):
    """
    description:单网卡流分叉，redis打流测试
    test_case_name: 单网卡流分叉，redis打流测试
    test_case_number: bifur_single_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口
    steps:
        S1.先获取redis内核性能1000并发，get/set操作，有预期结果E1
        S2.redis劫持启动，ip绑定配置项里的网口，有预期结果E2
        S3.测试劫持下性能，1000并发，get/set操作，有预期结果E3
    results:
        E1.获得内核get/set性能
        E2.劫持启动成功
        E3.劫持下性能比内核高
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
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.taskset = "1-31"

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_taskset = f"{numa_min}-{numa_max}"


    def test_bifur_single_0001(self):
        self.info("S1.先获取redis内核性能1000并发，get/set操作，有预期结果E1")
        buff = self.server_channel.knet_start_redis_server(self.redis_ip, hijack=False, task_set=self.server_taskset, redis_port=self.redis_port)
        self.assert_that(buff).is_not_equal_to("")

        self.info("E1.获得内核get/set性能")
        kerner_perf_list = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port, self.taskset)
        self.server_channel.knet_channel_stop_process()

        self.info("S2.redis劫持启动，ip绑定配置项里的网口，有预期结果E2")
        buff = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.server_taskset, redis_port=self.redis_port)
        self.assert_that(buff).is_not_equal_to("")

        self.info("E2.劫持启动成功")
        self.assert_that(buff).is_not_equal_to("")

        self.info("S3.测试劫持下性能，1000并发，get/set操作，有预期结果E3")
        knet_perf_list = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port, self.taskset)

        self.info("E3.劫持下性能比内核高")
        self.assert_that(kerner_perf_list[0]).is_less_than(knet_perf_list[0])
        self.assert_that(kerner_perf_list[1]).is_less_than(knet_perf_list[1])


    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

