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


class TestKnetMuti019(BaseTestCase):
    """
    description:物理机场景，多进程功能验证
    test_case_name: 物理机场景，多进程功能验证
    test_case_number: knet_muti_019
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.物理机中，knet配置文件中网卡队列数为3，使能多进程，有预期结果E1
        S2.启动knet_mp_daemon的主进程，有预期结果E2
        S3.启动从进程1，使用client打流，有预期结果E3
        S4.关闭主进程及从进程，有预期结果E4
        S5.启动主进程，从进程1，2，使用client进行打流，有预期结果E5
        S6.增加启动从进程3，启动client打流，有预期结果E6
        S7.杀掉server2，有预期结果E7
        S8.杀掉剩余两个从进程，查看结果，有预期结果E8
        S9.再次启动3个从进程，使用客户端打流，查看结果，有预期结果E9
    results:
        E1.配置成功
        E2.主进程启动成功
        E3.从进程启动成功，打流数据正常
        E4.关闭成功
        E5.server1和client1，server2和client2通信正常，流量正常
        E6.从进程3启动正常，3组通信正常，流量正常
        E7.只有从进程2无法通信，其余两组通信正常
        E8.正常杀掉从进程，三组流量不通
        E9.重新启动正常，流量正常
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
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.log_path = self.server_channel.knet_log_path

        self.server_numa = f"{self.server_channel.int_info.numaMin}-{self.server_channel.int_info.numaMax}"

    def test_knet_muti_019(self):
        self.info("S1.物理机中，knet配置文件中网卡队列数为3，使能多进程，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 3
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 105984
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1,2,3"
        self.knet_comm_conf["dpdk"]["queue_num"] = 3

        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet_mp_daemon的主进程，有预期结果E2")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        pids, _ = self.server_channel.get_process_pid("knet_mp_daemon")

        self.info("E2.主进程启动成功")
        self.assert_that(len(pids)).is_equal_to(1)

        self.info("S3.启动从进程1，使用client打流，有预期结果E3")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        perf = self.start_redis_benchmark_and_get_perf("set", self.redis_port)

        self.info("E3.从进程启动成功，打流数据正常")
        self.assert_that(ret).is_not_equal_to("")
        self.assert_that(perf).is_greater_than(10000)

        self.info("S4.关闭主进程及从进程，有预期结果E4")
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(3)
        self.server_channel.knet_send_cmd("")
        self.server_channel.knet_recv_output()

        self.info("E4.关闭成功")
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)
        pids, _ = self.server_channel.get_process_pid("knet_mp_daemon")
        self.assert_that(len(pids)).is_equal_to(0)

        # tcp链接不通
        self.remote_tcp_port_down(self.redis_port)

        self.info("S5.启动主进程，从进程1，2，使用client进行打流，有预期结果E5")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.server_numa, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, task_set=self.server_numa, redis_port=self.redis_port + 1)
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        perf1 = self.start_redis_benchmark_and_get_perf("set", self.redis_port)
        perf2 = self.start_redis_benchmark_and_get_perf("set", self.redis_port + 1)

        self.info("E5.server1和client1，server2和client2通信正常，流量正常")
        self.assert_that(perf1).is_greater_than(10000)
        self.assert_that(perf2).is_greater_than(10000)

        self.info("S6.增加启动从进程3，启动client打流，有预期结果E6")
        ret = self.server_channel3.knet_start_redis_server(self.redis_ip, task_set=self.server_numa, redis_port=self.redis_port + 2)
        self.assert_that(ret).is_not_equal_to("")
        perf = self.start_redis_benchmark_and_get_perf("set", self.redis_port + 2)

        self.info("E6.从进程3启动正常，3组通信正常，流量正常")
        self.assert_that(perf).is_greater_than(10000)

        self.info("S7.杀掉server2，有预期结果E7")
        self.server_channel2.knet_channel_stop_process()
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(2)

        self.info("E7.只有从进程2无法通信，其余两组通信正常")
        self.client_channel.knet_send_cmd(f"nc -w 5 -zv {self.redis_ip} {self.redis_port}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("Connected to")

        self.remote_tcp_port_down(self.redis_port + 1)

        self.client_channel.knet_send_cmd(f"nc -w 5 -zv {self.redis_ip} {self.redis_port + 2}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("Connected to")

        self.info("S8.杀掉剩余两个从进程，查看结果，有预期结果E8")
        self.server_channel.knet_channel_stop_process()
        self.server_channel3.knet_channel_stop_process()
        time.sleep(2)
        pids, _ = self.server_channel2.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)

        self.info("E8.正常杀掉从进程，三组流量不通")
        self.remote_tcp_port_down(self.redis_port)
        self.remote_tcp_port_down(self.redis_port + 1)
        self.remote_tcp_port_down(self.redis_port + 2)

        self.info("S9.再次启动3个从进程，使用客户端打流，查看结果，有预期结果E9")
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.server_numa, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, task_set=self.server_numa, redis_port=self.redis_port + 1)
        ret3 = self.server_channel3.knet_start_redis_server(self.redis_ip, task_set=self.server_numa, redis_port=self.redis_port + 2)

        self.info("E9.重新启动正常，流量正常")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")
        self.assert_that(ret3).is_not_equal_to("")
        for port in [self.redis_port, self.redis_port + 1, self.redis_port + 2]:
            perf = self.start_redis_benchmark_and_get_perf("set", port)
            self.assert_that(perf).is_greater_than(10000)

    def start_redis_benchmark_and_get_perf(self, t, port):
        # 打流-c 1000 -n 10000000 -r 1000000
        ret = self.client_channel.knet_redis_flushall(self.redis_ip, port)
        self.assert_that(ret).is_equal_to(0)

        self.client_channel.knet_start_redis_benchmark(self.redis_ip, 
                                                       t=t, 
                                                       c=1000, 
                                                       n=100000, 
                                                       r=100000, 
                                                       redis_port=port)
        time.sleep(15)
        ret = self.client_channel.knet_recv_output(wait_time=20)
        perf = self.client_channel.get_redis_performance(ret)
        return perf

    def remote_tcp_port_down(self, port):
        self.client_channel.knet_send_cmd(f"nc -w 5 -zv {self.redis_ip} {port}")
        ret = self.client_channel.knet_recv_output()
        if "TIMEOUT" not in ret and "Connection refused" not in ret:
            self.client_channel.knet_print_failed(ret)
            self.assert_that(0).is_equal_to(1)

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
