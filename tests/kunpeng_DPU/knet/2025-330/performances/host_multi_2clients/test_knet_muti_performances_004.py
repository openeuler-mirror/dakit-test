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


class TestKnetMutiPerformances004(BaseTestCase):
    """
    description:物理机场景，多进程进程数为2，连接数100 性能测试
    test_case_name: 物理机场景，多进程进程数为2，连接数100 性能测试
    test_case_number: knet_muti_performances_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境信息os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.host1和host2可通信组网正常
    steps:
        S1.启动knet_daemon的主进程，然后启动2个从进程端口号为6379和6380
        S2.客户端使用redis-cli flushall 清空数据
        S3.redis-benchmark打流，-t参数为get,-c为100,-n为10000000,-r为1000000，查看结果
    results:
        E1.主进程启动成功，主进程启动成功，两个从进程启动成功
        E2.清除成功
        E3.打流正常,性能高于基线
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 26
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境信息os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.host1和host2可通信组网正常")
        self.server, self.client = init_env
        # 物理机环境
        self.assert_that(self.server.is_vm).is_equal_to(False)

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.server_channel2.knet_send_cmd("ulimit -HSn 535313")

        # 测试参数配置
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        middle = (numa_max - numa_min) // 2
        self.client_task_set1 = f"{numa_min}-{middle}"
        self.client_task_set2 = f"{numa_min + middle + 1}-{numa_max}"

        self.platform = self.server.plateform

        numa_min = self.server_channel.int_info.numaMin
        numa_max = self.server_channel.int_info.numaMax
        self.server_task_set = f"{numa_min}-{numa_max}"

    def test_knet_muti_performances_004(self):
        self.info("S1.启动knet_daemon的主进程，然后启动2个从进程端口号为6379和6380")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip,
                                                           task_set=self.server_task_set,
                                                           redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip,
                                                            task_set=self.server_task_set,
                                                            redis_port=self.redis_port + 1)

        self.info("E1.主进程启动成功，主进程启动成功，两个从进程启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.客户端使用redis-cli flushall 清空数据")
        ret1 = self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        ret2 = self.client_channel2.knet_redis_flushall(self.redis_ip, self.redis_port + 1)

        self.info("E2.清除成功")
        self.assert_that(ret1).is_equal_to(0)
        self.assert_that(ret2).is_equal_to(0)

        self.info("S3.redis-benchmark打流，-t参数为get,-c为100,-n为10000000,-r为1000000，查看结果")
        get_perf1, get_perf2 = self.start_redis_benchmark("get")

        self.info("E3.打流正常,性能高于基线")
        avg_get_perf = (get_perf1 + get_perf2) / 2
        self.assert_that(avg_get_perf).is_greater_than(redis_performance_baseline[self.platform]["get"])

        # 获取set性能
        set_perf1, set_perf2 = self.start_redis_benchmark("set")
        avg_set_perf = (set_perf1 + set_perf2) / 2
        self.assert_that(avg_set_perf).is_greater_than(redis_performance_baseline[self.platform]["set"])

    def start_redis_benchmark(self, run_type):
        self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        self.client_channel2.knet_redis_flushall(self.redis_ip, self.redis_port + 1)
        self.client_channel.knet_start_redis_benchmark(self.redis_ip,
                                                      t=run_type,
                                                      c=100,
                                                      n=10000000,
                                                      r=100000,
                                                      task_set=self.client_task_set1,
                                                      redis_port=self.redis_port)
        self.client_channel2.knet_start_redis_benchmark(self.redis_ip,
                                                      t=run_type,
                                                      c=100,
                                                      n=10000000,
                                                      r=100000,
                                                      task_set=self.client_task_set2,
                                                      redis_port=self.redis_port + 1)
        time.sleep(30)

        buff = self.client_channel.knet_recv_output(wait_time=60)
        perf1 = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf1).is_greater_than(0)
        buff = self.client_channel2.knet_recv_output(wait_time=60)
        perf2 = self.client_channel2.get_redis_performance(buff)
        self.assert_that(perf2).is_greater_than(0)
        return perf1, perf2

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
