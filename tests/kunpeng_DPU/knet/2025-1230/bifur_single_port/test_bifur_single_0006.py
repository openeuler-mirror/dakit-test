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


class TestBifurSingle0006(BaseTestCase):
    """
    description:流分叉场景接口没配ip地址，启动报错
    test_case_name: 流分叉场景接口没配ip地址，启动报错
    test_case_number: bifur_single_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口
    steps:
        S1.取消接口ip地址，劫持启动redis服务端，有预期结果E1
    results:
        E1.启动失败，有报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.使能流分叉功能，模板三，knet配置文件使能流分叉，并指定单个网口")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

    def test_bifur_single_0006(self):
        self.info("S1.取消接口ip地址，劫持启动redis服务端，有预期结果E1")
        self.ip = self.server_channel.int_info.ip
        self.logic = self.server_channel.int_info.logic
        self.server_channel.knet_send_cmd(f"ip addr del {self.ip}/24 dev {self.logic}")
        self.server_channel.knet_send_cmd("ip a")
        self.server_channel.knet_recv_output()

        cmd = f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind {self.ip} --port 6379"
        self.server_channel.knet_send_cmd(cmd)

        self.info("E1.启动失败，有报错")
        ret = self.server_channel.knet_recv_output()
        self.assert_that(ret).contains("Cannot assign requested address")

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd(f"ip addr add {self.ip}/24 dev {self.logic}")
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
