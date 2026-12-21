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


class TestTelemetryFlowList0002(BaseTestCase):
    """
    description:支持获取流表信息单进程劫持下开启共线程流表信息检查
    test_case_name: 支持获取流表信息单进程劫持下开启共线程流表信息检查
    test_case_number: telemetry_flow_list_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.单进程劫持场景，开启共线程
    steps:
        S1.配置woker1队列数1，服务端劫持运行tperf_co -n 1，查看流表信息/knet/flow/list,0 32，有预期结果E1
        S2.配置woker2队列数2，服务端劫持运行tperf_co -n 1，查看流表信息/knet/flow/list,0 32，有预期结果E2
        S3.退出进程，配置woker4队列数4，绑定核号"1,3,5,7"，重新劫持运行tperf_co -n 4，查看流表信息/knet/flow/list,0 32，有预期结果E3
        S4.查看流表信息从2开始/knet/flow/list,2 1，有预期结果E4
        S5.退出进程，配置woker32队列数32，重新劫持运行tperf_co -n 32，查看流表信息/knet/flow/list,0 32，有预期结果E5
    results:
        E1.获取到0条流表
        E2.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，2条流表各一个queue，id为0
        E3.获取到4条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，4条流表各一个queue，id为0,1,2,3（与配置的绑核无关）
        E4.获取到1条流表
        E5.获取到32条流表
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
        self.server_channel2 = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.tperf_co = f"{self.server_channel.remote_items_path}tperf_knetco"

    def test_telemetry_flow_list_0002(self):
        self.info("S1.配置woker1队列数1，服务端劫持运行tperf_co -n 1，查看流表信息/knet/flow/list,0 32，有预期结果E1")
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

        self.info("E1.获取到0条流表")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)
        self.assert_that(json_data).is_empty()

        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S2.配置woker2队列数2，服务端劫持运行tperf_co -n 1，查看流表信息/knet/flow/list,0 32，有预期结果E2")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 1, 16)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E2.获取到1条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，2条流表各一个queue，id为0")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)
        self.assert_that(len(json_data)).is_equal_to(1)
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data["flow1"], 1, "QUEUE", self.ip, self.port, is_bifur=False)

        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S3.退出进程，配置woker4队列数4，绑定核号\"1,3,5,7\"，重新劫持运行tperf_co -n 4，查看流表信息/knet/flow/list,0 32，有预期结果E3")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,3,5,7"
        self.knet_comm_conf["dpdk"]["queue_num"] = 4
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, self.port, self.tperf_co, 4, 16)
        self.assert_that(ret).is_not_equal_to("")
        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E3.获取到4条流表，流表信息dip为绑定ip，dip掩码为全F，sip/mask为0.0.0.0/0，dport/mask为绑定port/全F，sport/mask为0/0，4条流表各一个queue，id为0,1,2,3（与配置的绑核无关）")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)
        self.assert_that(len(json_data)).is_equal_to(4)

        # 因为流表索引与目的端口号，telemetry的显示顺序都是杂乱的，只能用映射的方式找到对应的流表
        # 获取端口号与流表索引的映射关系
        fdir_map = self.get_fdir_map(4)
        # 获取监听的端口列表
        port_list = []
        for i in range(4):
            port_list.append(i + self.port)
        for i in range(4):
            cur_port = json_data[f"flow{i + 1}"].get("dport")
            self.assert_that(port_list).contains(int(cur_port))
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], (fdir_map[f"{cur_port}"] + 1), "QUEUE", self.ip, cur_port, is_bifur=False)

        self.info("S4.查看流表信息从2开始/knet/flow/list,2 1")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 2, 1)

        self.info("E4.获取到1条流表")
        self.assert_that(len(json_data)).is_equal_to(1)
        cur_port = json_data["flow2"].get("dport")
        TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data["flow2"], (fdir_map[f"{cur_port}"] + 1), "QUEUE", self.ip, cur_port, is_bifur=False)

        self.server_channel.knet_channel_stop_process()
        self.telemetry_channel.knet_channel_stop_process()
        time.sleep(2)

        self.info("S5.退出进程，配置woker32队列数32，重新劫持运行tperf_co -n 32，查看流表信息/knet/flow/list,0 32，有预期结果E5")
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 32
        self.knet_comm_conf["dpdk"]["queue_num"] = 32
        start_port = 20000
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_tperf(self.ip, start_port, self.tperf_co, 32, 1)
        self.assert_that(ret).is_not_equal_to("")

        ret = self.telemetry_channel.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        self.info("E5.获取到32条流表")
        json_data = TelemetryFlowList.get_flow_list(self.telemetry_channel, 0, 32)
        port_list = []
        for key, value in json_data.items():
            port_list.append(value.get("dport"))
        self.server_channel.knet_print(f"服务端监听端口：{port_list}")
        self.assert_that(len(port_list)).is_equal_to(32)
        self.assert_that(len(json_data)).is_equal_to(32)
        # 获取端口号与流表索引的映射关系
        fdir_map = self.get_fdir_map(32)
        # 获取监听的端口列表
        port_list = []
        for i in range(32):
            port_list.append(i + start_port)
        for i in range(32):
            cur_port = json_data[f"flow{i + 1}"].get("dport")
            self.assert_that(port_list).contains(int(cur_port))
            TelemetryFlowList.check_flow_list(self, self.server_channel2, json_data[f"flow{i + 1}"], (fdir_map[f"{cur_port}"] + 1), "QUEUE", self.ip, cur_port, is_bifur=False)

    def get_fdir_map(self, count):
        """获取流表里目的端口和索引的映射关系"""
        fdir_map = {}
        for i in range(count):
            if self.server_channel2.get_hinic_type() == "hinic5":
                self.server_channel2.knet_send_cmd(f"hinicadm5 table -i hinic0 -t 9 -x {i}")
            else:
                self.server_channel2.knet_send_cmd(f"hinicadm3 table -i hinic0 -t 9 -x {i}")

            ret = self.server_channel2.knet_recv_output()
            dport = re.search('key_info:dst_port=(0x[0-9a-f]+)', ret).group(1)
            dport = int(dport, 16)
            fdir_map[f"{dport}"] = i

        return fdir_map

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

