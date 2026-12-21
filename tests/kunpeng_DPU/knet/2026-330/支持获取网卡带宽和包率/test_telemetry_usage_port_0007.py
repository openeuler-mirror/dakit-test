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
from conftest import TelemetryPortUsage


class TestTelemetryUsagePort0007(BaseTestCase):
    """
    description: 网卡带宽包率单进程劫持下， 错误输入测试
    test_case_name: 网卡带宽包率单进程劫持下， 错误输入测试
    test_case_number: knet_usage_port_0007
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持模式,开启tso,lro,chksum
    steps:
        S1.最大值/knet/ethdev/usage,0 60，有预期结果E1
        S2.最小值/knet/ethdev/usage,0 1，有预期结果E2
        S3.边界值/knet/ethdev/usage,0 61，有预期结果E3
        S4.边界值/knet/ethdev/usage,0 0，有预期结果E4
        S5.小数knet/ethdev/usage,0 1.5，有预期结果E5
        S6.不存在的端口knet/ethdev/usage,2 2，有预期结果E6
    results:
        E1.等待60秒可以获取到统计
        E2.等待1秒可以获取到统计
        E3.返回null
        E4.返回null
        E5.返回null
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持模式,开启tso,lro,chksum")
        self.server, self.client, self.server2 = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = self.server_channel.redis_port

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)


    def test_telemetry_usage_port_0007(self):
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")


        self.info("S1.最大值/knet/ethdev/usage,0 60，有预期结果E1")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 60)

        self.info("E1.等待60秒可以获取到统计")
        self.assert_that(ret).is_not_none()
        self.assert_that(len(ret)).is_equal_to(60)

        self.info("S2.最小值/knet/ethdev/usage,0 1，有预期结果E2")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 1)
        self.assert_that(ret).is_not_none()
        self.assert_that(len(ret)).is_equal_to(1)

        self.info("S3.边界值/knet/ethdev/usage,0 61，有预期结果E2")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 61)

        self.info("E2.返回null")
        self.assert_that(ret).is_none()

        self.info("S4.边界值/knet/ethdev/usage,0 0，有预期结果E3")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 0)

        self.info("E3.返回null")
        self.assert_that(ret).is_none()

        self.info("S5.小数knet/ethdev/usage,0 1.5，有预期结果E4")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 1.5)

        self.info("E4.返回null")
        self.assert_that(ret).is_none()

        self.info("S6.不存在的端口knet/ethdev/usage,2 2，有预期结果E5")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 1.5, 2)

        self.info("E5.返回null")
        self.assert_that(ret).is_none()


    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
