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
from conftest import get_dtoe_kern_conn_list


class TestKnetDtoe0006(BaseTestCase):
    """
    description:漏包测试2fd在卸载前就被关闭
    test_case_name: 漏包测试2fd在卸载前就被关闭
    test_case_number: knet_dtoe_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.修改tperf代码，在服务端accept连接后，在调用knet_start_chimney_general卸载fd前等待3秒，让这个时候客户端发送一些数据过来
    steps:
        S1.服务端tperf_dtoe -n 1 1并发启动，客户端启动正常tperf_os -i  -n 1 -d 30建链，在建完连后立刻退出，有预期结果E1
        S2.客户端再次启动正常tperf_os -n 1 -d 30建链打流，有预期结果E2
        S3.服务端tperf_dtoe -n 8 8并发启动，客户端启动正常tperf_os -i  -n 8 -d 30建链，在建完连后立刻退出，有预期结果E3
        S4.客户端再次启动正常tperf_os -n 8 -d 30建链打流，有预期结果E4
    results:
        E1.退出成功，服务端close掉1个打流的fd
        E2.启动成功,  打流正常
        E3.退出成功，服务端close掉8个打流的fd
        E4.启动成功,  打流正常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 14
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.修改tperf代码，在服务端accept连接后，在调用knet_start_chimney_general卸载fd前等待3秒，让这个时候客户端发送一些数据过来")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_knetdtoe = f"{self.server_channel.remote_items_path}tperf_knetdtoe"
        self.tperf_os = f"{self.server_channel.remote_items_path}tperf_os"
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        # 使用修改后的tperf
        self.tperf_knetdtoe_sleep3 = f"{self.server_channel.remote_items_path}tperf_dtoe_sleep3"

    def test_knet_dtoe_0006(self):
        self.info("S1.服务端tperf_dtoe -n 1 1并发启动，客户端启动正常tperf_os -i  -n 1 -d 30建链，在建完连后立刻退出，有预期结果E1")
        cmd = f"{self.tperf_knetdtoe_sleep3} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")
        self.assert_that(ret).is_not_equal_to("")

        self.client_channel.knet_send_cmd(f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 1 -d 30")
        time.sleep(1)
        conn_list = get_dtoe_kern_conn_list(self.server_channel2)
        self.assert_that(len(conn_list)).is_equal_to(1)
        self.client_channel.knet_channel_stop_process()
        time.sleep(1)

        self.info("E1.退出成功，服务端close掉1个打流的fd")
        conn_list = get_dtoe_kern_conn_list(self.server_channel2)
        self.assert_that(len(conn_list)).is_equal_to(0)

        self.info("S2.客户端再次启动正常tperf_os -n 1 -d 30建链打流，有预期结果E2")
        client_cmd = f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 1 -d 30"
        self.client_channel.knet_send_cmd(client_cmd)
        time.sleep(1)
        conn_list = get_dtoe_kern_conn_list(self.server_channel2)
        self.assert_that(len(conn_list)).is_equal_to(1)

        ret = self.client_channel.knet_recv_output(wait_time=35)
        self.info("E2.启动成功,  打流正常")
        perf = self.client_channel.get_tperf_performance(ret, 1)
        self.assert_that(perf).is_greater_than(0)

        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S3.服务端tperf_dtoe -n 8 8并发启动，客户端启动正常tperf_os -i  -n 8 -d 30建链，在建完连后立刻退出，有预期结果E3")
        cmd = f"{self.tperf_knetdtoe_sleep3} -s -l {self.server_ip} -p {self.port} -n 8"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")
        self.assert_that(ret).is_not_equal_to("")

        self.client_channel.knet_send_cmd(f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 8 -d 30")
        time.sleep(1)
        conn_list = get_dtoe_kern_conn_list(self.server_channel2)
        self.assert_that(len(conn_list)).is_equal_to(8)
        self.client_channel.knet_channel_stop_process()
        time.sleep(1)

        self.info("E3.退出成功，服务端close掉8个打流的fd")
        conn_list = get_dtoe_kern_conn_list(self.server_channel2)
        self.assert_that(len(conn_list)).is_equal_to(0)

        self.info("S4.客户端再次启动正常tperf_os -n 8 -d 30建链打流，有预期结果E4")
        client_cmd = f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 8 -d 30"
        self.client_channel.knet_send_cmd(client_cmd)
        time.sleep(1)
        conn_list = get_dtoe_kern_conn_list(self.server_channel2)
        self.assert_that(len(conn_list)).is_equal_to(8)

        ret = self.client_channel.knet_recv_output(wait_time=35)
        self.info("E4.启动成功,  打流正常")
        perf = self.client_channel.get_tperf_performance(ret, 8)
        self.assert_that(perf).is_greater_than(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
