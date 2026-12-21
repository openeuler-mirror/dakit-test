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


class TestKentDump013(BaseTestCase):
    """
    description:多进程场景下抓包，启动多个抓包进程会覆盖已有抓包进程
    test_case_name: 多进程场景下抓包，启动多个抓包进程会覆盖已有抓包进程
    test_case_number: kent_dump_013
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格大于2u
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动redis主进程，及多个从进程
        S2.在打流过程中启动2个抓包进程，查看结果
    results:
        E1.vm1启动服务多进程成功，
        E2.第二个抓包进程启动失败，无法连接
        E3.第二个抓包进程启动失败，无法连接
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

    def test_kent_dump_013(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动redis主进程，及多个从进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        ret2 = self.server_channel2.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port + 1)

        self.info("E1.vm1启动服务多进程成功，")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        self.info("S2.在打流过程中启动2个抓包进程，查看结果")
        self.server_channel3.knet_start_dumpcap()
        self.server_channel4.knet_start_dumpcap()

        # 打流
        self.client_channel.knet_start_redis_benchmark(self.redis_ip)
        time.sleep(5)

        self.info("E2.第一个抓包进程启动成功，可正常抓包")
        ret = self.server_channel3.knet_recv_output(wait_time=3)
        pkts = knet_dump_test.get_pkt_captured(ret)
        self.assert_that(pkts).is_greater_than(0)
        ret = self.server_channel3.knet_channel_stop_process()

        self.info("E3.第二个抓包进程启动失败，无法连接")
        ret = self.server_channel4.knet_channel_stop_process()
        self.assert_that(ret).contains("Another instance of dumpcap is running.")

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.server_channel4.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
