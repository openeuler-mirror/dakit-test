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


class TestKnetCloudBifur007(BaseTestCase):
    """
    description:knet单核场景，客户端1万并发，内核态和用户态启动redis，打流正常
    test_case_name: knet单核场景，客户端1万并发，内核态和用户态启动redis，打流正常
    test_case_number: knet_cloud_bifur_007
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，bifur_enable为2
        S2.加knet劫持启动redis：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.120.21
        S3.server端不加劫持启动redis：redis-server /home/redis.conf --port 6379 --bind 192.168.120.21
        S4.客户端内核态和用户态redis打流1万并发：redis-benchmark -h 192.168.133.89 -p 6380 -c 10000 -n 100000 -r 100000 -t get --threads 15
    results:
        E1.配置成功
        E2.启动成功
        E3.启动成功
        E4.用户态和内核态均可正常打流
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
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.client_channel2 = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.server_channel2.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")
        self.client_channel2.knet_send_cmd("ulimit -n 51026")

    def test_knet_cloud_bifur_007(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，bifur_enable为2")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 2
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 10240
        self.knet_comm_conf["proto_stack"]["max_mbuf"] = 204800
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动redis：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.120.21")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port, wait_time=10)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server端不加劫持启动redis：redis-server /home/redis.conf --port 6379 --bind 192.168.120.21")
        ret = self.server_channel2.knet_start_redis_server(self.ip, redis_port=self.port + 1, hijack=False)

        self.info("E3.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端内核态和用户态redis打流1万并发：redis-benchmark -h 192.168.133.89 -p 6380 -c 10000 -n 100000 -r 100000 -t get --threads 15")
        self.client_channel.knet_start_redis_benchmark(self.ip, c=10000, n=100000, redis_port=self.port)
        self.client_channel2.knet_start_redis_benchmark(self.ip, c=10000, n=100000, redis_port=self.port + 1)
        time.sleep(30)

        self.info("E4.用户态和内核态均可正常打流")
        perf1 = self.get_perfromance(self.client_channel)
        perf2 = self.get_perfromance(self.client_channel2)
        self.assert_that(perf1).is_greater_than(1000)
        self.assert_that(perf2).is_greater_than(1000)

    def get_perfromance(self, channel: KnetChannel):
        ret = channel.knet_recv_output(wait_time=30)
        perf = channel.get_redis_performance(ret)

        return perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
