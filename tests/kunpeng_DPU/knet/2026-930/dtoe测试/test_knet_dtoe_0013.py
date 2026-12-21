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
from conftest import get_dtoe_kern_conn_list, get_dtoe_kern_conn_info, get_tperf_dtoe_rr


class TestKnetDtoe0013(BaseTestCase):
    """
    description:tperf时延性能测试
    test_case_name: tperf时延性能测试
    test_case_number: knet_dtoe_0013
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已安装好Knet包，网卡配置好ip
    steps:
        S1.服务端tperf_dtoe -n 1 启动10个进程，客户端启动10个tperf_os -i  -n 8 -C 7 -d 35 -m 128 rr模式进行时延测试，有预期结果E1
    results:
        E1.总体性能通过基线值0.503Gbits/s，卸载时间低于130000us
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

        self.tperf_knetdtoe = f"{self.server_channel.remote_items_path}tperf_knetdtoe"
        self.tperf_os = f"{self.server_channel.remote_items_path}tperf_os"
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

    def test_knet_dtoe_0013(self):
        self.info("S1.服务端tperf_dtoe -n 1 启动10个进程，客户端启动10个tperf_os -i  -n 8 -C 7 -d 35 -m 128 rr模式进行时延测试，有预期结果E1")
        processes = []
        for i in range(10):
            port = self.port + i
            cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {port} -n 1 &"
            ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")
            self.assert_that(ret).is_not_equal_to("")
            processes.append(port)
            self.server_channel.knet_send_cmd("\n")
            time.sleep(2)

        for i in range(10):
            port = self.port + i
            client_cmd = f"{self.tperf_os} -l {self.client_ip} -c {self.server_ip} -p {port} -n 8 -N 7 -m 128 -t rr -d 35 > tperf_os{i}.log &"
            self.client_channel.knet_send_cmd(client_cmd)

        time.sleep(10)
        conn_count = get_dtoe_kern_conn_info(self.server_channel2)
        self.assert_that(conn_count).is_equal_to(10 * 7)

        time.sleep(30)
        pids, _ = self.client_channel.get_process_pid("tperf")
        self.assert_that(len(pids)).is_equal_to(0)

        self.info("E1.总体性能通过基线值0.503Gbits/s，卸载时间低于130000us")
        time
        for i in range(10):
            self.client_channel.knet_send_cmd("cat tperf_os{i}.log")
            ret = self.client_channel.knet_recv_output()
            time_avg, perf_avg = get_tperf_dtoe_rr(ret)
            self.assert_that(perf_avg).is_greater_than(self.BASELINE_RATE)

        # 清理一遍废输出
        self.server_channel.knet_recv_output(wait_time=3, print=False)
        self.server_channel2.knet_send_cmd("pkill -2 tperf")
        time.sleep(3)

        # 获取卸载时间
        ret = self.server_channel.knet_recv_output()
        matches = re.findall("time_offload cost time (\d+)us")
        avg = 0
        for perf in matches:
            avg += float(perf)
        perf_avg = avg / len(matches)
        self.assert_that(perf_avg).is_less_than(self.MAX_UNLOAD_TIME)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()

