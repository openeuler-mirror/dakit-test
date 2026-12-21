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
import re
from conftest import knet_dump_test


class TestKentDump012(BaseTestCase):
    """
    description:多进程场景下抓包，查看网卡信息时性能可恢复
    test_case_name: 多进程场景下抓包，查看网卡信息时性能可恢复
    test_case_number: kent_dump_012
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.host1作为server端，，在vm1使用k-net加速启动redis主进程，及多个从进程
        S2.在打流过程中查看网卡信息（流不停），查看网卡信息及流量情况
        S3.持续查看网卡信息并且在打流过程中进行抓包，查看抓包信息及流量情况
        S4.关闭抓包后查看打流情况
    results:
        E1.vm1启动服务多进程成功
        E2.网卡信息统计正常，业务性能影响小于10%
        E3.抓包正常，流量减小
        E4.流量恢复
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
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格大于2u")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.server_channel3 = KnetChannel(self.server)
        self.server_channel4 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        # 配置使能多进程,telmetry
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["telemetry"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2

        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

    def test_kent_dump_012(self):
        self.info("S1.host1作为server端，，在vm1使用k-net加速启动redis主进程，及多个从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E1.vm1启动服务多进程成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        pid, _ = self.server_channel3.get_process_pid("redis-server")
        pid = pid[0]

        # 链接telemetry
        ret = self.server_channel3.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")

        # 获取第一次打流的性能
        self.start_redis_benchmark()
        perf1 = self.get_redis_benchmark_perf()

        self.info("S2.在打流过程中查看网卡信息（流不停），查看网卡信息及流量情况")
        self.start_redis_benchmark()

        self.info("E2.网卡信息统计正常，业务性能影响小于10%")
        # 连续获取10次
        for i in range(20):
            json_data1 = self.server_channel3.knet_telemetry_get_item("/knet/stack/tcp_stat", f"{pid}")
            self.assert_that(json_data1).is_not_none()
            accepts = int(json_data1.get("Accepts", -1))
            self.assert_that(accepts).is_greater_than(999)
        perf2 = self.get_redis_benchmark_perf()
        # 允许性能波动低于perf1一些
        self.assert_that(perf2).is_greater_than(perf1 * 0.9)

        self.info("S3.持续查看网卡信息并且在打流过程中进行抓包，查看抓包信息及流量情况")
        # 第三次打流，打流时获取telemetry信息以及抓包
        self.start_redis_benchmark()
        file_name = self.server_channel4.knet_start_dumpcap(c=100000)
        # 连续获取10次
        for i in range(20):
            json_data1 = self.server_channel3.knet_telemetry_get_item("/knet/stack/tcp_stat", f"{pid}")
            self.assert_that(json_data1).is_not_none()
            accepts = int(json_data1.get("Accepts", -1))
            self.assert_that(accepts).is_greater_than(999)

        self.info("E3.抓包正常，流量正常")
        perf3 = self.get_redis_benchmark_perf()
        # 抓包会影响一些性能, 因此可能会更低一些
        self.assert_that(perf3).is_greater_than(perf1 * 0.8)

        # 抓包查看抓包个数大于1000个即可
        self.server_channel4.knet_channel_stop_process()
        time.sleep(2)
        pkts = knet_dump_test.get_tcpdump_total_pkt(self.server_channel4, file_name)
        self.assert_that(pkts).is_greater_than(10000)

        self.info("S4.关闭抓包后查看打流情况")
        self.start_redis_benchmark()

        self.info("E4.流量恢复")
        perf4 = self.get_redis_benchmark_perf()
        self.assert_that(perf4).is_greater_than(perf1 * 0.9)

    def get_redis_benchmark_perf(self):
        buff = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)
        return perf

    def start_redis_benchmark(self):
        # 打流1000并发 100000000请求
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="get", c=1000, n=10000000, r=10000000, redis_port=self.redis_port)

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.server_channel4.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
