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


class TestTelemetryQueue0004(BaseTestCase):
    """
    description:支持获取网络队列分配情况多进程下队列信息检查
    test_case_name: 支持获取网络队列分配情况多进程下队列信息检查
    test_case_number: telemetry_queue_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.开启多进程，配置文件队列数4，启动daemon进程，查看队列信息/knet/ethdev/queue，有预期结果E1
        S2.服务端劫持运行redis进程1和进程2，查看队列信息/knet/ethdev/queue，有预期结果E2
        S3.退出进程1，查看队列信息/knet/ethdev/queue，有预期结果E3
        S4.退出进程2，查看队列信息/knet/ethdev/queue，有预期结果E4
        S5.再次启动4个进程，查看队列信息/knet/ethdev/queue，有预期结果E5
        S6.再次尝试启动1个新进程，查看队列信息/knet/ethdev/queue，有预期结果E6
    results:
        E1.启动成功，队列无信息
        E2.获取到2个队列信息，检查信息字段无误无缺失，两个队列里的pid对应进程1和进程2的pid
        E3.获取到1个队列信息，队列里的pid对应进程2的pid
        E4.队列无信息
        E5.获取到4个队列信息，信息字段无误无缺失
        E6.启动失败，队列信息还是之前4个队列的信息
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

    def test_telemetry_queue_0004(self):
        self.info("S1.开启多进程，配置文件队列数4，启动daemon进程，查看队列信息/knet/ethdev/queue，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-4"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.server_channel.knet_send_cmd("knet_mp_daemon &")

        self.info("E1.启动成功，队列无信息")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)
        self.assert_that(json_data).is_none()

        self.info("S2.服务端劫持运行redis进程1和进程2，查看队列信息/knet/ethdev/queue，有预期结果E2")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port, back=True)
        ret2 = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port + 1, back=True)
        self.assert_that(ret).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E2.获取到2个队列信息，检查信息字段无误无缺失，两个队列里的pid对应进程1和进程2的pid")
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(2)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, i + 1):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

        self.info("S3.退出进程1，查看队列信息/knet/ethdev/queue，有预期结果E3")
        pids, _ = self.server_channel2.get_process_pid("redis")
        self.assert_that(len(pids)).is_equal_to(2)
        pid1 = pids[0]
        pid2 = pids[1]
        self.server_channel2.knet_send_cmd(f"kill {pid1}")
        time.sleep(2)
        self.server_channel.knet_recv_output()
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E3.获取到1个队列信息，队列里的pid对应进程2的pid")
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(1)
        for i in range(queue_len):
            # queue从1开始
            queue_json = json_data.get(f"queue{i + 1}", {})
            cur_pid = queue_json.get("pid")
            self.assert_that(cur_pid).is_equal_to(pid2)
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, i + 2):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

        self.info("S4.退出进程2，查看队列信息/knet/ethdev/queue，有预期结果E4")
        self.server_channel2.knet_send_cmd(f"kill {pid2}")
        time.sleep(2)
        self.server_channel.knet_recv_output()
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E4.队列无信息")
        self.assert_that(json_data).is_empty()

        self.info("S5.再次启动4个进程，查看队列信息/knet/ethdev/queue，有预期结果E5")
        for i in range(4):
            ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port + i, back=True)
            self.assert_that(ret).is_not_equal_to("")
            time.sleep(2)
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E5.获取到4个队列信息，信息字段无误无缺失")
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(4)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, i + 1):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

        self.info("S6.再次尝试启动1个新进程，查看队列信息/knet/ethdev/queue，有预期结果E6")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port + 10, back=True)

        self.info("E6.启动失败，队列信息还是之前4个队列的信息")
        self.assert_that(ret).is_equal_to("")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(4)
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
