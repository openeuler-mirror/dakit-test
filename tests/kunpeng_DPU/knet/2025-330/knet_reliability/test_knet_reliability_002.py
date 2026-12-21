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
from conftest import KnetReliability


class TestKnetReliability002(BaseTestCase):
    """
    description:使用k-net加速库跑redis业务流的过程中，重启redis服务 性能可正常恢复
    test_case_name: 使用k-net加速库跑redis业务流的过程中，重启redis服务 性能可正常恢复
    test_case_number: knet_reliability_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.redis（单例模式），k-net加速包等都配置完成
    steps:
        S1.server端iperf3
        S2.client端iperf3打流
        S3.在业务流运行过程中 重启iperf3服务，重新跑业务流
        S4.重复步骤2-3  次数3-4次
        S5.查看性能指标，及cpu/内存/磁盘等占用以及日志情况
    results:
        E1.server端可正常执行，无报错，处于待链接状态
        E2.client端连入 iperf3，得出数据
        E3.业务流正常进行，加载k-net加速库可正常启动，性能无影响
        E4.重跑性能不下降
        E5.多次重复后性能仍然不下降，cpu/内存占用情况无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已搭建好测试场景")
        self.info("P2.虚机等网络相关已配置完成，可以ping通")
        self.info("P3.redis（单例模式），k-net加速包等都配置完成")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.task_set = f"{self.server_channel.int_info.numaMin + 1}-{self.server_channel.int_info.numaMax}"
        self.task_set2 = f"{self.client_channel.int_info.numaMin + 1}-{self.client_channel.int_info.numaMax}"

    def test_knet_reliability_002(self):
        self.info("S1.server端iperf3")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        # redis因自身软件原因内存会涨不方便观测，因此用Iperf来测试
        ret = self.server_channel.knet_start_iperf3_server(self.redis_ip, self.redis_port, task_set=self.task_set)

        self.info("E1.server端可正常执行，无报错，处于待链接状态")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.client端iperf3打流")
        perf1 = KnetReliability.iperf_benchmark_get_perf(self.client_channel, self.redis_ip, self.redis_port, task_set=self.task_set2)

        self.info("E2.client端连入 iperf3，得出数据")
        self.assert_that(perf1).is_greater_than(0)

        self.info("S3.在业务流运行过程中 重启iperf3服务，重新跑业务流")
        self.client_channel.knet_start_iperf3_benchmark(self.redis_ip, self.redis_port, task_set=self.task_set2, run_time=5, pktlen=4096, processes=8)
        time.sleep(3)
        self.server_channel.knet_channel_stop_process()
        ret = self.client_channel.knet_recv_output()
        time.sleep(2)

        ret = self.server_channel.knet_start_iperf3_server(self.redis_ip, self.redis_port, task_set=self.task_set)
        self.assert_that(ret).is_not_equal_to("")
        perf2 = KnetReliability.iperf_benchmark_get_perf(self.client_channel, self.redis_ip, self.redis_port, task_set=self.task_set2)

        self.info("E3.业务流正常进行，加载k-net加速库可正常启动，性能无影响")
        self.assert_that(perf2).is_greater_than(perf1 * 0.9)

        # 获取打流后的资源占用
        pids, _ = self.server_channel2.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(1)
        time.sleep(2)
        cpu_usage1, mem_usage1 = self.server_channel2.get_process_cpu_and_mem_usage(pids[0])

        self.info("S4.重复步骤2-3  次数3-4次")
        for i in range(3):
            self.client_channel.knet_start_iperf3_benchmark(self.redis_ip, self.redis_port, task_set=self.task_set2, run_time=5, pktlen=4096, processes=8)
            time.sleep(3)
            self.server_channel.knet_channel_stop_process()
            ret = self.client_channel.knet_recv_output()
            time.sleep(2)

            ret = self.server_channel.knet_start_iperf3_server(self.redis_ip, self.redis_port, task_set=self.task_set)
            self.assert_that(ret).is_not_equal_to("")
            perf3 = KnetReliability.iperf_benchmark_get_perf(self.client_channel, self.redis_ip, self.redis_port, task_set=self.task_set2)

            self.info("E4.重跑性能不下降")
            self.assert_that(perf3).is_greater_than(perf1 * 0.9)

            self.info("S5.查看性能指标，及cpu/内存/磁盘等占用以及日志情况")
            pids, _ = self.server_channel2.get_process_pid("iperf")
            self.assert_that(len(pids)).is_equal_to(1)
            time.sleep(3)
            cpu_usage, mem_usage = self.server_channel2.get_process_cpu_and_mem_usage(pids[0])

            self.info("E5.多次重复后性能仍然不下降，cpu/内存占用情况无异常")
            self.assert_that(cpu_usage).is_less_than(201)     # 单核情况cpu占用率小于等于200%

        time.sleep(5)
        pids, _ = self.server_channel2.get_process_pid("iperf")
        self.assert_that(len(pids)).is_equal_to(1)
        cpu_usage, mem_usage = self.server_channel2.get_process_cpu_and_mem_usage(pids[0])
        self.assert_that(mem_usage * 0.9).is_less_than(mem_usage1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
