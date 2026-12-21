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
import os
import re


class TestKnetCloudBifur010(BaseTestCase):
    """
    description:支持丢弃广播ICMP报文
    test_case_name: 支持丢弃广播ICMP报文
    test_case_number: knet_cloud_bifur_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端劫持启动knet,客户端发送广播icmp报文
    results:
        E1.服务端收到被丢弃
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_knet_cloud_bifur_010(self):
        self.info("S1.服务端劫持启动knet,客户端发送广播icmp报文")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2
        self.server_channel.knet_set_config(self.knet_comm_conf)
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port, wait_time=10)
        self.assert_that(ret).is_not_equal_to("")

        ret = self.client_channel.ping_remote(self.ip)
        self.assert_that(ret).is_equal_to(0)

        broad_ip = re.match(r'(\d+\.\d+\.\d+)\.', self.ip).group(1)
        broad_ip = broad_ip + ".255"
        self.client_channel.knet_send_cmd(f"hping3 -c 3 --icmp {broad_ip}")

        self.info("E1.服务端收到被丢弃")
        ret = self.client_channel.knet_recv_output(wait_time=30)
        self.assert_that(ret).contains("100% packet loss")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
