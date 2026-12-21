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


class TestKnetDtoe0014(BaseTestCase):
    """
    description:单进程channel个数配置测试
    test_case_name: 单进程channel个数配置测试
    test_case_number: knet_dtoe_0014
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已安装好Knet包，网卡配置好ip
    steps:
        S1.配置channel个数为0，启动单个tperf，有预期结果E1
        S2.配置channel个数为1，启动单个tperf -n 1，有预期结果E2
        S3.配置channel个数为1，启动单个tperf -n 2，有预期结果E3
        S4.配置channel个数为64，启动单个tperf -n 64，有预期结果E4
        S5.配置channel个数为64，启动单个tperf -n 1，有预期结果E5
        S6.配置channel个数为65，启动单个tperf -n 1，有预期结果E6
    results:
        E1.启动失败
        E2.启动成功
        E3.启动失败
        E4.启动成功
        E5.启动成功
        E6.启动失败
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
        self.server_ip = self.server_channel.int_info.ip
        self.port = 11111

        self.knet_comm_conf = self.server_channel.knet_comm_conf

    def test_knet_dtoe_0014(self):
        self.info("S1.配置channel个数为0，启动单个tperf，有预期结果E1")
        self.knet_comm_conf["dtoe"]["channel_num"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=5)

        self.info("E1.启动失败")
        self.assert_that(ret).contains("knet init failed")

        self.info("S2.配置channel个数为1，启动单个tperf -n 1，有预期结果E2")
        self.knet_comm_conf["dtoe"]["channel_num"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=5)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        self.server_channel.knet_channel_stop_process()
        time.sleep(1)

        self.info("S3.配置channel个数为1，启动单个tperf -n 2，有预期结果E3")
        self.knet_comm_conf["dtoe"]["channel_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 2"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=5)

        self.info("E3.启动失败")
        self.assert_that(ret).contains("create send channel failed, ret -12")

        self.info("S4.配置channel个数为64，启动单个tperf -n 64，有预期结果E4")
        self.knet_comm_conf["dtoe"]["channel_num"] = 64
        self.server_channel.knet_set_config(self.knet_comm_conf)
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 64"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=10)

        self.info("E4.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        for i in range(64):
            self.assert_that(ret).contains(f"Listening on {self.server_ip}:{self.port + i}")
        self.server_channel.knet_channel_stop_process()
        time.sleep(1)

        self.info("S5.配置channel个数为64，启动单个tperf -n 1，有预期结果E5")
        self.knet_comm_conf["dtoe"]["channel_num"] = 64
        self.server_channel.knet_set_config(self.knet_comm_conf)
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=10)
        self.info("E5.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        self.server_channel.knet_channel_stop_process()
        time.sleep(1)

        self.info("S6.配置channel个数为65，启动单个tperf -n 1，有预期结果E6")
        self.knet_comm_conf["dtoe"]["channel_num"] = 65
        self.server_channel.knet_set_config(self.knet_comm_conf)
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=10)
        self.info("E6.启动失败")
        self.assert_that(ret).contains("knet init failed")

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
