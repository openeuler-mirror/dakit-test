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
from conftest import TelemetryFlowList


class TestTelemetryFlowList0003(BaseTestCase):
    """
    description:支持获取流表信息错误命令校验
    test_case_name: 支持获取流表信息错误命令校验
    test_case_number: telemetry_flow_list_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景，开启共线程
    steps:
        S1.配置队列数1，服务端劫持运行tperf_os，有预期结果E1
        S2.不带count输入/knet/flow/list,0 ，有预期结果E2
        S3.不带start输入/knet/flow/list ，有预期结果E3
        S4.超过最大值输入/knet/flow/list,0 2147483647+1，有预期结果E4
    results:
        E1.启动成功
        E2.获取失败，返回null
        E3.获取失败，返回null
        E4.获取失败，返回null
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持场景，开启共线程")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)
        self.tperf_co = f"{self.server_channel.remote_items_path}tperf_knetco"

    def test_telemetry_flow_list_0003(self):
        self.info("S1.配置队列数1，服务端劫持运行tperf_os，有预期结果E1")
        self.knet_comm_conf["common"]["cothread_enable"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 16)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.不带count输入/knet/flow/list,0 ，有预期结果E2")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 2, None)

        self.info("E2.获取失败，返回null")
        self.assert_that(json_data).is_none()

        self.info("S3.不带count输入/knet/flow/list ，有预期结果E3")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, None, None)

        self.info("E3.获取失败，返回null")
        self.assert_that(json_data).is_none()

        self.info("S4.超过最大值输入/knet/flow/list,0 2147483647+1，有预期结果E4")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 2147483647 + 1)

        self.info("E4.获取失败，返回null")
        self.assert_that(json_data).is_none()

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

