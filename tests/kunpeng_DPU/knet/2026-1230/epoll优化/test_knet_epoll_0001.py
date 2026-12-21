# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


class TestKnetEpoll0001(BaseTestCase):
    """
    description:redis使用knet多队列打流对比内核性能
    test_case_name: redis使用knet多队列打流对比内核性能
    test_case_number: knet_epoll_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1. 双端redis安装完毕，服务端knet安装完毕，能ping通
    steps:
        S1.服务端执行：taskset -c 0-15 redis-server --port 6380 --bind 服务端业务IP，有预期结果E1
        S2.客户端执行：taskset -c 0-15 redis-benchmark -h 服务端业务IP -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15，有预期结果E2
        S3.服务端接管对应网卡，并修改knet配置(配置8个队列)，有预期结果E3
        S4.服务端执行：taskset -c 0-15 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server --port 6380 --bind 服务端业务IP，有预期结果E4
        S5.客户端执行：taskset -c 0-15 redis-benchmark -h 服务端业务IP -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15，有预期结果E5
    results:
        E1.服务端内核态启动正常
        E2.打流正常，记录性能R1
        E3.网卡接管成功
        E4.服务端启动正常
        E5.打流正常且性能比内核态性能R1提升至少50%
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1. 双端redis安装完毕，服务端knet安装完毕，能ping通")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.telemetry_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        # 环境参数由平台注入，不在用例里写死地址
        self.redis_ip = self.server_channel.int_info.ip
        # 以下取值来自表格步骤（S1/S2/S3/S5 明文给出）
        self.redis_port = 6380
        self.task_set = "0-15"
        self.concurrency = 1000
        self.total_requests = 10000000
        self.key_range = 100000
        self.benchmark_threads = 15
        self.queue_num = 8
        self.perf_kernel = 0.0

    def test_knet_epoll_0001(self):
        self.info("S1.服务端执行：taskset -c 0-15 redis-server --port 6380 --bind 服务端业务IP，有预期结果E1")
        ret_kernel = self.server_channel.knet_start_redis_server(self.redis_ip,
                                                                hijack=False,
                                                                task_set=self.task_set,
                                                                redis_port=self.redis_port)

        self.info("E1.服务端内核态启动正常")
        self.assert_that(ret_kernel).is_not_empty()

        self.info("S2.客户端执行：taskset -c 0-15 redis-benchmark -h 服务端业务IP -p 6380 -c 1000 -n 10000000 "
                  "-r 100000 -t get --threads 15，有预期结果E2")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip,
                                                      t="get",
                                                      c=self.concurrency,
                                                      n=self.total_requests,
                                                      r=self.key_range,
                                                      threads=self.benchmark_threads,
                                                      task_set=self.task_set,
                                                      redis_port=self.redis_port)
        buff_kernel = self.client_channel.knet_recv_output(wait_time=120)
        self.perf_kernel = self.client_channel.get_redis_performance(buff_kernel)

        self.info("E2.打流正常，记录性能R1")
        self.assert_that(self.perf_kernel).is_not_equal_to(-1)
        self.assert_that(self.perf_kernel).is_greater_than(0)

        # 补全：切换到 knet 前先停掉内核态 redis，避免端口与网卡状态冲突
        self.server_channel.knet_channel_stop_process()

        self.info("S3.服务端接管对应网卡，并修改knet配置(配置8个队列)，有预期结果E3")
        bind_ret = self.server_channel.knet_set_dpdk_bind_port(self.server_channel.int_info)
        # 直接复用 setup 里已注入接口信息（bdf/mac/ip）的配置，不能用 knet_get_self_config()，
        # 该方法会重置为默认配置，导致 knet 初始化到错误的网口
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_interface_conf(self.knet_comm_conf, self.server_channel.int_info)
        self.knet_comm_conf["dpdk"]["queue_num"] = self.queue_num
        conf_ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.网卡接管成功")
        self.assert_that(bind_ret).is_equal_to(0)
        self.assert_that(conf_ret).is_equal_to(0)

        self.info("S4.服务端执行：taskset -c 0-15 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server "
                  "--port 6380 --bind 服务端业务IP，有预期结果E4")
        ret_knet = self.server_channel.knet_start_redis_server(self.redis_ip,
                                                               hijack=True,
                                                               task_set=self.task_set,
                                                               redis_port=self.redis_port)

        self.info("E4.服务端启动正常")
        self.assert_that(ret_knet).is_not_empty()

        self.info("S5.客户端执行：taskset -c 0-15 redis-benchmark -h 服务端业务IP -p 6380 -c 1000 -n 10000000 "
                  "-r 100000 -t get --threads 15，有预期结果E5")
        self.client_channel.knet_start_redis_benchmark(self.redis_ip,
                                                      t="get",
                                                      c=self.concurrency,
                                                      n=self.total_requests,
                                                      r=self.key_range,
                                                      threads=self.benchmark_threads,
                                                      task_set=self.task_set,
                                                      redis_port=self.redis_port)
        buff_knet = self.client_channel.knet_recv_output(wait_time=120)
        perf_knet = self.client_channel.get_redis_performance(buff_knet)

        self.info("E5.打流正常且性能比内核态性能R1提升至少50%")
        self.assert_that(perf_knet).is_not_equal_to(-1)
        self.assert_that(perf_knet).is_greater_than(0)
        self.assert_that(perf_knet).is_greater_than_or_equal_to(self.perf_kernel * 1.5)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.server_channel.knet_channel_close()
        self.telemetry_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
