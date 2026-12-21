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
from conftest import get_dtoe_kern_conn_list


class TestKnetDtoe0007(BaseTestCase):
    """
    description:漏包测试3fd卸载后立刻close
    test_case_name: 漏包测试3fd卸载后立刻close
    test_case_number: knet_dtoe_0007
    version: 1.0
    author: TestMate
    preconditions:
        P1.修改tperf代码，在服务端accept连接后，在阻塞调用knet_start_chimney_general卸载成功后，立刻close掉监听到的fd
    steps:
        S1.服务端tperf_dtoe -n 1 1并发启动，客户端启动正常tperf_os -i  -n 1 -d 30建链打流，有预期结果E1
        S2.服务端tperf_dtoe -n 8 8并发启动，客户端启动正常tperf_os -i  -n 8 -d 30建链打流，有预期结果E2
    results:
        E1.服务端close掉1个打流的fd，客户端收到rst不断重新建链
        E2.服务端close掉8个打流的fd，客户端收到rst不断重新建链
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 14
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.修改tperf代码，在服务端accept连接后，在阻塞调用knet_start_chimney_general卸载成功后，立刻close掉监听到的fd")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_knetdtoe = f"{self.server_channel.remote_items_path}tperf_knetdtoe"
        self.tperf_os = f"{self.server_channel.remote_items_path}tperf_os"
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        # 使用修改后的tperf
        self.tperf_knetdtoe_closefd = f"{self.server_channel.remote_items_path}tperf_dtoe_closefd"

    def test_knet_dtoe_0007(self):
        self.info("S1.服务端tperf_dtoe -n 1 1并发启动，客户端启动正常tperf_os -i  -n 1 -d 30建链打流，有预期结果E1")
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")
        self.assert_that(ret).is_not_equal_to("")

        client_cmd = f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 1 -d 15"
        self.client_channel.knet_send_cmd(client_cmd)
        time.sleep(3)

        self.info("E1.服务端close掉1个打流的fd，客户端收到rst不断重新建链")
        ret = self.server_channel.knet_recv_output(wait_time=15)
        close_count = re.findall("close fd (\d+) immediatly", ret)
        self.assert_that(len(close_count)).is_greater_than(10)

        self.info("S2.服务端tperf_dtoe -n 8 8并发启动，客户端启动正常tperf_os -i  -n 8 -d 30建链打流，有预期结果E2")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 8"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")
        self.assert_that(ret).is_not_equal_to("")

        client_cmd = f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 8 -d 30"
        self.client_channel.knet_send_cmd(client_cmd)
        time.sleep(5)

        self.info("E2.服务端close掉8个打流的fd，客户端收到rst不断重新建链")
        ret = self.server_channel.knet_recv_output(wait_time=15)
        close_count = re.findall("close fd (\d+) immediatly", ret)
        self.assert_that(len(close_count)).is_greater_than(80)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
