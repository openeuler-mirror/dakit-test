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


class TestTelemetryQueue0007(BaseTestCase):
    """
    description:支持获取网络队列分配情况开硬件流分叉场景下启共线程队列信息检查
    test_case_name: 支持获取网络队列分配情况开硬件流分叉场景下启共线程队列信息检查
    test_case_number: telemetry_queue_0007
    version: 1.0
    author: TestMate
    preconditions:
        P1.硬件流分叉场景，开启共线程
    steps:
        S1.配置文件1worker队列数为1，单进程，服务端劫持运行tperf_co进程 ./tperf_knetco -s -l 192.168.1.54 -p 11111 -n 1 -S 1，有预期结果E1
        S2.查看队列信息/knet/ethdev/queue，有预期结果E2
        S3.退出进程，重新配置1worker队列数为4，单进程，劫持启动tperf_co进程 ./tperf_knetco -s -l 192.168.1.54 -p 11111 -n 4 -S 1，有预期结果E3
        S4.查看队列信息/knet/ethdev/queue，有预期结果E4
        S5.退出进程，重新配置1worker队列数为32，单进程，劫持启动tperf_co进程 ./tperf_knetco -s -l 192.168.1.54 -p 11111 -n 32 -S 1，查看队列信息/knet/ethdev/queue有预期结果E5
    results:
        E1.启动成功
        E2.获取到1个队列信息，检查信息字段无误无缺失
        E3.启动成功
        E4.获取到4个队列信息，其中pid均为新起的redis对应的pid
        E5.获取到32个队列信息，其中pid均为新起的redis对应的pid
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.硬件流分叉场景，开启共线程")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        if not self.server_channel.check_env_bifur_enable():
            self.server_channel.knet_print_failed("环境未使能流分叉功能!")

        if self.server_channel.knet_set_single_bifur(self.server_channel.int_info):
            self.server_channel.knet_print_failed("环境使能单网口流分叉功能失败!")

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.tperf_co = f"{self.server_channel.remote_items_path}tperf_knetco"

    def test_telemetry_queue_0007(self):
        self.info("S1.配置文件1worker队列数为1，单进程，服务端劫持运行tperf_co进程 ./tperf_knetco -s -l 192.168.1.54 -p 11111 -n 1 -S 1，有预期结果E1")
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 1)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.查看队列信息/knet/ethdev/queue，有预期结果E2")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E2.获取到1个队列信息，检查信息字段无误无缺失")
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(1)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, 0, "tperf"):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

        self.info("S3.退出进程，重新配置1worker队列数为4，单进程，劫持启动tperf_co进程 ./tperf_knetco -s -l 192.168.1.54 -p 11111 -n 4 -S 1，有预期结果E3")
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(2)

        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)

        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 1)

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.查看队列信息/knet/ethdev/queue，有预期结果E4")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)

        self.info("E4.获取到4个队列信息，其中pid均为新起的tperf对应的pid")
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(4)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, 0, "tperf"):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

        self.info("S5.退出进程，重新配置1worker队列数为32，单进程，劫持启动tperf_co进程 ./tperf_knetco -s -l 192.168.1.54 -p 11111 -n 32 -S 1，查看队列信息/knet/ethdev/queue有预期结果E5")
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(2)

        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["queue_num"] = 32
        self.server_channel.knet_set_config(self.knet_comm_conf)

        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 1)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E5.获取到32个队列信息，其中pid均为新起的redis对应的pid")
        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(32)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, 0, "tperf"):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

        # 额外测试: 测试4worker 4队列信息
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(2)

        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-4"
        self.server_channel.knet_set_config(self.knet_comm_conf)

        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 4, 1)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        json_data = TelemetryQueueInfo.get_queue_list(self.telemetry_channel)
        queue_len = len(json_data)
        self.assert_that(queue_len).is_equal_to(4)
        for i in range(queue_len):
            queue_json = json_data.get(f"queue{i}", {})
            if not TelemetryQueueInfo.check_queue_tid_lcore(self.server_channel2, queue_json, i, "tperf"):
                KnetChannel.knet_print_failed(f"校验队列信息失败: {i}")
                self.assert_that(False).is_true()

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
