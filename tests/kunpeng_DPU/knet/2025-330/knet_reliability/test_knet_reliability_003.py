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


class TestKnetReliability003(BaseTestCase):
    """
    description:反复使用k-net加速库跑redis性能
    test_case_name: 反复使用k-net加速库跑redis性能
    test_case_number: knet_reliability_003
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.redis（单例模式），k-net加速包等都配置完成
    steps:
        S1.server端进入 redis安装目录下的 /src文件,执行./redis-server ../redis.conf &，server的端口号可在redis.conf中修改
        S2.client端进入redis 安装目录下的 /src文件，执行./redis-benchmark -h 9S0.9S0.4S9.106 -p 6379 -c 1000 -n 10000000 -r 10000000 -t set,get --threads 20，-h为对端ip，-p为端口号，--threads 参数可根据实际情况修改，得到最优性能
        S3.在业务流完成后继续跑相同业务，持续100次,观察每次跑的业务流数据，内存/cpu资源消耗，日志等情况
    results:
        E1.server端可正常执行，无报错，处于待链接状态
        E2.client端连入 redis，得出数据
        E3.多次跑业务流过程中性能无下降，内存/cpu/存储资源消耗正常，日志无异常报错，文件不会过大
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

        self.run_time = self.server.run_time

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.task_set = f"{numa_min}-{numa_max}"

    def test_knet_reliability_003(self):
        self.info("S1.server端进入 redis安装目录下的 /src文件,执行./redis-server ../redis.conf &，server的端口号可在redis.conf中修改")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.task_set, redis_port=self.redis_port)

        self.info("E1.server端可正常执行，无报错，处于待链接状态")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.client端进入redis 安装目录下的 /src文件，执行./redis-benchmark -h 9S0.9S0.4S9.106 -p 6379 -c 1000 -n 10000000 -r 10000000 -t set,get --threads 20，-h为对端ip，-p为端口号，--threads 参数可根据实际情况修改，得到最优性能")
        perf1 = KnetReliability.redis_benchmark_get_perf(self.client_channel, self.redis_ip, self.redis_port)

        self.info("E2.client端连入 redis，得出数据")
        self.assert_that(perf1).is_greater_than(100000)

        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        time.sleep(2)
        cpu_usage1, mem_usage1 = self.server_channel2.get_process_cpu_and_mem_usage(pids[0])

        self.info("S3.在业务流完成后继续跑相同业务，持续100次,观察每次跑的业务流数据，内存/cpu资源消耗，日志等情况")
        # 根据实际情况跑对应次数
        for i in range(self.run_time):
            self.server_channel.knet_print(f"用例KnetReliability003执行次数: {i}/{self.run_time}")
            perf = KnetReliability.redis_benchmark_get_perf(self.client_channel, self.redis_ip, self.redis_port, task_set="0-15")
            time.sleep(2)

        self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        time.sleep(3)
        cpu_usage, mem_usage = self.server_channel2.get_process_cpu_and_mem_usage(pids[0])

        self.info("E3.多次跑业务流过程中性能无下降，内存/cpu/存储资源消耗正常，日志无异常报错，文件不会过大")
        self.assert_that(perf).is_greater_than(perf1 * 0.9)
        self.assert_that(cpu_usage).is_less_than(201)     # 单核情况cpu占用率小于等于200%
        self.assert_that(mem_usage * 0.9).is_less_than(mem_usage1)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
