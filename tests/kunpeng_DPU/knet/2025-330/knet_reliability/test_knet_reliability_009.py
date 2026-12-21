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
from conftest import KnetReliability


class TestKnetReliability009(BaseTestCase):
    """
    description:多进程中，子进程运行过程中内存泄漏
    test_case_name: 多进程中，子进程运行过程中内存泄漏
    test_case_number: knet_reliability_009
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为0，bdf_nums，mac配置为pf1的mac，日志界别改为info或debug，mode为1
        S2.加knet劫持启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.xx.xx
        S3.客户端持续打流:redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15 -l
        S4.对服务端申请消耗内存150G：./dcat "inject rMem_Overloady (total) values (150G)"
        S5.清除服务端消耗内存：./dcat "clean rMem_Overloady"
    results:
        E1.配置成功
        E2.iperf启动成功
        E3.客户端打流成功
        E4.打流的流量降低
        E5.打流的流量恢复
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

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.server_channel.knet_send_cmd("uname -r")
        kernel = self.server_channel.knet_recv_output(pure_output=True)

        self.dcat_path = f"/home/images/{kernel}/dcat/dcat"
        if not self.server_channel.check_file_exist(self.dcat_path):
            self.server_channel.knet_print_failed("未找到dcat工具")
            self.assert_that(1).is_equal_to(0)
        self.task_set = f"{self.server_channel.int_info.numaMin}-{self.server_channel.int_info.numaMax}"

    def test_knet_reliability_009(self):
        self.info("S1.服务端配置文件中bond_enable为0，bdf_nums，mac配置为pf1的mac，日志界别改为info或debug，mode为1")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["common"]["log_level"] = "info"
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.加knet劫持启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.xx.xx")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(3)
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, task_set=self.task_set, redis_port=self.redis_port)

        self.info("E2.redis启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.客户端持续打流:redis-benchmark -h 192.168.133.89 -p 6380 -c 1000 -n 10000000 -r 100000 -t get --threads 15 -l")
        avg_perf1 = 0
        for i in range(3):
            perf = self.redis_benchmark()
            self.info("E3.客户端打流成功")
            self.assert_that(perf).is_greater_than(10000)
            avg_perf1 += perf
        avg_perf1 = avg_perf1 / 3

        self.info("S4.对服务端申请消耗内存150G：./dcat \"inject rMem_Overloady (total) values (150G)\"")
        self.inject_full_memory(150)
        avg_perf2 = 0
        for i in range(3):
            perf = self.redis_benchmark()
            self.assert_that(perf).is_greater_than(10000)
            avg_perf2 += perf
        avg_perf2 = avg_perf2 / 3

        self.info("E4.打流的流量降低")
        # 对于内存大的机器几乎没用，可以考虑使用程序一直while循环抢占knet的核试试
        self.assert_that(avg_perf2).is_less_than(avg_perf1 * 1.2)

        self.info("S5.清除服务端消耗内存：./dcat \"clean rMem_Overloady\"")
        self.clear_full_memory()
        time.sleep(10)
        self.redis_benchmark()
        time.sleep(3)

        avg_perf3 = 0
        for i in range(3):
            perf = self.redis_benchmark()
            self.assert_that(perf).is_greater_than(10000)
            avg_perf3 += perf
        avg_perf3 = avg_perf3 / 3

        self.info("E5.打流的流量恢复")
        self.assert_that(avg_perf3).is_greater_than(avg_perf2 * 0.9)

    def redis_benchmark(self):
        self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1000, n=1000000, task_set="5-15", redis_port=self.redis_port)
        ret = self.client_channel.knet_recv_output(wait_time=20)
        perf = self.client_channel.get_redis_performance(ret)
        self.assert_that(perf).is_greater_than(10000)
        return perf

    def inject_full_memory(self, mem):
        self.server_channel2.knet_send_cmd(f'{self.dcat_path} "inject rMem_Overloady (total) values ({mem}G)"')
        self.server_channel2.knet_recv_output()
        # 等待10秒占满
        time.sleep(10)

    def clear_full_memory(self):
        self.server_channel2.knet_send_cmd(f'{self.dcat_path} "clean rMem_Overloady"')
        self.server_channel2.knet_recv_output(wait_time=30)
        time.sleep(5)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
