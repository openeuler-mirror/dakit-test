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


class TestKnetVf4u16gSingleThreadPerformances005(BaseTestCase):
    """
    description:VF直通场景 单线程 连接数10000 性能测试
    test_case_name: VF直通场景 单线程 连接数10000 性能测试
    test_case_number: knet_vf_4u16g_single_thread_performances_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.已搭建好VF直通的测试场景
        P2.虚机等网络相关已配置完成，可以ping通
        P3.redis（单例模式），k-net加速包等都配置完成
        P4.创建虚机规格为4u16g
    steps:
        S1.host1的vm1运行k-net+redis服务端，有预期结果E1
        S2.host2进行redis客户端连接，运行set，等待约30秒 -c链接为10000，有预期结果E2
        S3.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为10000，有预期结果E3
        S4.host1的vm1清除knet的server进程，运行linux内核+redis服务端，有预期结果E4
        S5.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的set,等待约30秒  -c链接为10000，有预期结果E5
        S6.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的get,等待约30秒 -c链接为10000，有预期结果E6
    results:
        E1.启动成功
        E2.可正常获取knet+set数据
        E3.可正常获取knet+get数据
        E4.启动成功
        E5.可正常获取linux内核+set数据
        E6.可正常获取linux内核+get数据，对比knet及内核的数据，判断性能达标
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 44
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已搭建好VF直通的测试场景")
        self.info("P2.虚机等网络相关已配置完成，可以ping通")
        self.info("P3.redis（单例模式），k-net加速包等都配置完成")
        self.info("P4.创建虚机规格为4u16g")
        self.vm1, self.client = init_env

        self.vm1_channel = KnetChannel(self.vm1)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.vm1_channel.int_info.ip
        self.redis_port = self.vm1_channel.redis_port

        self.client_channel.client_task_set = "0-31"
        self.client_channel.test_name = self.vm1.test_name

        self.vm1_channel.knet_send_cmd("ulimit -n 535313")

    def test_knet_vf_4u16g_single_thread_performances_005(self):
        self.info("S1.host1的vm1运行k-net+redis服务端，有预期结果E1")
        self.knet_comm_conf = self.vm1_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 100000
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 10240
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 4096
        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 4096
        self.vm1_channel.knet_set_config(self.knet_comm_conf)

        ret1 = self.vm1_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")

        self.info("S2.host2进行redis客户端连接，运行set，等待约30秒 -c链接为10000，有预期结果E2")
        perf_set_knet = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                               self.redis_port,
                                                                               is_knet=True,
                                                                               option="set",
                                                                               c=10000)

        self.info("E2.可正常获取knet+set数据")
        self.assert_that(perf_set_knet).is_greater_than(0)

        self.info("S3.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为10000，有预期结果E3")
        ret = self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        self.assert_that(ret).is_equal_to(0)
        perf_get_knet = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                               self.redis_port,
                                                                               is_knet=True,
                                                                               option="get",
                                                                               c=10000)

        self.info("E3.可正常获取knet+get数据")
        self.assert_that(perf_get_knet).is_greater_than(0)

        self.info("S4.host1的vm1清除knet的server进程，运行linux内核+redis服务端，有预期结果E4")
        self.vm1_channel.knet_channel_stop_process()
        self.vm1_channel.knet_unbind_dpdk_port(self.vm1_channel.int_info)
        self.vm1_channel.knet_set_temp_port(self.vm1_channel.int_info)
        ret = self.vm1_channel.knet_start_redis_server(self.redis_ip, hijack=False, redis_port=self.redis_port)

        self.info("E4.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S5.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的set,等待约30秒 -c链接为10000，有预期结果E5")
        perf_set_os = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                             self.redis_port,
                                                                             is_knet=False,
                                                                             option="set",
                                                                             c=10000)

        self.info("E5.可正常获取linux内核+set数据")
        self.assert_that(perf_set_os).is_greater_than(0)

        self.info("S6.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的get,等待约30秒 -c链接为10000，有预期结果E6")
        ret = self.client_channel.knet_redis_flushall(self.redis_ip, self.redis_port)
        self.assert_that(ret).is_equal_to(0)
        perf_get_os = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                             self.redis_port,
                                                                             is_knet=False,
                                                                             option="get",
                                                                             c=10000)

        self.info("E6.可正常获取linux内核+get数据，对比knet及内核的数据，判断性能达标")
        self.assert_that(perf_get_os).is_greater_than(0)

        # knet性能高于os 70%
        self.assert_that(perf_get_os).is_less_than(perf_get_knet * 0.7)
        self.assert_that(perf_set_os).is_less_than(perf_set_knet * 0.7)

    def teardown_method(self):
        self.vm1_channel.knet_channel_stop_process()
        self.vm1_channel.knet_set_dpdk_bind_port(self.vm1_channel.int_info)
        self.vm1_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
