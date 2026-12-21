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


class TestKnetDtoe0001(BaseTestCase):
    """
    description:dtoe初始化测试
    test_case_name: dtoe初始化测试
    test_case_number: knet_dtoe_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已安装好Knet包，驱动固件DTOE等装好
    steps:
        S1.网卡配置ip，tperf_dtoe启动绑定该ip地址，有预期结果E1
        S2.网卡配置ip，tperf_dtoe启动绑定不存在的地址，有预期结果E2
        S3.网卡配置ip，tperf_dtoe启动绑定该ip地址，taskset绑核跨Numa，有预期结果E3
    results:
        E1.tperf_dtoe启动成功
        E2.tperf_dtoe启动失败
        E3.tperf_dtoe启动成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 14
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已安装好Knet包，驱动固件DTOE等装好")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_knetdtoe = f"{self.server_channel.remote_items_path}tperf_knetdtoe"
        self.tperf_os = f"{self.server_channel.remote_items_path}tperf_os"
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax

    def test_knet_dtoe_0001(self):
        self.info("S1.网卡配置ip，tperf_dtoe启动绑定该ip地址，有预期结果E1")
        cmd = f"{self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")

        self.info("E1.tperf_dtoe启动成功")
        self.assert_that(ret).is_not_equal_to("")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S2.网卡配置ip，tperf_dtoe启动绑定不存在的地址，有预期结果E2")
        invalid_ip = "10.255.255.255"
        cmd = f"{self.tperf_knetdtoe} -s -l {invalid_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=5)

        self.info("E2.tperf_dtoe启动失败")
        self.assert_that(ret).is_equal_to("")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S3.网卡配置ip，tperf_dtoe启动绑定该ip地址，taskset绑核跨Numa，有预期结果E3")
        cmd = f"taskset -c {self.server_numamin}-{self.server_numamax + 2} {self.tperf_knetdtoe} -s -l {self.server_ip} -p {self.port} -n 1"
        ret = self.server_channel.knet_channel_start_process(cmd, expect_output="Listening on")

        self.info("E3.tperf_dtoe启动成功")
        self.assert_that(ret).is_not_equal_to("")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
