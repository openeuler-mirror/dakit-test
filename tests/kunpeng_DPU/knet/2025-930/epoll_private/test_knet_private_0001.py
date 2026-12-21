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


class TestKnetPrivate0001(BaseTestCase):
    """
    description:sp配置大epoll_data，redis启动正常，打流正常
    test_case_name: sp配置大epoll_data，redis启动正常，打流正常
    test_case_number: knet_private_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置epoll_data为100000000/18446744073709551615，有预期结果E1
        S2.接管后服务端启动redis，有预期结果E2
        S3.客户端1000并发打流，有预期结果E3
    results:
        E1.配置成功
        E2.启动成功，日志无报错
        E3.打流正常，日志无报错
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip

    def test_knet_private_0001(self):
        epoll_data = ["100000000", "18446744073709551615"]
        for data in epoll_data:
            self.server_channel.knet_send_cmd(f"echo 0 > {self.server_channel.knet_log_path}")
            self.info("S1.配置epoll_data为100000000/18446744073709551615，有预期结果E1")
            self.knet_comm_conf["proto_stack"]["epoll_data"] = data
            ret = self.server_channel.knet_set_config(self.knet_comm_conf)

            self.info("E1.配置成功")
            self.assert_that(ret).is_equal_to(0)

            self.info("S2.接管后服务端启动redis，有预期结果E2")
            ret = self.server_channel.knet_start_redis_server(self.redis_ip)

            self.info("E2.启动成功，日志无报错")
            self.assert_that(ret).is_not_equal_to("")

            self.info("S3.客户端1000并发打流，有预期结果E3")
            self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000)
            ret = self.client_channel.knet_recv_output(wait_time=20)
            perf = self.client_channel.get_redis_performance(ret)

            self.info("E3.打流正常，日志无报错")
            self.assert_that(perf).is_greater_than(0)
            ret = self.server_channel2.knet_get_log_info(20)
            self.assert_that(ret).does_not_contain("ERR")

            self.server_channel.knet_channel_stop_process()
            self.client_channel.knet_channel_stop_process()
            time.sleep(3)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()

