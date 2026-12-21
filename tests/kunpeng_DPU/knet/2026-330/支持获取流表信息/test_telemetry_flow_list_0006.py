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


class TestTelemetryFlowList0006(BaseTestCase):
    """
    description:支持获取流表信息开启硬件流分叉单进程下开启共线程流表信息检查
    test_case_name: 支持获取流表信息开启硬件流分叉单进程下开启共线程流表信息检查
    test_case_number: telemetry_flow_list_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.开启硬件流分叉单进程场景，开启共线程
    steps:
        S1.配置队列数1，服务端劫持运行tperf_co，查看流表信息/knet/flow/list,0 32，有预期结果E1
        S2.退出进程，配置队列数4，重新劫持运行tperf_co，查看流表信息/knet/flow/list,0 32，有预期结果E2
        S3.查看流表信息从2开始/knet/flow/list,2 32，有预期结果E3
        S4.退出进程，配置队列数32，重新劫持运行tperf_co，查看流表信息/knet/flow/list,0 2，有预期结果E4
    results:
        E1.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，queue id为一条队列
        E2.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，queue id为4条队列0-3
        E3.获取到0条流表
        E4.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，queue id为32条队列0-31
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.开启硬件流分叉单进程场景，开启共线程")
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

    def test_telemetry_flow_list_0006(self):
        self.info("S1.配置队列数1，服务端劫持运行tperf_co，查看流表信息/knet/flow/list,0 32，有预期结果E1")
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 1
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 16)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E1.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，queue id为一条队列")
        self.assert_that(len(json_data)).is_equal_to(1)
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow1"], 1, "QUEUE", self.ip, self.port)

        self.info("S2.退出进程，配置队列数4，重新劫持运行tperf_co，查看流表信息/knet/flow/list,0 32，有预期结果E2")
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 16)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E2.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，queue id为4条队列0-3")
        self.assert_that(len(json_data)).is_equal_to(1)
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow1"], 1, "RSS", self.ip, self.port)

        self.info("S3.查看流表信息从2开始/knet/flow/list,2 32，有预期结果E3")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 2, 32)

        self.info("E3.获取到0条流表")
        self.assert_that(json_data).is_empty()

        self.info("S4.退出进程，配置队列数32，重新劫持运行tperf_co，查看流表信息/knet/flow/list,0 2，有预期结果E4")
        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        self.knet_comm_conf["dpdk"]["queue_num"] = 32
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 1)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E4.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，queue id为32条队列0-31")
        self.assert_that(len(json_data)).is_equal_to(1)
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow1"], 1, "RSS", self.ip, self.port)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
