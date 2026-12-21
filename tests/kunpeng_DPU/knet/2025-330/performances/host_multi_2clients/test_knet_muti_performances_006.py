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


class TestKnetMutiPerformances006(BaseTestCase):
    """
    description:物理机场景，多进程进程数为2，连接数10000 性能测试
    test_case_name: 物理机场景，多进程进程数为2，连接数10000 性能测试
    test_case_number: knet_muti_performances_006
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.host1和host2可通信组网正常
    steps:
        S1.host1作为server端，使用k-net加速启动服务进程
        S2.host2作为client端，发起10000个连接进行性能测试
    results:
        E1.启动服务进程+kent成功
        E2.成功建立10000个连接并完成性能测试
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 26
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境cpu为920型号，网卡为sp670/680")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.host1和host2可通信组网正常")
        self.server, self.client = init_env
        # 虚机环境
        self.assert_that(self.server.is_vm).is_equal_to(False)

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 100000
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 10240
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 4096
        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 4096
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.server_channel2.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")
        self.client_channel2.knet_send_cmd("ulimit -n 51026")

        # 测试参数配置
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        middle = (numa_max - numa_min) // 2
        self.server_task_set1 = f"{numa_min}-{middle}"
        self.server_task_set2 = f"{middle + 1}-{numa_max}"

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        middle = (numa_max - numa_min) // 2
        self.client_task_set1 = f"{numa_min}-{middle}"
        self.client_task_set2 = f"{middle + 1}-{numa_max}"

    def test_knet_muti_performances_006(self):
        self.info("S1.host1作为server端，使用k-net加速启动服务进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip,
                                                           task_set=self.server_task_set1,
                                                           redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip,
                                                            task_set=self.server_task_set2,
                                                            redis_port=self.redis_port + 1)

        self.info("E1.启动服务进程+kent成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.host2作为client端，发起10000个连接进行性能测试")
        self.start_redis_benchmark("get")
        time.sleep(30)

        self.info("E2.成功建立10000个连接并完成性能测试")
        buff = self.client_channel.knet_recv_output(wait_time=60)
        get_perf1 = self.client_channel.get_redis_performance(buff)
        self.assert_that(get_perf1).is_greater_than(0)
        buff = self.client_channel2.knet_recv_output(wait_time=60)
        get_perf2 = self.client_channel2.get_redis_performance(buff)
        self.assert_that(get_perf2).is_greater_than(0)

        # 再测试set
        self.start_redis_benchmark("set")
        time.sleep(30)

        buff = self.client_channel.knet_recv_output(wait_time=60)
        set_perf1 = self.client_channel.get_redis_performance(buff)
        self.assert_that(set_perf1).is_greater_than(0)
        buff = self.client_channel2.knet_recv_output(wait_time=60)
        set_perf2 = self.client_channel2.get_redis_performance(buff)
        self.assert_that(set_perf2).is_greater_than(0)

        # 可正常获取进程set数据
        self.assert_that(154000.00).is_less_than((float(get_perf1) + float(get_perf2)) / 2)
        # 可正常获取进程get数据
        self.assert_that(176000.00).is_less_than((float(set_perf1) + float(set_perf2)) / 2)

    def start_redis_benchmark(self, run_type):
        self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        self.client_channel2.knet_redis_flushall(self.redis_ip, self.redis_port + 1)
        self.client_channel.knet_start_redis_benchmark(self.redis_ip,
                                                       t=run_type,
                                                       c=10000, 
                                                       n=10000000,
                                                       r=100000,
                                                       task_set=self.client_task_set1,
                                                       redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip,
                                                       t=run_type,
                                                       c=10000, 
                                                       n=10000000,
                                                       r=100000,
                                                       task_set=self.client_task_set2,
                                                       redis_port=self.redis_port + 1)

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
