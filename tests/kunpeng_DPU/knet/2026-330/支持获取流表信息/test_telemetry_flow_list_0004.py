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


class TestTelemetryFlowList0004(BaseTestCase):
    """
    description:支持获取流表信息多进程劫持下流表信息检查
    test_case_name: 支持获取流表信息多进程劫持下流表信息检查
    test_case_number: telemetry_flow_list_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.多进程劫持场景
    steps:
        S1.配置队列数8，核号为"1,3,6-9"，服务端劫持运行redis进程1和进程2，查看流表信息/knet/flow/list,0 32，有预期结果E1
        S2.再启动6个redis进程直到满8个进程，查看流表/knet/flow/list,0 32，有预期结果E2
        S3.查看从7开始的2个流表/knet/flow/list,7 2，有预期结果E3
    results:
        E1.获取到两条流表，两条流表信息pid分别对应两个进程，8元组也对得上（参考单进程共线程流表信息），进程1和进程2对应队列分别为0,1
        E2.获取到8条流表，信息检查正确，8个进程队列分配一一对应0-7
        E3.获取到2条流表，对应队列分别为7,8
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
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

    def test_telemetry_flow_list_0004(self):
        self.info("S1.配置队列数8，核号为\"1,3,6-9\"，服务端劫持运行redis进程1和进程2，查看流表信息/knet/flow/list,0 32，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 8
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,3,6-11"
        self.knet_comm_conf["dpdk"]["queue_num"] = 8
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port, back=True)
        ret2 = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port + 1, back=True)
        self.assert_that(ret).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)

        self.info("E1.获取到两条流表，两条流表信息pid分别对应两个进程，8元组也对得上（参考单进程共线程流表信息），进程1和进程2对应队列分别为0,1")
        self.assert_that(len(json_data)).is_equal_to(2)
        for i in range(2):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "QUEUE", self.ip, self.port + i, is_multi=True)

        self.info("S2.再启动6个redis进程直到满8个进程，查看流表/knet/flow/list,0 32，有预期结果E2")
        for i in range(6):
            ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port + i + 2, back=True)
            self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(8)

        self.info("E2.获取到8条流表，信息检查正确，8个进程队列分配一一对应0-7")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)
        for i in range(8):
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], i + 1, "QUEUE", self.ip, self.port + i, is_multi=True)

        self.info("S3.查看从7开始的2个流表/knet/flow/list,7 2，有预期结果E3")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 7, 2)

        self.info("E3.获取到2条流表，对应队列分别为7,8")
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow7"], 7, "QUEUE", self.ip, self.port + 6, is_multi=True)
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow8"], 8, "QUEUE", self.ip, self.port + 7, is_multi=True)

    def teardown_method(self):
        self.server_channel2.knet_channel_stop_process()
        self.server_channel2.knet_send_cmd("pkill redis")
        time.sleep(3)
        self.server_channel2.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(3)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
