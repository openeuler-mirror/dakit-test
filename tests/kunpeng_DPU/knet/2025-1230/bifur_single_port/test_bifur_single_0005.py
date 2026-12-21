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
import re
from conftest import BifurSinglePort


class TestBifurSingle0005(BaseTestCase):
    """
    description:去使能流分叉功能
    test_case_name: 去使能流分叉功能
    test_case_number: bifur_single_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口
    steps:
        S1.劫持启动redis服务端，再启动内核服务端，分别对两个服务端打流，有预期结果E1
        S2.去使能流分叉功能，再次打流，有预期结果E2
    results:
        E1.打流成功
        E2.劫持的redis没有流量，内核的有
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

        # 去使能前需要保证free -h剩余100g以上内存
        for i in range(4):
            self.server_channel.knet_send_cmd(f"echo 32 > /sys/devices/system/node/node{i}/hugepages/hugepages-524288kB/nr_hugepages")
            self.server_channel.knet_recv_output()
        self.server_channel.knet_send_cmd("free -h | grep Mem | awk '{print $4}'")
        buff = self.server_channel.knet_recv_output(pure_output=True)
        mem = int(re.search("(\d+)", buff).group(1))
        self.assert_that(mem).is_greater_than(100)

    def test_bifur_single_0005(self):
        self.info("S1.劫持启动redis服务端，再启动内核服务端，分别对两个服务端打流，有预期结果E1")
        # 分别启动内核用户态redis
        buff = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(buff).is_not_equal_to("")

        buff = self.server_channel2.knet_start_redis_server(self.redis_ip, hijack=False, redis_port=self.redis_port+1)
        self.assert_that(buff).is_not_equal_to("")

        self.info("E1.打流成功")
        perf = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port, self.taskset)
        self.assert_that(perf).is_not_empty()
        perf = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port + 1, self.taskset)
        self.assert_that(perf).is_not_empty()

        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        self.info("S2.去使能流分叉功能，再次打流，有预期结果E2")
        self.server_channel.knet_send_cmd("hinicadm3 traffic_bifur -i hinic0 -e 0")
        buff = self.server_channel.knet_recv_output(wait_time=20)
        self.assert_that(buff).contains("Cmd success")
        time.sleep(3)
        # 再次启动用户态失败
        buff = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(buff).is_equal_to("")

        buff = self.server_channel2.knet_start_redis_server(self.redis_ip, hijack=False, redis_port=self.redis_port+1)
        self.assert_that(buff).is_not_equal_to("")

        self.info("E2.劫持的redis没有流量，内核的有")
        ret = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port + 1, self.taskset)
        self.assert_that(ret).is_not_none()

        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        # 额外测试: 再次使能流分叉,再次启动用户态redis,打流能通
        self.server_channel.knet_send_cmd("hinicadm3 traffic_bifur -i hinic0 -e 1")
        time.sleep(60)
        buff = self.server_channel.knet_recv_output(wait_time=60)
        self.assert_that(buff).contains("Cmd success")

        buff = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(buff).is_not_equal_to("")

        ret = BifurSinglePort.redis_benchmark(self.client_channel, self.redis_ip, self.redis_port, self.taskset)
        self.assert_that(ret).is_not_none()

        self.server_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        # 还原之前的大页
        for i in range(4):
            self.server_channel.knet_send_cmd(f"echo 64 > /sys/devices/system/node/node{i}/hugepages/hugepages-524288kB/nr_hugepages")

        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()

