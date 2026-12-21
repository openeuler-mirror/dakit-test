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


class TestBondBifurPerf0015(BaseTestCase):
    """
    description:iperf信号断链检测
    test_case_name: iperf信号断链检测
    test_case_number: bond_bifur_perf_0015
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值
    steps:
        S1.参考验收文档里的命令，服务端劫持启动iperf（不同并发需要配置不同队列数）服务端，有预期结果E1
        S2.客户端打流，打流时服务端signal2,3,15信号退出，有预期结果E2
    results:
        E1.启动成功
        E2.对端检测到断链
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.server_knet_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.server_knet_conf)

        self.client_knet_conf = self.client_channel.knet_comm_conf
        self.client_channel.knet_set_config(self.client_knet_conf)

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip
        self.server_port = 11111

        self.signal = [2, 3, 15]

    def test_bond_bifur_perf_0015(self):
        server_cmd = f"taskset -c 5-15 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 --bind {self.bond_server_ip} -p 11111"
        client_cmd = f"taskset -c 16-25 iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l 4096 -P 1"

        for signal in self.signal:
            self.info("S1.参考验收文档里的命令，服务端劫持启动iperf（不同并发需要配置不同队列数）服务端，有预期结果E1")
            buff = self.server_channel.knet_channel_start_process(server_cmd, expect_output="Server listening")

            self.info("E1.启动成功")
            self.assert_that(buff).is_not_equal_to("")

            pid, _ = self.server_channel2.get_process_pid("iperf")
            self.assert_that(len(pid)).is_equal_to(1)
            time.sleep(1)
            self.client_channel.knet_send_cmd(client_cmd)
            time.sleep(3)

            self.info("S2.客户端打流，打流时服务端signal2,3,15信号退出，有预期结果E2")
            self.server_channel2.knet_send_cmd(f"kill -{signal} {pid[0]}")
            time.sleep(3)
            pid, _ = self.server_channel2.get_process_pid("iperf")
            self.assert_that(len(pid)).is_equal_to(0)

            self.info("E2.对端检测到断链")
            pid, _ = self.client_channel2.get_process_pid("iperf")
            self.assert_that(pid).is_empty()

            self.server_channel.knet_recv_output()
            self.client_channel.knet_recv_output()
            time.sleep(3)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()

