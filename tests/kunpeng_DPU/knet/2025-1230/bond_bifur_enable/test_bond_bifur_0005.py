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


class TestBondBifur0005(BaseTestCase):
    """
    description:bond故障恢复测试
    test_case_name: bond故障恢复测试
    test_case_number: bond_bifur_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，开启tso,lro,checksum等功能，使能流分叉功能，模板三，knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口
    steps:
        S1.劫持启动redis，客户端打流16并发64k包长，有预期结果E1
        S2.服务端down掉bond其中一个网口，有预期结果E2
        S3.再恢复这个网口，有预期结果E3
    results:
        E1.流量高于单个网口上限
        E2.流量降低，低于单个网口上限
        E3.十几秒后，bond恢复，流量又高于单个网口上限
    tags:
        - pistar
    status: enable
    modify_records:
        注意交换机需要配:
        interface Eth-Trunk2
        set flow-stat interval 10
        mode lacp-dynamic
        lacp timeout fast
    ai_tag: 15
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，开启tso,lro,checksum等功能，使能流分叉功能，模板三，knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口")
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
        self.server_taskset = f"{self.server_numamin + 1}-{self.server_numamin + 15}"

        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 1}-{self.server_numamin + 15}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 10
        self.knet_comm_conf["dpdk"]["queue_num"] = 10
        self.knet_comm_conf["dpdk"]["core_list_global"] = f"{self.server_numamin + 16}-{self.server_numamin + 25}"
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel2.knet_send_cmd("ip a")
        self.server_channel2.knet_recv_output()
        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()

    def test_bond_bifur_0005(self):
        self.info("S1.劫持启动redis，客户端打流16并发64k包长，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, task_set=self.server_taskset)
        self.assert_that(ret).is_not_equal_to("")
        cmd = f"taskset -c {self.client_taskset} iperf3 -c {self.bond_server_ip} -p {self.port} -b 0 -t 60 -l 65536 -P 10 --cport 33355"
        self.client_channel.knet_send_cmd(cmd)

        self.info("E1.流量高于单个网口上限")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 16)
        # 高于单网口100G
        self.assert_that(perf).is_greater_than(100)

        self.info("S2.服务端down掉bond其中一个网口，有预期结果E2")
        self.server_channel2.knet_send_cmd(f"ip link set {self.server_channel.int_info.logic} down")

        self.info("E2.流量降低，低于单个网口上限")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 16)
        self.assert_that(perf).is_greater_than(0)
        self.assert_that(100).is_greater_than(perf)

        self.info("S3.再恢复这个网口，有预期结果E3")
        self.server_channel2.knet_send_cmd(f"ip link set {self.server_channel.int_info.logic} up")

        self.info("E3.十几秒后，bond恢复，流量又高于单个网口上限")
        # 先收一部分还没恢复的数据
        ret = self.client_channel.knet_recv_output(wait_time=15)

        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, 16)
        # 高于单网口100G
        self.assert_that(perf).is_greater_than(100)

        self.client_channel.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel2.knet_send_cmd(f"ip link set {self.server_channel.int_info.logic} up")
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel2.knet_channel_close()
