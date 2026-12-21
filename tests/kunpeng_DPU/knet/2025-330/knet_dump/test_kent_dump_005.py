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


class TestKentDump005(BaseTestCase):
    """
    description:查看网卡信息 vf场景
    test_case_name: 查看网卡信息 vf场景
    test_case_number: kent_dump_005
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.服务端启动k-net加速库
        S2.使用dpdk-telemetry自带工具 查看网卡信息统计
        S3.客户端进行打流
        S4.使用dpdk-telemetry查看网卡统计信息
        S5.客户端停流
        S6.使用dpdk-telemetry查看网卡统计信息
    results:
        E1.启动成功
        E2.因为还未打流，查看信息为空
        E3.打流正常
        E4.可查看到网卡统计信息，数据正确
        E5.停流正常
        E6.数据正常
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
        # 虚机环境
        self.assert_that(self.server_channel.is_vm).is_equal_to(True)

        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["dpdk"]["telemetry"] = 1
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip

    def test_kent_dump_005(self):
        self.info("S1.服务端启动k-net加速库")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.使用dpdk-telemetry自带工具 查看网卡信息统计")
        ret = self.server_channel2.knet_telemetry_start()
        self.assert_that(ret).is_not_equal_to("")
        json_data = self.server_channel2.knet_telemetry_get_item("/ethdev/stats", 0)
        ipackets_1 = json_data.get("ipackets", -1)

        self.info("E2.因为还未打流，查看信息为空")
        # 实际可能会受到一些arp报文
        self.assert_that(ipackets_1).is_less_than(20)

        self.info("S3.客户端进行打流")
        ret = self.client_channel.knet_start_redis_benchmark(self.redis_ip, t="set", c=100, n=1000000)

        self.info("E3.打流正常")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.使用dpdk-telemetry查看网卡统计信息")
        json_data = self.server_channel2.knet_telemetry_get_item("/ethdev/stats", 0)
        ipackets_2 = json_data.get("ipackets", -1)

        self.info("E4.可查看到网卡统计信息，数据正确")
        self.assert_that(ipackets_2).is_greater_than(ipackets_1)

        self.info("S5.客户端停流")
        # 等待打完
        buff = self.client_channel.knet_recv_output(wait_time=30)

        self.info("E5.停流正常")
        perf = self.client_channel.get_redis_performance(buff)
        self.assert_that(perf).is_greater_than(0)

        self.info("S6.使用dpdk-telemetry查看网卡统计信息")
        json_data = self.server_channel2.knet_telemetry_get_item("/ethdev/stats", 0)
        ipackets_3 = json_data.get("ipackets", -1)

        self.info("E6.数据正常")
        # 数据相比之前应有增长
        self.assert_that(ipackets_3).is_greater_than(ipackets_2)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()

