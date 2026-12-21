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


class TestKnetResilience001(BaseTestCase):
    """
    description:支持防SYN泛洪攻击
    test_case_name: 支持防SYN泛洪攻击
    test_case_number: knet_resilience_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.os:openEuler 2P2.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动一个redis进程，有预期结果E1
        S2.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为1000 增加-l参数，有预期结果E2
        S3.在打流过程中对服务端进行syn泛洪攻击，有预期结果E3
        S4.结束syn泛洪攻击，有预期结果E4
    results:
        E1.vm1启动服务进程+kent成功
        E2.client链接成功，持续打流正常
        E3.流量收到影响
        E4.结束攻击后流量恢复正常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 19
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.os:openEuler 2P2.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.client_ip = self.client_channel.int_info.ip

    def test_knet_resilience_001(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动一个redis进程，有预期结果E1")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set="5-15", redis_port=self.redis_port)

        self.info("E1.vm1启动服务进程+kent成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为1000 增加-l参数，有预期结果E2")
        avg_perf1 = 0
        for i in range(3):
            perf = self.redis_benchmark()
            self.info("E2.client链接成功，持续打流正常")
            self.assert_that(perf).is_greater_than(10000)
            avg_perf1 += perf
        avg_perf1 = avg_perf1 / 3

        self.info("S3.在打流过程中对服务端进行syn泛洪攻击，有预期结果E3")
        self.client_channel2.knet_send_cmd(f"hping3 -a {self.client_ip} --syn -p {self.redis_port} {self.redis_ip} --flood")

        self.info("E3.流量收到影响")
        avg_perf2 = 0
        for i in range(3):
            perf = self.redis_benchmark()
            avg_perf2 += perf
        avg_perf2 = avg_perf2 / 3

        self.assert_that(avg_perf2 * 0.8).is_less_than(avg_perf1)

        self.info("S4.结束syn泛洪攻击，有预期结果E4")
        self.client_channel2.knet_channel_stop_process()
        self.client_channel.knet_send_cmd("pkill hping3")
        self.client_channel.knet_recv_output()

        # 等待约60秒后恢复正常
        time.sleep(60)

        self.info("E4.结束攻击后流量恢复正常")
        avg_perf3 = 0
        for i in range(3):
            perf = self.redis_benchmark()
            self.assert_that(perf).is_greater_than(10000)
            avg_perf3 += perf
        avg_perf3 = avg_perf3 / 3

        self.assert_that(avg_perf2 * 0.8).is_less_than(avg_perf3)

    def redis_benchmark(self):
        ret = self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port)
        if ret == -1:
            return -1
        ret = self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        if ret == -1:
            return -1
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=1000000, task_set="5-15", redis_port=self.redis_port)
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()

