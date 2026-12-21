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


class TestTelemetryPersist0008(BaseTestCase):
    """
    description:问题单用例
    test_case_name: 问题单用例
    test_case_number: telemetry_persist_0008
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.顺序启动进程1,2，jq查看文件，有预期结果E1
        S2.退出进程2，jq查看文件，有预期结果E2
        S3.启动进程3，jq查看文件，有预期结果E3
        S4.退出进程3，jq查看文件，有预期结果E4
        S5.启动进程4，jq查看文件，有预期结果E5
    results:
        E1.有进程1,2数据
        E2.有进程1,2数据
        E3.有进程1,2,3数据
        E4.有进程1,2,3数据
        E5.有进程1,2,3,4数据
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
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
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-4"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.persist_path = self.server_channel.persist_path
        self.persist_file = self.server_channel.persist_file
        self.persist_file_path = f"{self.persist_path}{self.persist_file}"

    def test_telemetry_persist_0008(self):
        self.info("S1.顺序启动进程1,2，jq查看文件，有预期结果E1")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port, back=True)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1, back=True)
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)
        total_pids = []
        total_pids.append(pids[0])
        total_pids.append(pids[1])

        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(2)

        self.info("E1.有进程1,2数据")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S2.退出进程2，jq查看文件，有预期结果E2")
        self.telemetry_channel.knet_send_cmd(f"kill {pids[1]}")
        self.server_channel.knet_recv_output()
        time.sleep(3)
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(2)

        self.info("E2.有进程1,2数据")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S3.启动进程3，jq查看文件，有预期结果E3")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 2, back=True)
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)
        total_pids.append(pids[1])

        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(3)

        self.info("E3.有进程1,2,3数据")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S4.退出进程3，jq查看文件，有预期结果E4")
        self.telemetry_channel.knet_send_cmd(f"kill {pids[1]}")
        self.server_channel.knet_recv_output()
        time.sleep(3)
        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(3)

        self.info("E4.有进程1,2,3数据")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

        self.info("S5.启动进程4，jq查看文件，有预期结果E5")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 3, back=True)
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)
        total_pids.append(pids[1])

        json_data, pid_mapping = self.get_pid_mapping()
        self.assert_that(len(pid_mapping)).is_equal_to(4)

        self.info("E5.有进程1,2,3,4数据")
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            process_json = json_data.get(pstats, None)
            self.check_process_json(process_json, pid, total_pids)

    def get_pid_mapping(self):
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        return json_data, pid_mapping

    def check_process_json(self, process_json, pid, pids):
        self.assert_that(pids).contains(pid)
        self.assert_that(process_json).is_not_none()
        ret = knetTelemetryApi.check_stats_keys_exist_all(process_json)
        self.assert_that(ret).is_equal_to(True)

    def teardown_method(self):
        self.telemetry_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_send_cmd("pkill redis")
        time.sleep(3)
        self.telemetry_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(3)
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
