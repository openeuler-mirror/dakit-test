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


class TestKnetDtoe0015(BaseTestCase):
    """
    description:多进程channel个数配置测试
    test_case_name: 多进程channel个数配置测试
    test_case_number: knet_dtoe_0015
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已安装好Knet包，网卡配置好ip
    steps:
        S1.配置channel个数为1，启动两个tperf -n 1，有预期结果E1
        S2.配置channel个数为2，启动两个tperf -n 1，有预期结果E2
        S3.配置channel个数为3，启动两个tperf -n 3，有预期结果E3
        S4.配置channel个数为3，启动两个tperf -n 3和tperf -n 4，有预期结果E4
        S5.配置channel个数为64，启动两个tperf -n 64，有预期结果E5
        S6.配置channel个数为33，启动两个tperf -n 32, tperf -n 33，有预期结果E5
    results:
        E1.启动失败
        E2.启动成功
        E3.启动成功
        E4.启动失败
        E5.第一个创建64个启动成功，第二创建失败
        E6.第一个创建32个启动成功，第二个创建到第33个时失败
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
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_knetdtoe = f"{self.server_channel.remote_items_path}tperf_knetdtoe"
        self.server_ip = self.server_channel.int_info.ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.knet_comm_conf = self.server_channel.knet_comm_conf

    def test_knet_dtoe_0015(self):
        self.info("S1.配置channel个数为1，启动两个tperf -n 1，有预期结果E1")
        self.knet_comm_conf["dtoe"]["channel_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.start_tperf_dtoe(self.server_channel, self.port, 1)
        ret2 = self.start_tperf_dtoe(self.server_channel, self.port + 100, 1)
        self.info("E1.启动失败")
        self.assert_that(ret).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(1)
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        self.info("S2.配置channel个数为2，启动两个tperf -n 1，有预期结果E2")
        self.knet_comm_conf["dtoe"]["channel_num"] = 2
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.start_tperf_dtoe(self.server_channel, self.port, 1)
        ret2 = self.start_tperf_dtoe(self.server_channel, self.port + 100, 1)
        self.info("E2.启动成功")
        self.assert_that(ret).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(0)
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        self.info("S3.配置channel个数为3，启动两个tperf -n 3，有预期结果E3")
        self.knet_comm_conf["dtoe"]["channel_num"] = 3
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.start_tperf_dtoe(self.server_channel, self.port, 3)
        ret2 = self.start_tperf_dtoe(self.server_channel, self.port + 100, 3)
        self.info("E3.启动成功")
        self.assert_that(ret).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(0)
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        self.info("S4.配置channel个数为3，启动两个tperf -n 3和tperf -n 4，有预期结果E4")
        self.knet_comm_conf["dtoe"]["channel_num"] = 3
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.start_tperf_dtoe(self.server_channel, self.port, 3)
        ret2 = self.start_tperf_dtoe(self.server_channel, self.port + 100, 4)
        self.info("E4.启动失败")
        self.assert_that(ret).is_equal_to(0)
        self.assert_that(ret2).is_not_equal_to(0)
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        self.info("S5.配置channel个数为64，启动两个tperf -n 64，有预期结果E5")
        self.knet_comm_conf["dtoe"]["channel_num"] = 64
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.start_tperf_dtoe(self.server_channel, self.port, 64)
        ret2 = self.start_tperf_dtoe(self.server_channel, self.port + 100, 64)
        self.info("E5.第一个创建64个启动成功，第二创建失败")
        self.assert_that(ret).is_equal_to(0)
        self.assert_that(ret2).is_not_equal_to(0)
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

        self.info("S6.配置channel个数为33，启动两个tperf -n 32, tperf -n 33，有预期结果E6")
        self.knet_comm_conf["dtoe"]["channel_num"] = 64
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.start_tperf_dtoe(self.server_channel, self.port, 32)
        ret2 = self.start_tperf_dtoe(self.server_channel, self.port + 100, 33)
        self.info("E6.第一个创建32个启动成功，第二个创建到第33个时失败")
        self.assert_that(ret).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(1)   # 33 - 32 个失败的
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        time.sleep(3)

    def start_tperf_dtoe(self, channel: KnetChannel, port, n):
        channel.knet_send_cmd(f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {port} -n {n}")
        ret = channel.knet_recv_output(wait_time=10)
        failed = 0
        for i in range(n):
            if f"Listening on {self.server_ip}:{self.port + i}" not in ret:
                failed += 1
        return failed

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel3.knet_channel_close()
