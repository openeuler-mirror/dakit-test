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
from conftest import redis_performance_baseline


class TestKnetMuti024(BaseTestCase):
    """
    description:虚拟机场景 CPU8 网卡队列4 启动4个从进程正常，多个从进程之间不受影响
    test_case_name: 虚拟机场景 CPU8 网卡队列4 启动4个从进程正常，多个从进程之间不受影响
    test_case_number: knet_muti_024
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.knet配置文件中网卡队列数为4，有预期结果E1
        S2.启动knet_mp_daemon的主进程，有预期结果E2
        S3.启动第一个从进程，有预期结果E3
        S4.客户端对从进程进行打流，有预期结果E4
        S5.启动第2-4个从进程server2-4，客户端进行打流，查看结果，有预期结果E5
        S6.杀掉第2-3个从进程server2，server3，查看结果，有预期结果E6
        S7.启动第3个从进程server3，客户端进行打流，查看结果，有预期结果E7
        S8.启动第2个从进程server2，客户端进行打流，查看结果，有预期结果E8
        S9.杀掉2-4个从进程server2-4，查看结果，有预期结果E9
        S10.启动第3个从进程server3，客户端进行打流，查看结果，有预期结果E10
    results:
        E1.配置成功
        E2.主进程启动成功
        E3.第一个从进程启动成功
        E4.打流正常
        E5.2-4启动进程成功，客户端打流成功
        E6.2-3对应进程被杀掉，客户端通信失败，1和4进程流量不受影响
        E7.3进程启动成功，客户端打流成功
        E8.2进程启动成功，客户端打流成功
        E9.2-4进程被杀掉，客户端通信失败，1进程流量不受影响
        E10.3进程启动成功，客户端打流成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.配置好相关用户态协议栈")
        self.info("P2.配置好redis服务，相关组网已搭建完成")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.log_path = self.server_channel.knet_log_path

        self.server_numa_min = self.server_channel.int_info.numaMin

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set1 = f"{numa_min}-{numa_max}"

        self.platform = self.server.plateform

    def test_knet_muti_024(self):
        self.info("S1.knet配置文件中网卡队列数为4，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 4
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2,3,4"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet_mp_daemon的主进程，有预期结果E2")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        pids, _ = self.server_channel2.get_process_pid("knet_mp_daemon")

        self.info("E2.主进程启动成功")
        self.assert_that(len(pids)).is_equal_to(1)

        self.info("S3.启动第一个从进程，有预期结果E3")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port, back=True)

        self.info("E3.第一个从进程启动成功")
        self.assert_that(ret1).contains("Ready to accept")

        self.info("S4.客户端对从进程进行打流，有预期结果E4")
        perf1 = self.start_redis_benchmark("set", self.redis_port, c=100, n=100000, r=100000)

        self.info("E4.打流正常")
        self.assert_that(perf1).is_greater_than(10000)

        self.info("S5.启动第2-4个从进程server2-4，客户端进行打流，查看结果，有预期结果E5")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1, back=True)
        self.assert_that(ret1).is_not_equal_to("")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 2, back=True)
        self.assert_that(ret1).is_not_equal_to("")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 3, back=True)
        self.assert_that(ret1).is_not_equal_to("")

        self.info("E5.2-4启动进程成功，客户端打流成功")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(4)
        perf1 = self.start_redis_benchmark("set", self.redis_port, c=100, n=100000, r=100000)
        perf2 = self.start_redis_benchmark("set", self.redis_port + 1, c=100, n=100000, r=100000)
        perf3 = self.start_redis_benchmark("set", self.redis_port + 2, c=100, n=100000, r=100000)
        perf4 = self.start_redis_benchmark("set", self.redis_port + 3, c=100, n=100000, r=100000)
        self.assert_that(perf1).is_greater_than(10000)
        self.assert_that(perf2).is_greater_than(10000)
        self.assert_that(perf3).is_greater_than(10000)
        self.assert_that(perf4).is_greater_than(10000)

        self.info("S6.杀掉第2-3个从进程server2，server3，查看结果，有预期结果E6")
        self.server_channel2.knet_send_cmd(f"pkill -f 'redis-server {self.redis_ip}:{self.redis_port + 1}'")
        self.server_channel2.knet_send_cmd(f"pkill -f 'redis-server {self.redis_ip}:{self.redis_port + 2}'")
        time.sleep(3)
        self.server_channel.knet_recv_output()
        time.sleep(3)

        self.info("E6.2-3对应进程被杀掉，客户端通信失败，1和4进程流量不受影响")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port)).is_equal_to(0)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port + 1)).is_equal_to(-1)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port + 2)).is_equal_to(-1)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port + 3)).is_equal_to(0)

        self.info("S7.启动第3个从进程server3，客户端进行打流，查看结果，有预期结果E7")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 2, back=True)

        self.info("E7.3进程启动成功，客户端打流成功")
        self.assert_that(ret1).is_not_equal_to("")
        perf2 = self.start_redis_benchmark("set", self.redis_port + 2, c=100, n=100000, r=100000)
        self.assert_that(perf2).is_greater_than(10000)

        self.info("S8.启动第2个从进程server2，客户端进行打流，查看结果，有预期结果E8")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1, back=True)

        self.info("E8.重启进程成功")
        self.assert_that(ret1).is_not_equal_to("")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(4)

        self.info("S9.杀掉2-4个从进程server2-4，查看结果，有预期结果E9")
        self.server_channel2.knet_send_cmd(f"pkill -f 'redis-server {self.redis_ip}:{self.redis_port + 1}'")
        self.server_channel2.knet_send_cmd(f"pkill -f 'redis-server {self.redis_ip}:{self.redis_port + 2}'")
        self.server_channel2.knet_send_cmd(f"pkill -f 'redis-server {self.redis_ip}:{self.redis_port + 3}'")
        time.sleep(3)
        self.server_channel.knet_recv_output()
        time.sleep(3)

        self.info("E9.2-4进程被杀掉，客户端通信失败，1进程流量不受影响")
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(1)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port)).is_equal_to(0)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port + 1)).is_equal_to(-1)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port + 2)).is_equal_to(-1)
        self.assert_that(self.client_channel.test_remote_tcp_port(self.redis_ip, self.redis_port + 3)).is_equal_to(-1)

        self.info("S10.启动第3个从进程server3，客户端进行打流，查看结果，有预期结果E10")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 2, back=True)

        self.info("E10.3进程启动成功，客户端打流成功")
        self.assert_that(ret1).is_not_equal_to("")
        perf3 = self.start_redis_benchmark("set", self.redis_port + 2, c=100, n=100000, r=100000)
        self.assert_that(perf3).is_greater_than(10000)

    def start_redis_benchmark(self, run_type, port, c=1000, n=10000000, r=10000000):
        self.client_channel.knet_redis_flushall(self.redis_ip, port)
        self.client_channel.knet_start_redis_benchmark(self.redis_ip,
                                                       t=run_type,
                                                       c=c, 
                                                       n=n,
                                                       r=r,
                                                       task_set=self.client_task_set1,
                                                       redis_port=port)
        time.sleep(30)
        ret = self.client_channel.knet_recv_output(wait_time=20)
        perf1 = self.client_channel.get_redis_performance(ret)
        return perf1

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        time.sleep(2)
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
