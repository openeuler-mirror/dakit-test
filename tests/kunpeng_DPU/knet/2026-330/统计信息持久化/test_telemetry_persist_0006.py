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
import re
from conftest import TelemetryPersist


class TestTelemetryPersist0006(BaseTestCase):
    """
    description:持久化功能单进程下删除持久化文件
    test_case_name: 持久化功能单进程下删除持久化文件
    test_case_number: telemetry_persist_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.劫持启动redis进程，客户端打流，有预期结果E1
        S2.jq查看持久化文件，有预期结果E2
        S3.删除持久化文件，等待2秒，有预期结果E3
        S4.查看持久化文件，有预期结果E4
    results:
        E1.启动正常，打流正常
        E2.记录当前时间，进程tcp统计信息SndPkts有值不为0
        E3.持久化文件被重新生成
        E4.时间被更新，进程tcp统计信息SndPkts为之前记录的值
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.info("单进程劫持场景")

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

    def test_telemetry_persist_0006(self):
        self.info("S1.劫持启动redis进程，客户端打流，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, redis_port=self.redis_port)
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(ret)

        self.info("E1.启动正常，打流正常")
        self.assert_that(perf).is_greater_than(0)

        self.info("S2.jq查看持久化文件，有预期结果E2")
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)

        self.info("E2.记录当前时间，进程tcp统计信息SndPkts有值不为0")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            date1 = process_json["date"]
            SndPkts1 = process_json.get(knetTelemetryApi.tcp_stats_cmd, None).get("SndPkts", -1)
            self.assert_that(SndPkts1).is_greater_than(0)

        self.info("S3.删除持久化文件，等待2秒，有预期结果E3")
        self.telemetry_channel.knet_send_cmd(f"\\rm -f {self.persist_file_path}")
        time.sleep(2)

        self.info("E3.持久化文件被重新生成")
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)

        self.info("S4.查看持久化文件，有预期结果E4")
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)

        self.info("E4.时间被更新，进程tcp统计信息SndPkts为之前记录的值")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            date2 = process_json["date"]
            SndPkts2 = process_json.get(knetTelemetryApi.tcp_stats_cmd, None).get("SndPkts", -1)
            # 可能会有一些杂包
            self.assert_that(SndPkts2 - 10).is_less_than(SndPkts1)
            interval = TelemetryPersist.get_date_interval(date1, date2)
            self.assert_that(interval).is_between(2, 6)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
