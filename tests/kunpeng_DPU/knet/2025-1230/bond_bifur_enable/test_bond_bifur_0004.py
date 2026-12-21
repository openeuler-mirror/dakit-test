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
import re
import time


class TestBondBifur0004(BaseTestCase):
    """
    description:bond卸载，流量分叉叠加内核Iperf转发测试
    test_case_name: bond卸载，流量分叉叠加内核Iperf转发测试
    test_case_number: bond_bifur_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，使能流分叉功能，模板三，开启tso,lro,checksum等功能，使能流分叉功能，模板三
    steps:
        S1.劫持启动redis，再启动一个内核redis进程，有预期结果E1
        S2.客户端对内核Redis打流set/get操作，有预期结果E2
        S3.客户端对劫持redis打流get/set操作，有预期结果E3
    results:
        E1.两个进程均启动成功
        E2.打流成功
        E3.打流成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 15
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，使能流分叉功能，模板三，开启tso,lro,checksum等功能，使能流分叉功能，模板三")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamax + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamax + 15}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 8
        self.knet_comm_conf["dpdk"]["queue_num"] = 8
        self.knet_comm_conf["dpdk"]["core_list_global"] = f"{self.server_numamin + 16}-{self.server_numamin + 23}"
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_bond_bifur_0004(self):
        self.info("S1.劫持启动redis，再启动一个内核redis进程，有预期结果E1")
        ret1 = self.server_channel.knet_start_redis_server(self.bond_server_ip, hijack=False, task_set=self.server_taskset, redis_port=self.port)
        self.server_channel2.knet_send_cmd("ps -ef | grep redis")
        self.server_channel2.knet_recv_output()
        ret2 = self.server_channel2.knet_start_redis_server(self.bond_server_ip, hijack=True, task_set=self.server_taskset, redis_port=self.port + 1)

        self.info("E1.两个进程均启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.客户端对内核Redis打流set/get操作，有预期结果E2")
        get_perf = self.redis_benchmark(self.port, "get")
        set_perf = self.redis_benchmark(self.port, "set")

        self.info("E2.打流成功")
        self.assert_that(get_perf).is_greater_than(0)
        self.assert_that(set_perf).is_greater_than(0)

        self.info("S3.客户端对劫持redis打流get/set操作，有预期结果E3")
        get_perf = self.redis_benchmark(self.port + 1, "get")
        set_perf = self.redis_benchmark(self.port + 1, "set")

        self.info("E3.打流成功")
        self.assert_that(get_perf).is_greater_than(0)
        self.assert_that(set_perf).is_greater_than(0)

    def redis_benchmark(self, port, run_type):
        self.client_channel.knet_start_redis_benchmark(self.bond_server_ip, t=run_type, redis_port=port)
        ret = self.client_channel.knet_recv_output(wait_time=15)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)

        self.client_channel.knet_channel_stop_process()

        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel2.knet_channel_close()
