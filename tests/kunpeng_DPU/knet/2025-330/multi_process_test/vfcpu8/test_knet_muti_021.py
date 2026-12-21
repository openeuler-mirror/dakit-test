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


class TestKnetMuti021(BaseTestCase):
    """
    description:虚拟机场景 CPU2 网卡队列1 启动单进程正常，启动第2个从进程失败
    test_case_name: 虚拟机场景 CPU2 网卡队列1 启动单进程正常，启动第2个从进程失败
    test_case_number: knet_muti_021
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.knet配置文件中网卡队列数为1，有预期结果E1
        S2.启动knet_mp_daemon的主进程，有预期结果E2
        S3.启动一个从进程，有预期结果E3
        S4.客户端进行打流，有预期结果E4
        S5.重启从进程，有预期结果E5
        S6.客户端进行打流，有预期结果E6
        S7.再次启动一个从进程，有预期结果E7
    results:
        E1.配置成功
        E2.主进程启动成功
        E3.从进程启动成功
        E4.打流数据达标
        E5.从进程启动成功
        E6.打流数据达标
        E7.从进程启动失败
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

        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.log_path = self.server_channel.knet_log_path

        self.server_numa_min = self.server_channel.int_info.numaMin

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_task_set1 = f"{numa_min}-{numa_max}"
        self.client_task_set1 = "0-31"

        self.platform = self.server.plateform

    def test_knet_muti_021(self):
        self.info("S1.knet配置文件中网卡队列数为1，有预期结果E1")
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet_mp_daemon的主进程，有预期结果E2")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        pids, _ = self.server_channel.get_process_pid("knet")
        self.server_channel.knet_get_log_info()

        self.info("E2.主进程启动成功")
        self.assert_that(len(pids)).is_equal_to(1)

        self.info("S3.启动一个从进程，有预期结果E3")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E3.从进程启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端进行打流，有预期结果E4")
        perf1 = self.start_redis_benchmark_and_get_perf("set", self.redis_port)
        perf2 = self.start_redis_benchmark_and_get_perf("get", self.redis_port)

        self.info("E4.打流数据达标")
        self.assert_that(perf1).is_greater_than(redis_performance_baseline[self.platform]["set"])
        self.assert_that(perf2).is_greater_than(redis_performance_baseline[self.platform]["get"])

        self.info("S5.重启从进程，有预期结果E5")
        self.server_channel.knet_channel_stop_process()
        pids, _ = self.server_channel.get_process_pid("redis-server")
        self.assert_that(len(pids)).is_equal_to(0)
        time.sleep(1)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E5.从进程启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S6.客户端进行打流，有预期结果E6")
        perf1 = self.start_redis_benchmark_and_get_perf("set", self.redis_port)
        perf2 = self.start_redis_benchmark_and_get_perf("get", self.redis_port)

        self.info("E6.打流数据达标")
        self.assert_that(perf1).is_greater_than(redis_performance_baseline[self.platform]["set"])
        self.assert_that(perf2).is_greater_than(redis_performance_baseline[self.platform]["get"])

        self.info("S7.再次启动一个从进程，有预期结果E7")
        ret = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E7.从进程启动失败")
        self.assert_that(ret).is_equal_to("")
        ret = self.server_channel2.knet_get_log_info()
        self.assert_that(ret).contains("Get queue id failed")

    def start_redis_benchmark_and_get_perf(self, t, port):
        # 打流-c 1000 -n 100000000 -r 10000000
        ret = self.client_channel.knet_redis_flushall(self.redis_ip, port)
        self.assert_that(ret).is_equal_to(0)

        self.client_channel.knet_start_redis_benchmark(self.redis_ip, 
                                                       t=t,
                                                       c=1000,
                                                       n=10000000,
                                                       r=100000,
                                                       task_set=self.client_task_set1,
                                                       redis_port=port)
        time.sleep(30)
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(0)
        return perf

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill redis-server")
        time.sleep(2)
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
