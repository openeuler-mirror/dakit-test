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


class TestKnetZerocopy020(BaseTestCase):
    """
    description:knet开启零拷贝，配置dpdk虚拟地址正常，redis一万并发打流正常
    test_case_name: knet开启零拷贝，配置dpdk虚拟地址正常，redis一万并发打流正常
    test_case_number: knet_zerocopy_020
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，零拷贝开关开启，--base-virtaddr=0x100000000
        S2.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7
        S3.客户端打流：redis-benchmark -h 192.168.133.89 -p 6380 -c 10000 -n 10000000 -r 100000 -t get --threads 15
        S4.配置基地址为内存倍数，-base-virtaddr=0x1000000
        S5.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7
    results:
        E1.配置成功
        E2.启动成功
        E3.一万并发打流正常
        E4.配置成功
        E5.启动成功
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
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001
        self.client_ip = self.client_channel.int_info.ip

        self.iperf_zcopy = os.path.join(self.server_channel.remote_items_path, "iperf3_6_zcopy")
        self.iperf3 = os.path.join(self.server_channel.remote_items_path, "iperf3_6")
        self.knet_comm_conf = self.server_channel.knet_comm_conf

        self.server_numamin = self.server_channel.int_info.numaMin
        self.server_numamax = self.server_channel.int_info.numaMax
        self.server_taskset = f"{self.server_numamin + 5}-{self.server_numamin + 15}"
        self.client_numamin = self.client_channel.int_info.numaMin
        self.client_numamax = self.client_channel.int_info.numaMax
        self.client_taskset = f"{self.client_numamin + 5}-{self.client_numamin + 15}"

        self.server_channel.knet_send_cmd("ulimit -HSn 535313")
        self.client_channel.knet_send_cmd("ulimit -n 51026")

    def test_knet_zerocopy_020(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，零拷贝开关开启，--base-virtaddr=0x100000000")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 0
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["proto_stack"]["max_tcpcb"] = 10240
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.knet_comm_conf["dpdk"]["base-virtaddr"] = "--base-virtaddr=0x100000000"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7")
        ret = self.server_channel.knet_start_redis_server(self.ip, task_set=self.server_taskset, redis_port=self.port)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.客户端打流：redis-benchmark -h 192.168.133.89 -p 6380 -c 10000 -n 10000000 -r 100000 -t get --threads 15")
        ret = self.client_channel.test_remote_tcp_port(self.ip, self.port)
        self.assert_that(ret).is_equal_to(0)
        self.client_channel.knet_start_redis_benchmark(self.ip, c=10000, n=10000000, r=100000, redis_port=self.port)

        self.info("E3.一万并发打流正常")
        ret = self.client_channel.knet_recv_output(wait_time=60)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(1000)

        self.info("S4.配置基地址为内存倍数，-base-virtaddr=0x1000000")
        self.server_channel.knet_channel_stop_process()
        time.sleep(2)
        self.knet_comm_conf["dpdk"]["base-virtaddr"] = "--base-virtaddr=0x1000000"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E4.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S5.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port)

        self.info("E5.启动成功")
        self.assert_that(ret).is_not_equal_to("")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
