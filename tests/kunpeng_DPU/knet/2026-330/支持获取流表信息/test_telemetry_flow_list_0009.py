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
import re
from conftest import TelemetryFlowList


class TestTelemetryFlowList0009(BaseTestCase):
    """
    description:支持获取流表信息主动建链区间流表检查流分叉场景
    test_case_name: 支持获取流表信息主动建链区间流表检查流分叉场景
    test_case_number: telemetry_flow_list_0009
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程流分叉场景
    steps:
        S1.配置woker数1队列数1，服务端运行tperf_os -n 1，客户端劫持运行tperf_os -n 1向服务端打流，查看客户端流表信息，有预期结果E1
        S2.配置woker数1队列数4，服务端运行tperf_os -n 1，客户端劫持运行tperf_os -n 1向服务端打流，查看客户端流表信息，有预期结果E2
        S3.配置woker数4队列数4，服务端运行tperf_os -n 4，客户端劫持运行tperf_os -n 4向服务端打流，查看客户端流表信息，有预期结果E3
        S4.配置woker数1队列数1，服务端运行tperf_os -n 1，客户端劫持运行tperf_knetco -n 1向服务端打流，查看客户端流表信息，有预期结果E4
        S5.配置woker数1队列数4，服务端运行tperf_os -n 1，客户端劫持运行tperf_knetco -n 1向服务端打流，查看客户端流表信息，有预期结果E5
        S6.配置woker数4队列数4，服务端运行tperf_os -n 4，客户端劫持运行tperf_knetco -n 4向服务端打流，查看客户端流表信息，有预期结果E6
    results:
        E1.下发1条queue流表，dportMask为全f
        E2.下发1条RSS流表，队列数均为0~3
        E3.下发4条RSS流表，队列数均为0~3
        E4.下发1条queue流表，dportMask为0xfe00
        E5.下发1条RSS流表，队列数为0~3，dportMask为0xfe00
        E6.下发4条queue流表，dportMask为0xff00
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程流分叉场景")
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
        self.client_ip = self.client_channel.int_info.ip

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set = f"{numa_min}-{numa_max}"

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.tperf_os = f"{self.server_channel.remote_items_path}tperf_os"
        self.tperf_co = f"{self.server_channel.remote_items_path}tperf_knetco"

    def test_telemetry_flow_list_0009(self):
        self.info("S1.配置woker数1队列数1，服务端运行tperf_os -n 1，客户端劫持运行tperf_os -n 1向服务端打流，查看客户端流表信息，有预期结果E1")
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.start_tperf_benchmark(self.tperf_os, 1)
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E1.下发1条queue流表，dportMask为全f")
        self.assert_that(len(json_data)).is_equal_to(1)
        for i in range(1):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "QUEUE", self.ip, -1)
            self.assert_that(json_data[f"flow{i + 1}"]["dportMask"]).is_equal_to("0xffff")

        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S2.配置woker数1队列数4，服务端运行tperf_os -n 1，客户端劫持运行tperf_os -n 1向服务端打流，查看客户端流表信息，有预期结果E2")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.start_tperf_benchmark(self.tperf_os, 1)
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E2.下发1条RSS流表，队列数均为0~3")
        self.assert_that(len(json_data)).is_equal_to(1)
        for i in range(1):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "RSS", self.ip, -1)
            self.assert_that(json_data[f"flow{i + 1}"]["action"]).is_equal_to("RSS-0,1,2,3")

        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S3.配置woker数4队列数4，服务端运行tperf_os -n 4，客户端劫持运行tperf_os -n 4向服务端打流，查看客户端流表信息，有预期结果E3")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-4"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.start_tperf_benchmark(self.tperf_os, 4)
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E3.下发4条RSS流表，队列数均为0~3")
        self.assert_that(len(json_data)).is_equal_to(4)
        for i in range(4):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "RSS", self.ip, -1)
            self.assert_that(json_data[f"flow{i + 1}"]["action"]).is_equal_to("RSS-0,1,2,3")

        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S4.配置woker数1队列数1，服务端运行tperf_os -n 1，客户端劫持运行tperf_knetco -n 1向服务端打流，查看客户端流表信息，有预期结果E4")
        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.start_tperf_benchmark(self.tperf_co, 1)
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E4.下发1条queue流表，dportMask为0xfe00")
        self.assert_that(len(json_data)).is_equal_to(1)
        for i in range(1):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "QUEUE", self.ip, -1)
            self.assert_that(json_data[f"flow{i + 1}"]["dportMask"]).is_equal_to("0xfe00")

        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S5.配置woker数1队列数4，服务端运行tperf_os -n 1，客户端劫持运行tperf_knetco -n 1向服务端打流，查看客户端流表信息，有预期结果E5")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.start_tperf_benchmark(self.tperf_co, 1)
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E5.下发1条RSS流表，队列数为0~3，dportMask为0xfe00")
        self.assert_that(len(json_data)).is_equal_to(1)
        for i in range(1):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "RSS", self.ip, -1)
            self.assert_that(json_data[f"flow{i + 1}"]["dportMask"]).is_equal_to("0xfe00")

        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

        self.info("S6.配置woker数4队列数4，服务端运行tperf_os -n 4，客户端劫持运行tperf_knetco -n 4向服务端打流，查看客户端流表信息，有预期结果E6")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-4"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.start_tperf_benchmark(self.tperf_co, 4)
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E6.下发4条queue流表，dportMask为0xff00")
        self.assert_that(len(json_data)).is_equal_to(4)
        for i in range(4):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "QUEUE", self.ip, -1)
            self.assert_that(json_data[f"flow{i + 1}"]["dportMask"]).is_equal_to("0xff00")

        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()

    def start_tperf_benchmark(self, tperf, n):
        ret = self.client_channel.knet_channel_start_process(f"{self.tperf_os} -s -l 192.168.1.56 -p 11111 -n {n} -S 16", "Listening on")
        self.assert_that(ret).is_not_equal_to("")

        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so {tperf} -l {self.ip} -c {self.client_ip} -p 11111 -m 4096 -n {n} -N {n} -S 16 -t write -d 20"
        self.server_channel.knet_send_cmd(cmd)
        self.server_channel.knet_recv_output(wait_time=3)

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
