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


class TestKentVfClusterPerf007(BaseTestCase):
    """
    description:集群3+3 vf直通 连接数1000 加速主
    test_case_name: 集群3+3 vf直通 连接数1000 加速主
    test_case_number: kent_vf_cluster_perf_007
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.host1作为server端，在vm1-vm3使用k-net加速启动三个主服务器进程，有预期结果E1
        S2.host1作为server端，在vm4-vm6使用k-net加速启动三个从服务器进程，有预期结果E2
        S3.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为1000 加速主节点进程，有预期结果E3
        S4.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为1000，有预期结果E4
    results:
        E1.vm1-vm3成功启动knet劫持场景下redis进程
        E2.vm4-vm6成功启动knet劫持场景下redis进程
        E3.可正常获取knet+set数据
        E4.可正常获取knet+get数据
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 19
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.配置好相关用户态协议栈")
        self.info("P2.配置好redis服务，相关组网已搭建完成")
        self.vm1, self.vm2, self.vm3, self.vm4, self.vm5, self.vm6, self.client = init_env

        self.client_channel = KnetChannel(self.client)
        self.client_channel.knet_send_cmd("ulimit -n 51026")

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_channel.client_task_set = f"{numa_min}-{numa_max}"
        self.client_channel.test_name = self.vm1.test_name

        self.baseline = redis_performance_baseline.get(self.vm1.plateform, None)

    def test_kent_vf_cluster_perf_007(self):
        self.info("S1.host1作为server端，在vm1-vm3使用k-net加速启动三个主服务器进程，有预期结果E1")
        for channel in (self.vm1, self.vm2, self.vm3):
            ret = self.client_channel.knet_redis_flushall(channel.int_info.ip, channel.redis_port)
            self.info("E1.启动成功")
            self.assert_that(ret).is_equal_to(0)

        self.info("S2.host1作为server端，在vm4-vm6使用k-net加速启动三个从服务器进程，有预期结果E2")
        for channel in (self.vm4, self.vm5, self.vm6):
            ret = self.client_channel.knet_redis_flushall(channel.int_info.ip, channel.redis_port)
            self.info("E2.启动成功")
            self.assert_that(ret).is_equal_to(0)

        self.info("S3.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为1000 加速主节点进程，有预期结果E3")
        for channel in (self.vm1, self.vm2, self.vm3):
            perf = self.client_channel.redis_benchmark_and_write_to_excel(channel.int_info.ip,
                                                                          channel.redis_port,
                                                                          is_knet=True,
                                                                          option="set",
                                                                          c=1000,
                                                                          cluster=True)
            self.info("E3.可正常获取knet+set数据")
            self.assert_that(perf).is_greater_than(self.baseline["set"])

        self.info("S4.host2清除redis客户端进程，并进行redis客户端连接主server端，运行get,等待约30秒 -c链接为1000，有预期结果E4")
        for channel in (self.vm1, self.vm2, self.vm3):
            perf = self.client_channel.redis_benchmark_and_write_to_excel(channel.int_info.ip,
                                                                          channel.redis_port,
                                                                          is_knet=True,
                                                                          option="get",
                                                                          c=1000,
                                                                          cluster=True)
            self.info("E4.可正常获取knet+get数据")
            self.assert_that(perf).is_greater_than(self.baseline["get"])

    def teardown_method(self):
        self.client_channel.knet_channel_close()
