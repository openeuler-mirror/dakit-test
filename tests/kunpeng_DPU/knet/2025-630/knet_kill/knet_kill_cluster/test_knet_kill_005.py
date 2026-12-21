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


class TestKnetKill005(BaseTestCase):
    """
    description:redis集群模式下，加knet劫持启动redis业务，收到SIGQUIT (3)SIGINT (2)SIGTERM (15)信号
    test_case_name: redis集群模式下，加knet劫持启动redis业务，收到SIGQUIT (3)SIGINT (2)SIGTERM (15)信号
    test_case_number: knet_kill_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.redis集群模式下，加knet劫持启动redis业务，有预期结果E1
        S2.打流时，加速主时，收到SIGQUIT (3)信号：Ctrl + \；kill -3 进程id；kill -SIGQUIT 进程id；pkill -SIGQUIT 进程名；pkill -3 进程名；pkill -3 -x 进程名，有预期结果E2
        S3.打流时，加速从时，收到SIGINT (2)信号：Ctrl + C；kill -2 进程id；kill -SIGINT 进程id；pkill -2 进程名；pkill -SIGINT 进程名，有预期结果E3
        S4.打流时，加速从时，收到SIGTERM (15)信号：pkill 进程名；pkill -15 进程名；kill -15 进程id；kill  进程id；killall -15 进程名；killall 进程，有预期结果E4
    results:
        E1.启动成功
        E2.服务端和客户端成功断链，再次打流流量不通
        E3.服务端和客户端成功断链，再次打流流量不通
        E4.服务端和客户端成功断链，再次打流流量不通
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
        self.vm4_channel = KnetChannel(self.vm4)
        self.client_channel = KnetChannel(self.client)

    def test_knet_kill_005(self):
        self.info("S1.redis集群模式下，加knet劫持启动redis业务，有预期结果E1")
        for channel in (self.vm1, self.vm2, self.vm3, self.vm4, self.vm5, self.vm6):
            ret = self.client_channel.test_remote_tcp_port(channel.int_info.ip, channel.redis_port)
            self.info("E1.启动成功")
            self.assert_that(ret).is_equal_to(0)

        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        self.vm1_channel.redis_pid = pids[0]

        pids, _ = self.vm4_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        self.vm4_channel.redis_pid = pids[0]

        self.info("S2.打流时，加速主时，收到SIGQUIT (3)信号：Ctrl + \；kill -3 进程id；kill -SIGQUIT 进程id；pkill -SIGQUIT 进程名；pkill -3 进程名；pkill -3 -x 进程名，有预期结果E2")
        result = KnetKillCluster.kill_process_when_run_benchmark(self.client_channel,
                                                                 self.vm1_channel,
                                                                 self.vm1_channel.redis_pid, 
                                                                 3)

        self.info("E2.服务端和客户端成功断链，再次打流流量不通")
        self.assert_that(result).is_equal_to(0)

        KnetKillCluster.start_redis_master(self.vm1)

        self.info("S3.打流时，加速从时，收到SIGINT (2)信号：Ctrl + C；kill -2 进程id；kill -SIGINT 进程id；pkill -2 进程名；pkill -SIGINT 进程名，有预期结果E3")
        result = KnetKillCluster.kill_process_when_run_benchmark(self.client_channel,
                                                                 self.vm4_channel,
                                                                 self.vm4_channel.redis_pid, 
                                                                 2)

        self.info("E3.服务端和客户端成功断链，再次打流流量不通")
        self.assert_that(result).is_equal_to(0)

        KnetKillCluster.start_redis_master(self.vm4)

        self.info("S4.打流时，加速从时，收到SIGTERM (15)信号：pkill 进程名；pkill -15 进程名；kill -15 进程id；kill  进程id；killall -15 进程名；killall 进程，有预期结果E4")
        pids, _ = self.vm4_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        self.vm4_channel.redis_pid = pids[0]
        result = KnetKillCluster.kill_process_when_run_benchmark(self.client_channel,
                                                                 self.vm4_channel,
                                                                 self.vm4_channel.redis_pid, 
                                                                 15)

        self.info("E4.服务端和客户端成功断链，再次打流流量不通")
        self.assert_that(result).is_equal_to(0)

        KnetKillCluster.start_redis_master(self.vm4)

    def teardown_method(self):
        pids, _ = self.vm1_channel.get_process_pid("redis-server")
        if len(pids) == 0:
            KnetKillCluster.start_redis_master(self.vm1)

        pids, _ = self.vm4_channel.get_process_pid("redis-server")
        if len(pids) == 0:
            KnetKillCluster.start_redis_master(self.vm4)

        self.vm1_channel.knet_channel_close()
        self.vm4_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
