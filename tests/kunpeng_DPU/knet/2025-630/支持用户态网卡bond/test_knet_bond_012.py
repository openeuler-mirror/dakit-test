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


class TestKnetBond012(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，客户端redis打流1万并发打流正常
    test_case_name: knet配置文件中，bond配置正常，客户端redis打流1万并发打流正常
    test_case_number: knet_bond_012
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac
        S2.加knet劫持启动redis：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.120.21
        S3.客户端redis打流1万并发：redis-benchmark -h 192.168.133.89 -p 6380 -c 10000 -n 10000000 -r 100000 -t get --threads 15
    results:
        E1.配置成功
        E2.redis启动成功
        E3.redis打流成功，得出性能数据
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.server2, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server2)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")
        self.server_channel.knet_send_cmd("ip a")
        self.server_channel.knet_recv_output()

    def test_knet_bond_012(self):
        self.info("S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 10240
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动redis：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.120.21")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port, wait_time=10)

        self.info("E2.redis启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.客户端redis打流1万并发：redis-benchmark -h 192.168.133.89 -p 6380 -c 10000 -n 10000000 -r 100000 -t get --threads 15")
        self.client_channel.knet_start_redis_benchmark(self.ip, c=10000, redis_port=self.port)

        self.info("E3.redis打流成功，得出性能数据")
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(10000)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()

