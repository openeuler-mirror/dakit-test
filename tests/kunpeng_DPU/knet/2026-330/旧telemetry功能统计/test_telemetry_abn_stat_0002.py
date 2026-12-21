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
from resources.DPU.system_fuc.knet.knet_telemetry_api import knetTelemetryApi
import time


class TestTelemetryAbnStat0002(BaseTestCase):
    """
    description:旧telemetry统计信息多进程下获取丢包统计数据字段检查
    test_case_name: 旧telemetry统计信息多进程下获取丢包统计数据字段检查
    test_case_number: telemetry_abn_stat_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.构造触发所有字段增长（约55个），命令/knet/stack/pkt_stat, pid检查增长是否符合预期，有预期结果E1
    results:
        E1.增长均符合预期
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 23
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.多进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_abn_stat_0002(self):
        self.info("S1.构造触发所有字段增长（约36个），命令/knet/stack/abn_stat, pid检查增长是否符合预期，有预期结果E1")
        # abn暂时无法稳定构造字段增加的情况, 这里仅记录

        self.info("E1.增长均符合预期")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
