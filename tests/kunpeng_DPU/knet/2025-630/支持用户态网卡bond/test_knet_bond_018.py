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


class TestKnetBond018(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，主从场景，打流正常
    test_case_name: knet配置文件中，bond配置正常，主从场景，打流正常
    test_case_number: knet_bond_018
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为1，bdf_nums，mac配置为pf1的mac
        S2.server1加knet劫持启动主：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.120.21
        S3.server2启动从：taskset -c 0-31 redis-server /home/redis.conf --bind 192.168.120.22 --slaveof 192.168.120.21
        S4.客户端redis打流1000并发加速主redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15
        S5.客户端redis打流1000并发加速从redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15
    results:
        E1.配置成功
        E2.redis主进程启动成功
        E3.redis从进程启动成功
        E4.得出主进程set，get性能
        E5.得出从进程get性能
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
        self.client_channel2 = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001
        self.client_ip = self.client_channel.int_info.ip

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_numa = f"{self.server_channel.int_info.numaMin}-{self.server_channel.int_info.numaMax}"

    def test_knet_bond_018(self):
        self.info("S1.服务端配置文件中bond_enable为1，bdf_nums，mac配置为pf1的mac")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server1加knet劫持启动主：taskset -c 0-31 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.120.21")
        ret = self.server_channel.knet_start_redis_server(self.ip, task_set=self.server_numa, redis_port=self.port, wait_time=10)

        self.info("E2.redis主进程启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.server2启动从：taskset -c 0-31 redis-server /home/redis.conf --bind 192.168.120.22 --slaveof 192.168.120.21")
        slave_cmd = (f"redis-server /home/redis.conf --bind {self.client_ip} --port {self.port} --slaveof {self.ip} {self.port}")
        ret = self.client_channel.knet_channel_start_process(slave_cmd, expect_output="Finished with success", wait_time=10)

        self.info("E3.redis从进程启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S4.客户端redis打流1000并发加速主redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15")
        self.client_channel2.knet_start_redis_benchmark(self.ip, c=1000, redis_port=self.port)

        self.info("E4.得出主进程set，get性能")
        ret = self.client_channel2.knet_recv_output(wait_time=30)
        perf = self.client_channel2.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(1000)

        self.info("S5.客户端redis打流1000并发加速从redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15")
        self.client_channel2.knet_start_redis_benchmark(self.client_ip, c=1000, redis_port=self.port)

        self.info("E5.得出主进程set，get性能")
        ret = self.client_channel2.knet_recv_output(wait_time=30)
        perf = self.client_channel2.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(1000)

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
        self.client_channel2.knet_channel_close()
