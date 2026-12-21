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


class TestKnetOffload008(BaseTestCase):
    """
    description:不开启checksum，开启tso，lro失败
    test_case_name: 不开启checksum，开启tso，lro失败
    test_case_number: knet_offload_008
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.修改配置文件tso使能，checksum不使能,有预期结果E1
        S2.启动knet，查看启动情况,有预期结果E2
        S3.修改配置文件为lro使能（关闭tso），checksum不使能,有预期结果E3
        S4.启动knet，查看启动情况,有预期结果E4
        S5.配置多进程使能（lro，tso使能，checksum不使能）,有预期结果E5
        S6.启动多进程knet_daemon,查看启动情况,有预期结果E6
    results:
        E1.配置成功
        E2.启动失败
        E3.配置成功
        E4.启动失败
        E5.配置成功
        E6.启动失败
    tags:
        - pistar
    status: enable
    modify_records:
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
        self.client_channel2 = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.ip = self.server_channel.int_info.ip
        self.port = 6379

    def test_knet_offload_008(self):
        self.info("S1.修改配置文件tso使能，checksum不使能,有预期结果E1")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 0
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动knet，查看启动情况,有预期结果E2")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E2.启动失败")
        self.assert_that(ret).is_equal_to("")

        self.info("S3.修改配置文件为lro使能（关闭tso），checksum不使能,有预期结果E3")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0
        self.knet_comm_conf["hw_offload"]["tso"] = 0
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.启动knet，查看启动情况,有预期结果E4")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E4.启动失败")
        self.assert_that(ret).is_equal_to("")

        self.info("S5.配置多进程使能（lro，tso使能，checksum不使能）,有预期结果E5")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0
        self.knet_comm_conf["hw_offload"]["tso"] = 1
        self.knet_comm_conf["hw_offload"]["lro"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E5.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S6.启动多进程knet_daemon,查看启动情况,有预期结果E6")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port)

        self.info("E6.启动失败")
        self.assert_that(ret).is_equal_to("")

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
