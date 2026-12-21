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
from conftest import TelemetryQueueInfo


class TestTelemetryQueue0005(BaseTestCase):
    """
    description:支持获取网络队列分配情况多进程下32队列信息检查
    test_case_name: 支持获取网络队列分配情况多进程下32队列信息检查
    test_case_number: telemetry_queue_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.开启多进程，配置文件配置队列数32，启动daemon进程，查看队列信息/knet/ethdev/queue，有预期结果E1
        S2.启动32个从进程，查看队列信息，有预期结果E2
    results:
        E1.启动成功，队列无信息
        E2.获取到32个队列信息，信息字段无误无缺失，pid校验无误
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.多进程劫持场景")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf

    def test_telemetry_queue_0005(self):
        self.info("S1.开启多进程，配置文件配置队列数32，启动daemon进程，查看队列信息/knet/ethdev/queue，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 32
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-32"
        self.knet_comm_conf["dpdk"]["queue_num"] = 32
        self.server_channel.knet_set_config(self.knet_comm_conf)
        time.sleep(2)
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(2)
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E1.启动成功，队列无信息")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)
        self.assert_that(json_data).is_empty()

        self.info("S2.启动32个从进程，查看队列信息，有预期结果E2")
        for i in range(32):
            ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port + i, back=True)
            self.assert_that(ret).is_not_equal_to("")
            time.sleep(2)
        time.sleep(5)
        pids, _ = self.server_channel2.get_process_pid("redis")
        self.assert_that(len(pids)).is_equal_to(32)
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E2.获取到32个队列信息，信息字段无误无缺失，pid校验无误")
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(32)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, i + 1):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

    def teardown_method(self):
        self.server_channel2.knet_channel_stop_process()
        self.server_channel2.knet_send_cmd("pkill redis")
        time.sleep(3)
        self.server_channel2.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(3)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
