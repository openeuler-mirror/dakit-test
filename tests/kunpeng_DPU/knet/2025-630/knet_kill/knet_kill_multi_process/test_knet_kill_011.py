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
from conftest import KnetKillMulti


class TestKnetKill011(BaseTestCase):
    """
    description:redis多进程模式下，server1收到SIGINT (2)信号和server2收到SIGQUIT (3)信号
    test_case_name: redis多进程模式下，server1收到SIGINT (2)信号和server2收到SIGQUIT (3)信号
    test_case_number: knet_kill_011
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.k-net加速包等都配置完成
    steps:
        S1.修改knet配置文件mode为1，worknum为2，corelist为1-2，加knet劫持启动两个redis业务
        S2.打流过程中，server1收到SIGINT (2)信号信号：kill -2 进程id；Ctrl + C；server2收到SIGQUIT (3)信号：Ctrl + \；kill -3 进程id；kill -SIGQUIT 进程id
        S3.再次启动redis，收到信号SIGQUIT (3)：pkill -3 -x 进程名；pkill -3 进程名；pkill -SIGQUIT 进程名
    results:
        E1.启动成功
        E2.服务端和客户端成功断链，再次打流流量不通；server2服务端和客户端成功断链，再次打流流量不通
        E3.server1服务端和客户端成功断链，再次打流流量不通；server2服务端和客户端成功断链，再次打流流量不通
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
        self.client_channel2 = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port
        self.log_path = self.server_channel.knet_log_path

    def test_knet_kill_011(self):
        self.info("S1.修改knet配置文件mode为1，worknum为2，corelist为1-2，加knet劫持启动两个redis业务")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port, back=True)
        time.sleep(5)
        ret2 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1, back=True)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("S2.打流过程中，server1收到SIGINT (2)信号信号：kill -2 进程id；Ctrl + C；server2收到SIGQUIT (3)信号：Ctrl + \；kill -3 进程id；kill -SIGQUIT 进程id")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port+1)
        time.sleep(3)

        self.server_channel2.knet_send_cmd(f"kill -2 {pids[0]}")
        self.server_channel2.knet_send_cmd(f"kill -3 {pids[1]}")
        time.sleep(3)

        self.info("E2.服务端和客户端成功断链，再次打流流量不通；server2服务端和客户端成功断链，再次打流流量不通")
        ret1 = KnetKillMulti.check_remote_down(self.client_channel, self.redis_ip, self.redis_port)
        ret2 = KnetKillMulti.check_remote_down(self.client_channel2, self.redis_ip, self.redis_port + 1)
        self.assert_that(ret1).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(0)
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

        self.info("S3.再次启动redis，收到信号SIGQUIT (3)：pkill -3 -x 进程名；pkill -3 进程名；pkill -SIGQUIT 进程名")
        time.sleep(3)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port, back=True)
        time.sleep(5)
        ret2 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1, back=True)
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)

        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip, c=10, redis_port=self.redis_port+1)
        time.sleep(3)

        self.server_channel2.knet_send_cmd(f"kill -3 {pids[0]}")
        self.server_channel2.knet_send_cmd(f"kill -3 {pids[1]}")
        time.sleep(3)

        self.info("E3.server1服务端和客户端成功断链，再次打流流量不通；server2服务端和客户端成功断链，再次打流流量不通")
        ret1 = KnetKillMulti.check_remote_down(self.client_channel, self.redis_ip, self.redis_port)
        ret2 = KnetKillMulti.check_remote_down(self.client_channel2, self.redis_ip, self.redis_port + 1)
        self.assert_that(ret1).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(0)

        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

    def teardown_method(self):
        self.server_channel2.knet_send_cmd("pkill redis-server")
        time.sleep(1)
        self.server_channel2.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(1)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
