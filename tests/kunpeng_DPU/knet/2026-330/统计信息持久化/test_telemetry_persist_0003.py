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
from conftest import TelemetryPersist


class TestTelemetryPersist0003(BaseTestCase):
    """
    description:持久化功能多队列测试
    test_case_name: 持久化功能多队列测试
    test_case_number: telemetry_persist_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持，配置队列数4个
    steps:
        S1.knet劫持启动redis，有预期结果E1
        S2.使用jq命令解析文件，有预期结果E2
    results:
        E1.进程正常启动
        E2.xstats中有q0-q3的数据
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持，配置队列数4个")
        self.server, self.client = init_env

        self.info("单进程劫持，配置队列数4个")

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.persist_path = self.server_channel.persist_path
        self.persist_file = self.server_channel.persist_file
        self.persist_file_path = f"{self.persist_path}{self.persist_file}"

    def test_telemetry_persist_0003(self):
        self.info("S1.knet劫持启动redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.进程正常启动")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        redis_pid = pids[0]

        self.info("S2.使用jq命令解析文件，有预期结果E2")
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)

        self.info("E2.xstats中有q0-q3的数据")
        self.assert_that(json_data).is_not_none()
        xstats = json_data.get("/ethdev/xstats/port0", None)
        self.assert_that(json_data).is_not_none()
        for i in range(4):
            self.assert_that(xstats).contains(f"rx_q{i}_packets")
            self.assert_that(xstats).contains(f"tx_q{i}_packets")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
