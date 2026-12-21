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
from conftest import KnetKillCluster


class TestKnetKill006(BaseTestCase):
    """
    description:redis集群模式下，加knet劫持启动redis业务，收到SIGINT (2)信号
    test_case_name: redis集群模式下，加knet劫持启动redis业务，收到SIGINT (2)信号
    test_case_number: knet_kill_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.redis集群模式下，加knet劫持启动redis业务，有预期结果E1
        S2.打流时，收到SIGTERM (15)：pkill -15 进程名，有预期结果E2
        S3.再次启动redis，有预期结果E3
        S4.客户端打流 -c 500 -n 10000000 -r 100000 -t set --threads 15，有预期结果E4
        S5.再次打流时，收到SIGINT (2)信号：Ctrl + C；kill -2/kill -SIGINT 进程id，有预期结果E5
    results:
        E1.启动成功
        E2.服务端和客户端成功断链，再次打流流量不通
        E3.启动成功
        E4.流量正常
        E5.服务端和客户端成功断链，再次打流流量不通
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已搭建好测试场景")
        self.info("P2.虚机等网络相关已配置完成，可以ping通")
        self.info("P3.k-net加速包等都配置完成")
        self.vm1, self.vm2, self.vm3, self.vm4, self.vm5, self.vm6, self.client = init_env

        self.vm1_channel = KnetChannel(self.vm1)
        self.client_channel = KnetChannel(self.client)

    def test_knet_kill_006(self):
        self.info("S1.redis集群模式下，加knet劫持启动redis业务，有预期结果E1")
        for channel in (self.vm1, self.vm2, self.vm3, self.vm4, self.vm5, self.vm6):
            ret = self.client_channel.test_remote_tcp_port(channel.int_info.ip, channel.redis_port)
            self.info("E1.启动成功")
            self.assert_that(ret).is_equal_to(0)

        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        self.vm1_channel.redis_pid = pids[0]

        self.info("S2.打流时，收到SIGTERM (15)：pkill -15 进程名，有预期结果E2")
        result = KnetKillCluster.kill_process_when_run_benchmark(self.client_channel,
                                                                 self.vm1_channel,
                                                                 self.vm1_channel.redis_pid, 
                                                                 15)

        self.info("E2.服务端和客户端成功断链，再次打流流量不通")
        self.assert_that(result).is_equal_to(0)

        self.info("S3.再次启动redis，有预期结果E3")
        KnetKillCluster.start_redis_master(self.vm1)
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        self.vm1_channel.redis_pid = pids[0]

        self.info("E3.启动成功")
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)

        self.info("S4.客户端打流 -c 500 -n 10000000 -r 100000 -t set --threads 15，有预期结果E4")
        self.client_channel.knet_start_redis_benchmark(self.vm1_channel.int_info.ip, t="set", c=500, n=10000000, r=100000)

        self.info("E4.流量正常")
        time.sleep(10)
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(10000)

        self.info("S5.再次打流时，收到SIGINT (2)信号：Ctrl + C；kill -2/kill -SIGINT 进程id，有预期结果E5")
        result = KnetKillCluster.kill_process_when_run_benchmark(self.client_channel,
                                                                 self.vm1_channel,
                                                                 self.vm1_channel.redis_pid, 
                                                                 2)

        self.info("E5.服务端和客户端成功断链，再次打流流量不通")
        self.assert_that(result).is_equal_to(0)

    def teardown_method(self):
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        if len(pids) == 0:
            KnetKillCluster.start_redis_master(self.vm1)

        self.vm1_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
