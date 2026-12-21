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


class TestTelemetryConnStat0001(BaseTestCase):
    """
    description:旧telemetry统计信息单进程下获取连接信息统计数据字段检查
    test_case_name: 旧telemetry统计信息单进程下获取连接信息统计数据字段检查
    test_case_number: telemetry_conn_stat_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景
    steps:
        S1.构造触发所有字段增长（约18个），命令/knet/stack/conn_stat, pid检查增长是否符合预期，有预期结果E1
    results:
        E1.增长均符合预期
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.key = "conn_stat"

    def test_telemetry_conn_stat_0001(self):
        self.info("S1.构造触发所有字段增长（约18个），命令/knet/stack/conn_stat, pid检查增长是否符合预期，有预期结果E1")
        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc -l {self.ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats).is_not_none()
        self.assert_that(stats["Listen"]).is_equal_to(1)
        self.assert_that(stats["PAEstablished"]).is_equal_to(0)

        client_cmd = f"nc {self.ip} {self.port}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.client_channel.knet_recv_output()

        self.info("E1.增长均符合预期")
        stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats).is_not_none()
        self.assert_that(stats["Listen"]).is_equal_to(0)
        self.assert_that(stats["PAEstablished"]).is_equal_to(1)

        self.stop_process()

        invalid_ip = self.ip_plus_one(self.ip)
        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc {invalid_ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        time.sleep(2)

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats).is_not_none()
        self.assert_that(stats["SynSent"]).is_equal_to(1)

        self.stop_process()

        client_cmd = f"nc -l {self.client_ip} {self.port}"
        self.client_channel.knet_send_cmd(client_cmd)
        self.client_channel.knet_recv_output()

        server_cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so nc {self.client_ip} {self.port}"
        self.server_channel.knet_send_cmd(server_cmd)
        self.server_channel.knet_recv_output()

        pids, _ = self.telemetry_channel.get_process_pid("nc ")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats).is_not_none()
        self.assert_that(stats["ACEstablished"]).is_equal_to(1)
        self.assert_that(stats["ACCloseWait"]).is_equal_to(0)

        self.client_channel.knet_channel_stop_process()

        stats = knetTelemetryApi.get_oldstats(self.telemetry_channel, self.key, pid)
        self.assert_that(stats).is_not_none()
        self.assert_that(stats["ACEstablished"]).is_equal_to(0)
        self.assert_that(stats["ACCloseWait"]).is_equal_to(1)

        self.stop_process()

    def ip_plus_one(self, ip):
        nums = list(map(int, ip.split('.')))
        for i in range(3, -1, -1):
            nums[i] += 1
            if nums[i] <= 255:
                break
            nums[i] = 0
        return '.'.join(map(str, nums))

    def stop_process(self):
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.client_channel2.knet_channel_stop_process()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
