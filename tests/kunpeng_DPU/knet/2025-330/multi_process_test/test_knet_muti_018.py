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


class TestKnetMuti018(BaseTestCase):
    """
    description:物理机场景，使用普通用户，多进程性能验证
    test_case_name: 物理机场景，使用普通用户，多进程性能验证
    test_case_number: knet_muti_018
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应物理机场景
        P4.host1和host2可通信组网正常
    steps:
        S1.切换普通用户，配置文件修改mode为1 使能多进程
        S2.使用普通用户，启动多进程主进程，以及以及2个从进程 进行set，get打流，查看性能，set测试完，客户端需要清理redis
    results:
        E1.配置成功
        E2.启动进程成功，打流结果每个进程的set大于25.55W，get大于28.7w
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境cpu为920型号，网卡为sp670/680")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应物理机场景")
        self.info("P4.host1和host2可通信组网正常")
        self.server, self.client = init_env

        self.server_root = KnetChannel(self.server)
        self.server_channel = KnetChannel(self.server, user="cap")
        self.server_channel2 = KnetChannel(self.server, user="cap")
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_root.knet_comm_conf

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.platform = self.server.plateform

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.task_set = f"{numa_min}-{numa_max}"

    def test_knet_muti_018(self):
        self.info("S1.切换普通用户，配置文件修改mode为1 使能多进程")
        # 配置使能多进程,telmetry和tcp chksum
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        self.knet_comm_conf["dpdk"]["huge_dir"] = "--huge-dir=/home/cap/hugepages"
        ret = self.server_root.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.使用普通用户，启动多进程主进程，以及以及2个从进程 进行set，get打流，查看性能，set测试完，客户端需要清理redis")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.task_set, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, task_set=self.task_set, redis_port=self.redis_port + 1)
        if ret1 == "" or ret2 == "":
            # 失败打印输出
            ret = self.server_root.knet_get_log_info()
            self.server_root.knet_print(ret)

        self.info("E2.启动进程成功，打流结果每个进程的set大于25.55W，get大于28.7w")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        # 分别对两个进程打流
        perf_set = self.start_redis_benchmark_and_get_perf("set", self.redis_port)
        perf_get = self.start_redis_benchmark_and_get_perf("get", self.redis_port)
        self.assert_that(perf_set).is_greater_than(redis_performance_baseline[self.platform]["set"])
        self.assert_that(perf_get).is_greater_than(redis_performance_baseline[self.platform]["get"])

        perf_set = self.start_redis_benchmark_and_get_perf("set", self.redis_port + 1)
        perf_get = self.start_redis_benchmark_and_get_perf("get", self.redis_port + 1)
        self.assert_that(perf_set).is_greater_than(redis_performance_baseline[self.platform]["set"])
        self.assert_that(perf_get).is_greater_than(redis_performance_baseline[self.platform]["get"])

    def start_redis_benchmark_and_get_perf(self, t, port):
        # 打流-c 1000 -n 100000000 -r 1000000
        ret = self.client_channel.knet_redis_flushall(self.redis_ip, port)
        self.assert_that(ret).is_equal_to(0)

        self.client_channel.knet_start_redis_benchmark(self.redis_ip, 
                                                       t=t, 
                                                       c=1000, 
                                                       n=10000000, 
                                                       r=1000000,
                                                       task_set=self.task_set,
                                                       redis_port=port)
        time.sleep(30)
        ret = self.client_channel.knet_recv_output(wait_time=80)
        perf = self.client_channel.get_redis_performance(ret)
        return perf

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_root.knet_channel_close()

