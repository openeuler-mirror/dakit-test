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


class TestTelemetryStat0001(BaseTestCase):
    """
    description:旧telemetry统计信息错误命令校验
    test_case_name: 旧telemetry统计信息错误命令校验
    test_case_number: telemetry_stat_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.服务端劫持运行redis，有预期结果E1
        S2.对于6条命令，分别测试pid为0的情况/knet/stack/tcp_stat, 0，有预期结果E2
        S3.对于6条命令，分别测试pid为超大值的情况/knet/stack/tcp_stat, 99999999，有预期结果E3
        S4.对于6条命令，分别测试pid为-1的情况/knet/stack/tcp_stat, -1，有预期结果E4
    results:
        E1.启动成功
        E2.获取失败，返回null
        E3.获取失败，返回null
        E4.获取失败，返回null
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 19
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.persist_path = self.server_channel.persist_path
        self.persist_file = self.server_channel.persist_file
        self.persist_file_path = f"{self.persist_path}{self.persist_file}"
        self.server_channel.knet_send_cmd(f"rm -rf {self.persist_path}")

    def test_telemetry_stat_0001(self):
        self.info("S1.服务端劫持运行redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.对于6条命令，分别测试pid为0的情况/knet/stack/tcp_stat, 0，有预期结果E2")
        stats_list = ["tcp_stat", "conn_stat", "mem_stat", "pkt_stat", "pbuf_stat", "abn_stat"]
        for stat in stats_list:
            ret = knetTelemetryApi.get_oldstats(self.telemetry_channel, stat, 0)

            self.info("E2.获取失败，返回null")
            self.assert_that(ret).is_none()

        self.info("S3.对于6条命令，分别测试pid为超大值的情况/knet/stack/tcp_stat, 99999999，有预期结果E3")
        for stat in stats_list:
            ret = knetTelemetryApi.get_oldstats(self.telemetry_channel, stat, 99999999)

            self.info("E3.获取失败，返回null")
            self.assert_that(ret).is_none()

        self.info("S4.对于6条命令，分别测试pid为-1的情况/knet/stack/tcp_stat, -1，有预期结果E4")
        for stat in stats_list:
            ret = knetTelemetryApi.get_oldstats(self.telemetry_channel, stat, -1)

            self.info("E4.获取失败，返回null")
            self.assert_that(ret).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
