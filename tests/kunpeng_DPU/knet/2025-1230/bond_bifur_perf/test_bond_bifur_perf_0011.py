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
import re


class TestBondBifurPerf0011(BaseTestCase):
    """
    description:64k包长测试
    test_case_name: 64k包长测试
    test_case_number: bond_bifur_perf_0011
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口
    steps:
        S1.服务端劫持启动iperf，队列数配成8，有预期结果E1
        S2.客户端劫持iperf进行64k包长8并发打流，有预期结果E2
    results:
        E1.启动成功
        E2.性能不低于4096包长8并发
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口")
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

        self.tperf_os = self.server.demo_path["tperf_os"]

    def test_bond_bifur_perf_0011(self):
        self.server_knet_conf["proto_stack"]["max_worker_num"] = 8
        self.server_knet_conf["dpdk"]["queue_num"] = 8
        self.server_knet_conf["dpdk"]["core_list_global"] = "16-23"

        perf_list = []
        for pkt_len in [4096, 65535]:
            self.info("S1.客户端劫持iperf进行64k包长8并发打流，有预期结果E1")
            client_cmd = f"taskset -c 16-25 iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l {pkt_len} -P 8 --cport 33350"
            perf = self.iperf_benchmark(self.server_channel, self.client_channel, client_cmd, 8)
            perf_list.append(perf)

        self.info("E1.性能不低于4096包长8并发")
        self.assert_that(perf_list[1]).is_greater_than(perf_list[0])

        perf_list = []
        for pkt_len in [4096, 65535]:
            self.info("S2.客户端劫持tperf_os进行64k包长8并发打流，有预期结果E2")
            server_cmd = (f"taskset -c 8-15 env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.tperf_os} -s "
                          f"-l {self.bond_server_ip} -p {self.server_port} -n 8 -S 8")
            client_cmd = (f"taskset -c 16-31 {self.tperf_os} -l {self.bond_client_ip} -c {self.bond_server_ip} -p {self.server_port} -m {pkt_len} "
                          f"-n 8 -N 8 -S 16 -t write -d 31")

            perf = self.tperf_benchmark(self.server_channel, self.client_channel, server_cmd, client_cmd)
            perf_list.append(perf)

        self.info("E2.性能不低于4096包长8并发")
        self.assert_that(perf_list[1]).is_greater_than(perf_list[0])

    def iperf_benchmark(self, server_channel: KnetChannel, client_channel: KnetChannel, client_cmd, p):
        # 修改配置文件
        server_channel.knet_set_config(self.server_knet_conf)

        self.info("S1.服务端劫持启动iperf，队列数配成8，有预期结果E1")
        cmd = f"taskset -c 5-15 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 --bind {self.bond_server_ip} -p {self.server_port}"
        buff = server_channel.knet_channel_start_process(cmd, expect_output="Server listening")
        
        self.info("E1.启动成功")
        self.assert_that(buff).is_not_equal_to("")

        # 客户端打流
        client_channel.knet_send_cmd(client_cmd)
        buff = client_channel.knet_recv_output(special_end="iperf Done.", wait_time=30)

        # 关闭服务端
        server_channel.knet_channel_stop_process()

        # 获取打流性能平均值
        avg_perf = server_channel.get_iperf3_performance(buff, p)
        return avg_perf

    def tperf_benchmark(self, server_channel: KnetChannel, client_channel: KnetChannel, server_cmd, client_cmd):
        # 修改配置文件
        server_channel.knet_set_config(self.server_knet_conf)
        
        self.info("S3.服务端劫持启动tperf_os，队列数配成8，有预期结果E3")
        buff = server_channel.knet_channel_start_process(server_cmd, expect_output="Listening on", wait_time=10)
        self.assert_that(buff).is_not_equal_to("")

        # 客户端打流
        client_channel.knet_send_cmd(client_cmd)
        buff = client_channel.knet_recv_output(wait_time=40)

        # 关闭服务端
        server_channel.knet_channel_stop_process()

        # 获取打流性能平均值
        avg_perf = server_channel.get_tperf_performance(buff)
        return avg_perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

