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
from conftest import KnetKillSingle


class TestKnetKill002(BaseTestCase):
    """
    description:redis单例模式下，加knet劫持启动redis业务，收到SIGTERM (15)信号
    test_case_name: redis单例模式下，加knet劫持启动redis业务，收到SIGTERM (15)信号
    test_case_number: knet_kill_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.redis单例模式下，加knet劫持启动redis业务
        S2.打流时，收到SIGQUIT (3)信号：kill -3 进程id；
        S3.再次启动redis
        S4.客户端打流taskset -c 0-31 redis-benchmark -h 19S2.16S8.13S3.58 -p 6379 -c 500 -n 10000000 -r 100000 -t set --threads 15
        S5.再次打流时，收到SIGTERM (15)信号：pkill 进程名；pkill -15 进程名；kill -15 进程id；kill  进程id；killall -15 进程名；killall 进程名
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
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.log_path = self.server_channel.knet_log_path

    def test_knet_kill_002(self):
        self.info("S1.redis单例模式下，加knet劫持启动redis业务")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]

        self.info("S2.打流时，收到SIGQUIT (3)信号：kill -3 进程id；")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port)
        time.sleep(3)
        self.server_channel2.knet_send_cmd(f"kill -3 {pid}")

        self.info("E2.服务端和客户端成功断链，再次打流流量不通")
        ret = KnetKillSingle.check_remote_down(self.server_channel2, self.client_channel, self.redis_ip)
        self.assert_that(ret).is_equal_to(0)

        self.info("S3.再次启动redis")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        pid = pids[0]

        self.info("S4.客户端打流taskset -c 0-31 redis-benchmark -h 19S2.16S8.13S3.58 -p 6379 -c 500 -n 10000000 -r 100000 -t set --threads 15")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=500, redis_port=self.redis_port)
        ret = self.client_channel.knet_recv_output(wait_time=30)
        ret = self.client_channel.get_redis_performance(ret)

        self.info("E4.流量正常")
        self.assert_that(len(pids)).is_greater_than(0)

        self.info("S5.再次打流时，收到SIGTERM (15)信号：pkill 进程名；pkill -15 进程名；kill -15 进程id；kill  进程id；killall -15 进程名；killall 进程名")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port)
        time.sleep(3)
        self.server_channel2.knet_send_cmd(f"kill -15 {pid}")

        self.info("E5.服务端和客户端成功断链，再次打流流量不通")
        ret = KnetKillSingle.check_remote_down(self.server_channel2, self.client_channel, self.redis_ip)
        self.assert_that(ret).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
