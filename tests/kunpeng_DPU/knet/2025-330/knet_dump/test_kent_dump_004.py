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


class TestKentDump004(BaseTestCase):
    """
    description:支持用户态协议栈抓包功能 未启动k-net抓包失败
    test_case_name: 支持用户态协议栈抓包功能 未启动k-net抓包失败
    test_case_number: kent_dump_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.未启动k-net相关进程下启动抓包
    results:
        E1.抓包失败，提示未启动dpdk主进程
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

        self.redis_ip = self.server_channel.int_info.ip

    def test_kent_dump_004(self):
        self.info("S1.未启动k-net相关进程下启动抓包")
        self.server_channel.knet_send_cmd("dpdk-devbind.py -s")
        self.server_channel.knet_recv_output()
        self.server_channel.knet_start_dumpcap()

        self.info("E1.抓包失败，提示未启动dpdk主进程")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("Error")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
