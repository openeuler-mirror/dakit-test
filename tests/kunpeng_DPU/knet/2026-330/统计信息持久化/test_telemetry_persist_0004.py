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


class TestTelemetryPersist0004(BaseTestCase):
    """
    description:持久化功能最大转储测试
    test_case_name: 持久化功能最大转储测试
    test_case_number: telemetry_persist_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持
    steps:
        S1.获取持久化路径下当前转储文件个数，有预期结果E1
        S2.不断启动退出knet进程，直到持久化路径下转储文件为10个，有预期结果E2
        S3.再次启动knet进程，有预期结果E3
    results:
        E1.不超过10个
        E2.转储文件增长至10个
        E3.转储文件依然为10个，日期最早的转储文件被删除
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持")
        self.server, self.client = init_env

        self.info("单进程劫持")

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

    def test_telemetry_persist_0004(self):
        self.info("S1.获取持久化路径下当前转储文件个数，有预期结果E1")
        files = TelemetryPersist.get_persist_dump_files(self.telemetry_channel, self.persist_path)

        self.info("E1.不超过10个")
        self.assert_that(len(files)).is_less_than(11)

        self.info("S2.不断启动退出knet进程，直到持久化路径下转储文件为10个，有预期结果E2")
        for i in range(11):
            ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
            self.assert_that(ret).is_not_equal_to("")
            time.sleep(3)
            ret = self.server_channel.knet_channel_stop_process()

        self.info("E2.转储文件增长至10个")
        files = TelemetryPersist.get_persist_dump_files(self.telemetry_channel, self.persist_path)
        self.assert_that(len(files)).is_equal_to(10)
        # 按日期排序
        sorted_files = sorted(files)
        self.server_channel.knet_print(sorted_files)
        last_file = sorted_files[0]

        self.info("S3.再次启动knet进程，有预期结果E3")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E3.转储文件依然为10个，日期最早的转储文件被删除")
        files = TelemetryPersist.get_persist_dump_files(self.telemetry_channel, self.persist_path)
        self.assert_that(len(files)).is_equal_to(10)
        self.assert_that(files).does_not_contain(last_file)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
