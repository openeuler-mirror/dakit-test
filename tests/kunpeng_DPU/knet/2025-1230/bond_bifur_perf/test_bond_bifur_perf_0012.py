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


class TestBondBifurPerf0012(BaseTestCase):
    """
    description:32队列测试
    test_case_name: 32队列测试
    test_case_number: bond_bifur_perf_0012
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，配置流分叉32队列，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口
    steps:
        S1.服务端配置文件队列数配成32，劫持启动iperf，有预期结果E1
        S2.客户端劫持iperf进行64k包长32并发打流，有预期结果E2
    results:
        E1.启动成功
        E2.打流无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，配置流分叉32队列，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口")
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

        # 32队列64k包长因为太大，需要修改tperf 代码 include下 MBUF_POOL_SIZE 为 ( 512 << 18 ), 额外编出个单独的demo
        self.tperf_knetcozcopy = self.server.demo_path["tperf_knetcozcopy_32"]

        self.server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
        self.client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

    def test_bond_bifur_perf_0012(self):
        for knet_conf in (self.server_knet_conf, self.client_knet_conf):
            knet_conf["proto_stack"]["def_sendbuf"] = 1048576
            knet_conf["proto_stack"]["def_recvbuf"] = 1048576
            knet_conf["proto_stack"]["zcopy_sge_len"] = 4096
            # 计算公式: tperf申请了 512 << 18 的内存池, seglen = 4096的情况下, seg num应该 >= (512 << 18 / 4096 * 并发数)
            knet_conf["proto_stack"]["zcopy_sge_num"] = 1048576

            knet_conf["common"]["ctrl_vcpu_ids"] = [32]
            knet_conf["proto_stack"]["max_worker_num"] = 32
            knet_conf["dpdk"]["queue_num"] = 32
            knet_conf["dpdk"]["core_list_global"] = "0-31"
        self.server_channel.knet_set_config(self.server_knet_conf)

        self.info("S1.客户端劫持iperf进行64k包长32并发打流，有预期结果E1")
        client_cmd = f"iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l 65535 -P 32"
        perf = self.iperf_benchmark(self.server_channel, self.client_channel, client_cmd, 8)

        self.info("E1.打流无异常")
        self.assert_that(perf).is_greater_than(0)

        self.server_knet_conf["common"]["cothread_enable"] = 1
        self.server_knet_conf["common"]["zcopy_enable"] = 1
        self.client_knet_conf["common"]["cothread_enable"] = 1
        self.client_knet_conf["common"]["zcopy_enable"] = 1
        self.server_channel.knet_set_config(self.server_knet_conf)
        self.client_channel.knet_set_config(self.client_knet_conf)

        self.info("S2.客户端劫持knet_cozcopy进行64k包长32并发打流，有预期结果E2")
        server_cmd = (f"{self.tperf_knetcozcopy} -s "
                      f"-l {self.bond_server_ip} -p {self.server_port} -n 32 -S 0")
        client_cmd = (f"{self.tperf_knetcozcopy} -l {self.bond_client_ip} -c {self.bond_server_ip} -p {self.server_port} "
                      f"-m 65535 -n 32 -N 32 -S 0 -t write -d 31")

        perf = self.tperf_benchmark(self.server_channel, self.client_channel, server_cmd, client_cmd)

        self.info("E2.打流无异常")
        self.assert_that(perf).is_greater_than(0)

    def iperf_benchmark(self, server_channel: KnetChannel, client_channel: KnetChannel, client_cmd, p):
        self.info("S1.服务端配置文件队列数配成32，劫持启动iperf，有预期结果E1")
        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 --bind {self.bond_server_ip} -p {self.server_port}"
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
        self.info("S3.劫持启动knet_cozcopy，有预期结果E3")
        buff = server_channel.knet_channel_start_process(server_cmd, expect_output="Listening on", wait_time=10)
        
        self.info("E3.启动成功")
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

