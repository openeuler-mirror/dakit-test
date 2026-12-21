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
from conftest import TelemetryPersist


class TestTelemetryPersist0002(BaseTestCase):
    """
    description:持久化功能数据刷新测试
    test_case_name: 持久化功能数据刷新测试
    test_case_number: telemetry_persist_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持
    steps:
        S1.knet劫持启动redis，有预期结果E1
        S2.使用jq命令解析文件，有预期结果E2
        S3.客户端redis打流，打流完再次查看持久化文件，有预期结果E3
    results:
        E1.进程正常启动
        E2.解析成功，记录第一次时间和可通过打流增长的一些数据
        E3.记录第二次时间和上述的数据，大于第一次的数据
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.单进程劫持")
        self.server, self.client = init_env

        self.info("单进程劫持")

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

    def test_telemetry_persist_0002(self):
        self.info("S1.knet劫持启动redis，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set="0-15", redis_port=self.redis_port)

        self.info("E1.进程正常启动")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.telemetry_channel.get_process_pid("redis-server")
        redis_pid = pids[0]

        self.info("S2.使用jq命令解析文件，有预期结果E2")
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)

        self.info("E2.解析成功，记录第一次时间和可通过打流增长的一些数据")
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            self.assert_that(pid).is_equal_to(redis_pid)
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            # 获取进程里一些打流可增长的字段
            Accepts1 = process_json.get(knetTelemetryApi.tcp_stats_cmd, None).get("Accepts", -1)
            Closed1 = process_json.get(knetTelemetryApi.tcp_stats_cmd, None).get("Closed", -1)
            AcceptNoChild1 = process_json.get(knetTelemetryApi.abn_stats_cmd, None).get("AcceptNoChild", -1)
            EthInPkts1 = process_json.get(knetTelemetryApi.pkt_stats_cmd, None).get("EthInPkts", -1)
            sendBufPktNum1 = process_json.get(knetTelemetryApi.pbuf_stats_cmd, None).get("sendBufPktNum", -1)
            # 打流前后不会增长的字段
            Listen1 = process_json.get(knetTelemetryApi.conn_stats_cmd, None).get("Listen", -1)
            TcpInitMem1 = process_json.get(knetTelemetryApi.mem_stats_cmd, None).get("TcpInitMem", -1)

        self.info("S3.客户端redis打流，打流完再次查看持久化文件，有预期结果E3")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, redis_port=self.redis_port, task_set="0-15")
        ret = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)

        self.info("E3.记录第二次时间和上述的数据，大于第一次的数据")
        time.sleep(3)
        ret = TelemetryPersist.check_file_exist(self.telemetry_channel, self.persist_file_path)
        self.assert_that(ret).is_equal_to(True)
        json_data = TelemetryPersist.get_persist_json(self.telemetry_channel, self.persist_path, self.persist_file)
        self.assert_that(json_data).is_not_none()
        pid_mapping = TelemetryPersist.get_process_pid_keys(json_data)
        self.assert_that(pid_mapping).is_not_none()
        self.assert_that(len(pid_mapping)).is_equal_to(1)
        for pid, pstats in pid_mapping:
            self.server_channel.knet_print(f"当前映射关系 {pstats}: {pid}")
            self.assert_that(pid).is_equal_to(redis_pid)
            process_json = json_data.get(pstats, None)
            self.assert_that(process_json).is_not_none()
            # 获取进程里一些打流可增长的字段
            Accepts2 = process_json.get(knetTelemetryApi.tcp_stats_cmd, None).get("Accepts", -1)
            Closed2 = process_json.get(knetTelemetryApi.tcp_stats_cmd, None).get("Closed", -1)
            AcceptNoChild2 = process_json.get(knetTelemetryApi.abn_stats_cmd, None).get("AcceptNoChild", -1)
            EthInPkts2 = process_json.get(knetTelemetryApi.pkt_stats_cmd, None).get("EthInPkts", -1)
            sendBufPktNum2 = process_json.get(knetTelemetryApi.pbuf_stats_cmd, None).get("sendBufPktNum", -1)
            # 打流前后不会增长的字段
            Listen2 = process_json.get(knetTelemetryApi.conn_stats_cmd, None).get("Listen", -1)
            TcpInitMem2 = process_json.get(knetTelemetryApi.mem_stats_cmd, None).get("TcpInitMem", -1)

        self.assert_that(Accepts2).is_greater_than(Accepts1)
        self.assert_that(Closed2).is_greater_than(Closed1)
        self.assert_that(AcceptNoChild2).is_greater_than(AcceptNoChild1)
        self.assert_that(EthInPkts2).is_greater_than(EthInPkts1)
        self.assert_that(sendBufPktNum2).is_greater_than(sendBufPktNum1)

        self.assert_that(Listen2).is_equal_to(Listen1)
        self.assert_that(TcpInitMem2).is_equal_to(TcpInitMem1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
