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
from conftest import get_dtoe_kern_conn_list, get_tperf_dtoe_rr


class TestKnetDtoe0012(BaseTestCase):
    """
    description:dtoe客户端rr时延测试
    test_case_name: dtoe客户端rr时延测试
    test_case_number: knet_dtoe_0012
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已安装好Knet包，网卡配置好ip
    steps:
        S1.服务端tperf_os -n 1 1并发启动，客户端启动tperf_dtoe -i  -n 1 -d 30 -m 128/64k rr模式进行1连接打流30秒，有预期结果E1
        S2.等待打流结束，查看服务端打印或相关资源信息，有预期结果E2
    results:
        E1.客户端打流正常
        E2.打流的1个fd被删除
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 14
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已安装好Knet包，网卡配置好ip")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_knetdtoe = f"{self.client_channel.remote_items_path}tperf_knetdtoe"
        self.tperf_os = f"{self.server_channel.remote_items_path}tperf_os"
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

    def test_knet_dtoe_0012(self):
        self.info("S1.服务端tperf_os -n 1 1并发启动，客户端启动tperf_dtoe -i  -n 1 -d 30 -m 128/64k rr模式进行1连接打流30秒，有预期结果E1")
        cmd = f"{self.tperf_os} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")
        self.assert_that(ret).is_not_equal_to("")

        perf_types = [
            ["rr", 128], ["rr", 64 * 1024]
        ]
        for perf_type, size in perf_types:
            client_cmd = f"{self.tperf_knetdtoe} -l {self.client_ip} -c {self.server_ip} -p {self.port} -n 1 -N 1 -m {size} -t {perf_type} -d 30"
            self.client_channel.knet_send_cmd(client_cmd)
            time.sleep(3)
            conn_list = get_dtoe_kern_conn_list(self.server_channel2)
            self.assert_that(len(conn_list)).is_equal_to(1)

            ret = self.client_channel.knet_recv_output(wait_time=35)
            self.info("E1.客户端打流正常")
            perf, _ = get_tperf_dtoe_rr(ret)
            self.assert_that(perf).is_between(0, 200)
            time.sleep(2)

            self.info("S2.等待打流结束，查看服务端打印或相关资源信息，有预期结果E2")
            conn_list = get_dtoe_kern_conn_list(self.server_channel2)

            self.info("E2.打流的1个fd被删除")
            self.assert_that(len(conn_list)).is_equal_to(0)
            self.server_channel.knet_recv_output(wait_time=3)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
