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


class TestKnetVf4u16gMultiThreadPerformances005(BaseTestCase):
    """
    description:VF直通场景 多线程 连接数10000 性能测试
    test_case_name: VF直通场景 多线程 连接数10000 性能测试
    test_case_number: knet_vf_4u16g_multi_thread_performances_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.配置好相关用户态协议栈
        P2.配置好redis服务，相关组网已搭建完成
    steps:
        S1.host1的vm1运行k-net+redis服务端，有预期结果E1
        S2.host2进行redis客户端连接，运行set，等待约30秒 -c链接为10000，有预期结果E2
        S3.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为10000，有预期结果E3
        S4.host1的vm1清除knet的server进程，运行linux内核+redis服务端，有预期结果E4
        S5.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的set,等待约30秒 -c链接为10000，有预期结果E5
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
    ai_tag: 43
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.配置好相关用户态协议栈")
        self.info("P2.配置好redis服务，相关组网已搭建完成")
        self.server, self.client = init_env
        # 虚机环境
        self.assert_that(self.server.is_vm).is_equal_to(True)

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        # 测试参数配置
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.client_channel.client_task_set = "0-31"
        self.client_channel.test_name = self.server.test_name

        self.server_channel.knet_send_cmd("ulimit -n 51026")
        self.server_channel2.knet_send_cmd("ulimit -n 51026")

    def test_knet_vf_4u16g_multi_thread_performances_005(self):
        self.info("S1.host1的vm1运行k-net+redis服务端，有预期结果E1")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 100000
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 10240
        self.knet_comm_conf["dpdk"]["rx_cache_size"] = 4096
        self.knet_comm_conf["dpdk"]["tx_cache_size"] = 4096
        self.server.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip,
                                                           redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip,
                                                            redis_port=self.redis_port + 1)

        self.info("E1.启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.host2进行redis客户端连接，运行set，等待约30秒 -c链接为10000，有预期结果E2")
        perf_set_knet = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                               self.redis_port,
                                                                               is_knet=True,
                                                                               option="set",
                                                                               c=10000)

        self.info("E2.可正常获取knet+set数据")
        self.assert_that(perf_set_knet).is_greater_than(0)

        self.info("S3.host2清除redis客户端进程，并进行redis客户端连接，运行get,等待约30秒 -c链接为10000，有预期结果E3")
        perf_get_knet = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                               self.redis_port,
                                                                               is_knet=True,
                                                                               option="get",
                                                                               c=10000)

        self.info("E3.可正常获取knet+get数据")
        self.assert_that(perf_get_knet).is_greater_than(0)

        self.info("S4.host1的vm1清除knet的server进程，运行linux内核+redis服务端，有预期结果E4")
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(3)
        self.server_channel.knet_unbind_dpdk_port(self.server_channel.int_info)
        self.server_channel.knet_set_temp_port(self.server_channel.int_info)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip,
                                                           hijack=False,
                                                           redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip,
                                                            hijack=False,
                                                            redis_port=self.redis_port + 1)

        self.info("E4.启动成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")


        self.info("S5.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的set,等待约30秒 -c链接为10000，有预期结果E5")
        perf_set_os = self.client_channel.redis_benchmark_and_write_to_excel(self.redis_ip,
                                                                             self.redis_port,
                                                                             is_knet=False,
                                                                             option="set",
                                                                             c=10000)

        self.info("E5.可正常获取linux内核+set数据")
        self.assert_that(perf_set_os).is_greater_than(0)

        self.info("S6.host2清除redis客户端进程，并进行redis客户端连接，运行linux内核的get,等待约30秒 -c链接为10000，有预期结果E6")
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
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
