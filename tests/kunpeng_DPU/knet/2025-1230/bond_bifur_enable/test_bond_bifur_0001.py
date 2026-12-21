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


class TestBondBifur0001(BaseTestCase):
    """
    description:bond卸载，加knet启动iperf，性能不劣化
    test_case_name: bond卸载，加knet启动iperf，性能不劣化
    test_case_number: bond_bifur_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，开启tso,lro,checksum等功能，使能流分叉功能，模板三，knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口
    steps:
        S1.启动内核iperf，8并发4096,64k包长打流，有预期结果E1
        S2.knet劫持启动iperf，8并发4096,64k包长打流，有预期结果E2
    results:
        E1.获取到内核4096，64k包长下性能
        E2.获取到劫持下4096，64k包长下性能，且高于内核性能
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 15
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，开启tso,lro,checksum等功能，使能流分叉功能，模板三，knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)


        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamax + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamax + 15}"

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip
        self.port = 11111

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 8
        self.knet_comm_conf["dpdk"]["queue_num"] = 8
        self.knet_comm_conf["dpdk"]["core_list_global"] = f"{self.server_numamin + 16}-{self.server_numamin + 23}"
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_bond_bifur_0001(self):
        self.info("S1.启动内核iperf，8并发4096,64k包长打流，有预期结果E1")
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, hijack=False, task_set=self.server_taskset)
        self.assert_that(ret).is_not_equal_to("")

        self.info("E1.获取到内核4096，64k包长下性能")
        os_perf_4096 = self.iperf_benchmark(4096, 1)
        os_perf_64k = self.iperf_benchmark(65536, 1)

        self.info("S2.knet劫持启动iperf，8并发4096,64k包长打流，有预期结果E2")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)
        ret = self.server_channel.knet_start_iperf3_server(self.bond_server_ip, self.port, hijack=True, task_set=self.server_taskset)
        self.assert_that(ret).is_not_equal_to("")

        self.info("E2.获取到劫持下4096，64k包长下性能，且高于内核性能")
        knet_perf_4096 = self.iperf_benchmark(4096, 1)
        knet_perf_64k = self.iperf_benchmark(65536, 1)

        self.assert_that(knet_perf_4096).is_greater_than(os_perf_4096)
        self.assert_that(knet_perf_64k).is_greater_than(os_perf_64k)

    def iperf_benchmark(self, pktlen, p):
        cmd = f"taskset -c {self.client_taskset} iperf3 -c {self.bond_server_ip} -p {self.port} -t 15 -b 0 -l {pktlen} -P {p}"
        self.client_channel.knet_send_cmd(cmd)
        ret = self.client_channel.knet_recv_output(wait_time=20)
        perf = self.client_channel.get_iperf3_performance(ret, p)
        self.assert_that(perf).is_greater_than(0)

        self.client_channel.knet_channel_stop_process()

        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

