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


class TestTelemetryUsagePort0001(BaseTestCase):
    """
    description: 网卡带宽包率单进程劫持下，不打流查看包率和带宽为0
    test_case_name: 网卡带宽包率单进程劫持下，不打流查看包率和带宽为0
    test_case_number: knet_usage_port_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持下模式
    steps:
        S1.不打流情况下查看包率和带宽/knet/ethdev/usage,0 2，有预期结果E1
    results:
        E1.返回两秒内的统计，子字典分别为"0-1s","1-2s"...类推，其中rx和tx字段都为0
    tags:
        - pistar
    status: enable
    modify_records:
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持下模式")
        self.server, self.clien, self.server2 = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_usage_port_0001(self):
        self.info("S1.不打流情况下查看包率和带宽/knet/ethdev/usage,0 2")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E1.返回两秒内的统计，子字典分别为\"0-1s\",\"1-2s\"...类推，其中rx和tx字段都为0")
        ret = TelemetryPortUsage.get_telemetry_port_usage(self.telemetry_channel, 2)
        self.assert_that(ret).is_not_none()
        # 可能会有些杂包
        stats1 = TelemetryPortUsage.get_port_usage_bytes_and_pkts(ret, "0_1s")
        lowest_pkts = 3
        self.assert_that(stats1["tx"]["bytes"]).is_less_than(lowest_pkts)
        self.assert_that(stats1["tx"]["pkts"]).is_less_than(lowest_pkts)
        self.assert_that(stats1["rx"]["bytes"]).is_less_than(lowest_pkts)
        self.assert_that(stats1["rx"]["pkts"]).is_less_than(lowest_pkts)
        stats2 = TelemetryPortUsage.get_port_usage_bytes_and_pkts(ret, "1_2s")
        self.assert_that(stats2["tx"]["bytes"]).is_less_than(lowest_pkts)
        self.assert_that(stats2["tx"]["pkts"]).is_less_than(lowest_pkts)
        self.assert_that(stats2["rx"]["bytes"]).is_less_than(lowest_pkts)
        self.assert_that(stats2["rx"]["pkts"]).is_less_than(lowest_pkts)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
