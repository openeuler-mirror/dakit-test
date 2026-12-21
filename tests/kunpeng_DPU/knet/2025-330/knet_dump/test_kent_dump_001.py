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
from conftest import knet_dump_test


class TestKentDump001(BaseTestCase):
    """
    description:支持用户态协议栈抓包功能  启动k-net后 输入正确抓包命令可正常抓包
    test_case_name: 支持用户态协议栈抓包功能  启动k-net后 输入正确抓包命令可正常抓包
    test_case_number: kent_dump_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动一个redis进程
        S2.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为10
        S3.在打流过程中进行抓包 网口名为正确的被劫持的网口名（-i 指定网口名和-i*）
    results:
        E1.vm1启动服务进程+kent成功
        E2.client链接成功，进行打流
        E3.使用正确命令查看抓包信息获取，和tcpdump数据对比验证是否正确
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
        self.info("P5.创建虚机规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip

    def test_kent_dump_001(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动一个redis进程")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E1.vm1启动服务进程+kent成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为10")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="set", c=10, n=1000000)

        # 打流后立刻开始抓包
        dump_file = self.server_channel2.knet_start_dumpcap(c=100)
        self.assert_that(dump_file).is_not_equal_to("")

        self.info("E2.client链接成功，进行打流")
        buff = self.client_channel.knet_recv_output(wait_time=30)
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_not_equal_to(-1)

        self.info("S3.在打流过程中进行抓包 网口名为正确的被劫持的网口名（-i 指定网口名和-i*）")
        ret = self.server_channel2.knet_recv_output(wait_time=5)

        self.info("E3.使用正确命令查看抓包信息获取，和tcpdump数据对比验证是否正确")
        pkts = knet_dump_test.get_pkt_captured(ret)
        # 实际抓包可能会超出一些
        self.assert_that(pkts).is_greater_than_or_equal_to(100)
        self.assert_that(ret).contains("Capture finished")

        pkts = knet_dump_test.get_tcpdump_total_pkt(self.server_channel2, dump_file)
        self.assert_that(pkts).is_greater_than_or_equal_to(100)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
