# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from lib.dpu.get_env import env
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re


class TestBondBifurPerf0006(BaseTestCase):
    """
    description:sockperf时延测试
    test_case_name: sockperf时延测试
    test_case_number: bond_bifur_perf_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值
    steps:
        S1.参考验收文档里的命令，服务端劫持启动sockperf（不同并发需要配置不同队列数）服务端，有预期结果E1
    results:
        E1.启动成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.server_knet_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.server_knet_conf)

        self.client_knet_conf = self.client_channel.knet_comm_conf
        self.client_channel.knet_set_config(self.client_knet_conf)

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip

        self.server_port = 11111
        self.bench_type = "sockperf"

    def test_bond_bifur_perf_0006(self):
        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

        for knet_conf in [self.server_knet_conf, self.client_knet_conf]:
            knet_conf["common"]["cothread_enable"] = 0
            knet_conf["common"]["zcopy_enable"] = 0
            knet_conf["proto_stack"]["max_worker_num"] = 1
            knet_conf["dpdk"]["queue_num"] = 1
        self.server_knet_conf["dpdk"]["core_list_global"] = f"{self.server_numamin + 16}"
        self.client_knet_conf["dpdk"]["core_list_global"] = f"{self.client_numamin + 16}"

        # 修改配置文件
        self.server_channel.knet_set_config(self.server_knet_conf)
        self.client_channel.knet_set_config(self.client_knet_conf)

        perf_list = []
        for pktlen, base_line in ([64, 16.07], [4096, 20.04]):
            server_cmd = (f"taskset -c {self.server_numamin + 16}-{self.server_numamin + 31} env LD_PRELOAD=/usr/lib64/libknet_frame.so "
                          f"sockperf sr --tcp -i {self.bond_server_ip} -p {self.server_port}")

            client_cmd = (f"taskset -c {self.client_numamin + 16}-{self.client_numamin + 31} env LD_PRELOAD=/usr/lib64/libknet_frame.so "
                          f"sockperf ping-pong --tcp -i {self.bond_server_ip} -p {self.server_port} -t 31 -m {pktlen}")

            self.info("S1.参考验收文档里的命令，客户端劫持sockperf进行64,4096包长ping-pong测试，有预期结果E1")
            avg_perf = self.sockperf_pingpong(self.server_channel, self.client_channel, server_cmd, client_cmd)
            self.server_channel.write_excel_bifur_bond_perf(self.bench_type, pktlen, base_line, avg_perf)
            perf_list.append([avg_perf, base_line])

            self.info("E1.性能满足基线值，64，4096包长基线性能分别为16.07，20.04")
            self.assert_that(avg_perf).is_less_than(base_line)

        KnetChannel.knet_print("----- sockperf latency benchmark: -----")
        KnetChannel.knet_print(perf_list)

    def sockperf_pingpong(self, server_channel: KnetChannel, client_channel: KnetChannel, server_cmd, client_cmd):
        self.info("S1.参考验收文档里的命令，服务端劫持启动sockperf（不同并发需要配置不同队列数）服务端，有预期结果E1")
        buff = server_channel.knet_channel_start_process(server_cmd, expect_output="sockperf", wait_time=10)

        self.info("E1.启动成功")
        self.assert_that(buff).is_not_equal_to("")

        # 客户端打流
        client_channel.knet_send_cmd(client_cmd)
        buff = client_channel.knet_recv_output(wait_time=40)

        # 关闭服务端
        server_channel.knet_channel_stop_process()

        # 获取打流性能平均值
        avg_perf = self.get_sockperf_latency(buff)
        return avg_perf

    def get_sockperf_latency(self, buff):
        w_pattern = re.compile(r'avg-latency=([\d.]+)', re.MULTILINE)
        w_values = [float(x) for x in w_pattern.findall(buff)]

        self.assert_that(w_values).is_not_empty()
        avg = sum(w_values) / len(w_values)

        return avg

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
