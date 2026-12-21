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
from _vf_conftest import MasterSlaveVf, redis_performance_baseline


class TestKentVfCluster004(BaseTestCase):
    """
    description:主从1+1 vf直通 连接数1000 加速从
    test_case_name: 主从1+1 vf直通 连接数1000 加速从
    test_case_number: kent_vf_cluster_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动一个主服务器进程，有预期结果E1
        S2.host1作为server端，在vm2使用k-net加速启动一个从服务器进程，有预期结果E2
        S3.host2清除redis客户端进程，并进行redis客户端连接从server端，运行get,等待约30秒 -c链接为1000，有预期结果E3
        S4.启动host1中vm1中内核redis主服务，有预期结果E4
        S5.启动host1中vm2中内核redis从服务，有预期结果E5
        S6.host2清除redis客户端进程，并进行redis客户端连接从服务，运行linux内核的get,等待约30秒 -c链接为1000，有预期结果E6
        S7.host2清除redis客户端进程，并进行redis客户端连接从服务，运行linux内核的set,等待约30秒  -c链接为1000，有预期结果E7
        S8.host2清除redis客户端进程，并进行redis客户端连接从服务，运行linux内核的get,等待约30秒 -c链接为1000，有预期结果E8
    results:
        E1.vm1成功启动knet劫持场景下redis进程
        E2.vm2成功启动knet劫持场景下redis进程
        E3.可正常获取knet+get数据
        E4.vm1内核redis启动成功
        E5.vm2内核redis启动成功
        E6.可正常获取linux内核+get数据
        E7.可正常获取linux内核+set数据
        E8.可正常获取linux内核+get数据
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
        self.vm1, self.vm2, self.client = init_env

        self.vm1_channel = KnetChannel(self.vm1)
        self.vm2_channel = KnetChannel(self.vm2)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.vm1_channel.int_info.ip
        self.slave_ip = self.vm2_channel.int_info.ip
        self.redis_port = self.vm1_channel.redis_port

        numa_min = self.client_channel.int_info.numaMin
        numa_max = self.client_channel.int_info.numaMax
        self.client_channel.client_task_set = "0-31"
        self.client_channel.test_name = self.vm1.test_name

        self.baseline = redis_performance_baseline.get(self.vm1.plateform, None)

    def test_kent_vf_cluster_004(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动一个主服务器进程，有预期结果E1")
        ret1 = self.vm1_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")

        self.info("S2.host1作为server端，在vm2使用k-net加速启动一个从服务器进程，有预期结果E2")
        slave_cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.slave_ip} "
                     f"--port {self.redis_port} --slaveof {self.redis_ip} {self.redis_port}")
        ret2 = self.vm2_channel.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)

        self.info("E2.vm2成功启动knet劫持场景下redis进程")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S3.host2作为client端，进行redis客户端连接从server端，运行set，等待约30秒 -c链接为1000，有预期结果E3")
        perf_set_knet = MasterSlaveVf.redis_benchmark_and_write_to_excel(self.client_channel,
                                                                         ip=self.slave_ip,
                                                                         port=self.redis_port,
                                                                         is_knet=True,
                                                                         option="set",
                                                                         c=1000)
        self.info("E3.可正常获取knet+set数据")
        self.assert_that(perf_set_knet).is_greater_than(self.baseline["set"])

        self.info("S4.host2清除redis客户端进程，并进行redis客户端连接从server端，运行get,等待约30秒 -c链接为1000，有预期结果E4")
        perf_get_knet = MasterSlaveVf.redis_benchmark_and_write_to_excel(self.client_channel,
                                                                         ip=self.slave_ip,
                                                                         port=self.redis_port,
                                                                         is_knet=True,
                                                                         option="get",
                                                                         c=1000)

        self.info("E4.可正常获取knet+get数据")
        self.assert_that(perf_get_knet).is_greater_than(self.baseline["get"])

        self.info("S5.启动host1中vm1中内核redis主服务，有预期结果E5")
        self.vm1_channel.knet_channel_stop_process()
        self.vm2_channel.knet_channel_stop_process()
        self.vm1_channel.knet_unbind_dpdk_port(self.vm1_channel.int_info)
        self.vm2_channel.knet_unbind_dpdk_port(self.vm1_channel.int_info)
        self.vm1_channel.knet_set_temp_port(self.vm1_channel.int_info)
        self.vm2_channel.knet_set_temp_port(self.vm2_channel.int_info)
        ret1 = self.vm1_channel.knet_start_redis_server(self.redis_ip, hijack=False, redis_port=self.redis_port)

        self.info("E5.vm1内核redis启动成功")
        self.assert_that(ret1).is_not_equal_to("")

        self.info("S6.启动host1中vm2中内核redis从服务，有预期结果E6")
        slave_cmd = (f"redis-server /home/redis.conf --bind {self.slave_ip} "
                     f"--port {self.redis_port} --slaveof {self.redis_ip} {self.redis_port}")
        ret2 = self.vm2_channel.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)

        self.info("E6.vm2内核redis启动成功")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S7.host2清除redis客户端进程，并进行redis客户端连接从服务，运行linux内核的set,等待约30秒  -c链接为1000，有预期结果E7")
        perf_set_os = MasterSlaveVf.redis_benchmark_and_write_to_excel(self.client_channel,
                                                                       ip=self.slave_ip,
                                                                       port=self.redis_port,
                                                                       is_knet=False,
                                                                       option="set",
                                                                       c=1000)

        self.info("E7.可正常获取linux内核+set数据")
        self.assert_that(perf_set_os).is_greater_than(0)

        self.info("S8.host2清除redis客户端进程，并进行redis客户端连接从服务，运行linux内核的get,等待约30秒 -c链接为1000，有预期结果E8")
        perf_get_os = MasterSlaveVf.redis_benchmark_and_write_to_excel(self.client_channel,
                                                                       ip=self.slave_ip,
                                                                       port=self.redis_port,
                                                                       is_knet=False,
                                                                       option="get",
                                                                       c=1000)

        self.info("E8.可正常获取linux内核+get数据")
        self.assert_that(perf_get_os).is_greater_than(0)

        # knet性能高于os 70%
        self.assert_that(perf_get_os).is_less_than(perf_get_knet * 0.7)
        self.assert_that(perf_get_os).is_less_than(perf_set_knet * 0.7)

    def teardown_method(self):
        self.vm1_channel.knet_channel_stop_process()
        self.vm2_channel.knet_channel_stop_process()
        self.vm1_channel.knet_set_dpdk_bind_port(self.vm1_channel.int_info)
        self.vm2_channel.knet_set_dpdk_bind_port(self.vm1_channel.int_info)
        self.vm1_channel.knet_channel_close()
        self.vm2_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
