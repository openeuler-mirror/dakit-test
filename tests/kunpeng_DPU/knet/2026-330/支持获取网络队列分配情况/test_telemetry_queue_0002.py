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


class TestTelemetryQueue0002(BaseTestCase):
    """
    description:支持获取网络队列分配情况错误命令校验
    test_case_name: 支持获取网络队列分配情况错误命令校验
    test_case_number: telemetry_queue_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行redis，有预期结果E1
        S2.输入错误命令/knet/ethdev/queue,pid，有预期结果E2
        S3.输入错误命令/knet/ethdev/queue,0，有预期结果E3
    results:
        E1.启动成功
        E2.获取失败，返回null
        E3.获取失败，返回null
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_telemetry_queue_0002(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.输入错误命令/knet/ethdev/queue,pid，有预期结果E2")
        key = "/knet/ethdev/queue"
        value = f"{self.pid}"
        json_data = self.telemetry_channel.knet_telemetry_get_item(key, value)

        self.info("E2.获取失败，返回null")
        self.assert_that(json_data).is_none()

        self.info("S3.输入错误命令/knet/ethdev/queue,0，有预期结果E3")
        json_data = self.telemetry_channel.knet_telemetry_get_item(key, "0")

        self.info("E3.获取失败，返回null")
        self.assert_that(json_data).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
