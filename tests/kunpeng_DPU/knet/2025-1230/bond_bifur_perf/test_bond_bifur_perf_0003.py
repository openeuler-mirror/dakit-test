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
import re


class TestBondBifurPerf0003(BaseTestCase):
    """
    description:tperf零拷贝性能测试
    test_case_name: tperf零拷贝性能测试
    test_case_number: bond_bifur_perf_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值
    steps:
        S1.参考验收文档里的命令，服务端劫持启动tperf_knetzcopy（不同并发需要配置不同队列数）服务端，有预期结果E1
    results:
        E1.启动成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值")
        self.server, self.client = init_env

        self.client_channel = KnetChannel(self.server)
        self.server_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.server_knet_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.server_knet_conf)

        self.client_knet_conf = self.client_channel.knet_comm_conf
        self.client_channel.knet_set_config(self.client_knet_conf)

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.bond_server_ip = self.client.bond_ip
        self.bond_client_ip = self.server.bond_ip

        self.server_port = 11111
        self.bench_type = "tperf_knetzcopy"
        self.tperf_knetzcopy = self.server.demo_path["tperf_knetzcopy"]

    def test_bond_bifur_perf_0003(self):
        configs = [
            [1, 1, 33.8, "-P 58532"],
            [2, 2, 44.1, "-P 49452,51502"],
            [4, 4, 84, "-P 55118,64678,54354,55236"],
            [8, 8, 130.9, "-P 54507,50812,58695,50952,55953,54859,51845,48269"]
        ]
        queue_list = [
            [f"{self.server_numamin + 16}", f"{self.client_numamin + 16}"],
            [f"{self.server_numamin + 16}-{self.server_numamin + 17}", f"{self.client_numamin + 16}-{self.client_numamin + 17}"],
            [f"{self.server_numamin + 16}-{self.server_numamin + 19}", f"{self.client_numamin + 16}-{self.client_numamin + 19}"],
            [f"{self.server_numamin + 16}-{self.server_numamin + 23}", f"{self.client_numamin + 16}-{self.client_numamin + 23}"]
        ]
        strat_core_list = [
            [f"{self.server_numamin + 17}", f"{self.client_numamin + 17}"],
            [f"{self.server_numamin + 18}", f"{self.client_numamin + 18}"],
            [f"{self.server_numamin + 12}", f"{self.client_numamin + 12}"],
            [f"{self.server_numamin + 8}", f"{self.client_numamin + 8}"]
        ]
        taskset_list = [
            [f"{self.server_numamin + 17}-{self.server_numamin + 31}", f"{self.client_numamin + 17}-{self.client_numamin + 31}"],
            [f"{self.server_numamin + 18}-{self.server_numamin + 31}", f"{self.client_numamin + 18}-{self.client_numamin + 31}"],
            [f"{self.server_numamin + 12}-{self.server_numamin + 15}", f"{self.client_numamin + 12}-{self.client_numamin + 15}"],
            [f"{self.server_numamin + 8}-{self.server_numamin + 15}", f"{self.client_numamin + 8}-{self.client_numamin + 15}"]
        ]


        perf_list = []
        for config, queues, taskset, start_core in zip(configs, queue_list, taskset_list, strat_core_list):
            for knet_conf in [self.server_knet_conf, self.client_knet_conf]:
                knet_conf["common"]["cothread_enable"] = 0
                knet_conf["common"]["zcopy_enable"] = 1
                knet_conf["proto_stack"]["max_worker_num"] = config[0]
                knet_conf["dpdk"]["queue_num"] = config[1]

            self.server_knet_conf["dpdk"]["core_list_global"] = queues[0]
            self.client_knet_conf["dpdk"]["core_list_global"] = queues[1]

            server_cmd = (f"taskset -c {taskset[0]} {self.tperf_knetzcopy} -s "
                          f"-l {self.bond_server_ip} -p {self.server_port} -n {config[0]} -S {start_core[0]}")

            client_cmd = (f"taskset -c {taskset[1]} {self.tperf_knetzcopy} -l {self.bond_client_ip} -c {self.bond_server_ip} -p {self.server_port} "
                          f"-m 4096 -n {config[0]} -N {config[0]} -S {start_core[1]} -t write -d 31 {config[3]}")

            self.info("S1.参考验收文档里的命令，客户端劫持tperf_knetzcopy进行4096包长，1,2,4,8并发打流（不同并发可能需要指定cport），有预期结果E1")
            avg_perf = self.tperf_benchmark(self.server_channel, self.client_channel, server_cmd, client_cmd)
            self.server_channel.write_excel_bifur_bond_perf(self.bench_type, config[0], config[2], avg_perf)
            perf_list.append([avg_perf, config[2]])

            self.info("E1.性能满足基线值，1-8并发基线性能分别为33.8，44.1，84，130.9")
            self.assert_that(avg_perf).is_greater_than(config[2])
        KnetChannel.knet_print("----- tperf_knetzcopy benchmark: -----")
        KnetChannel.knet_print(perf_list)

    def tperf_benchmark(self, server_channel: KnetChannel, client_channel: KnetChannel, server_cmd, client_cmd):
        # 修改配置文件
        server_channel.knet_set_config(self.server_knet_conf)
        client_channel.knet_set_config(self.client_knet_conf)

        self.info("S1.参考验收文档里的命令，服务端劫持启动tperf_knetzcopy（不同并发需要配置不同队列数）服务端，有预期结果E1")
        buff = server_channel.knet_channel_start_process(server_cmd, expect_output="Listening on", wait_time=10)
        
        self.info("E1.启动成功")
        self.assert_that(buff).is_not_equal_to("")

        
        client_channel.knet_send_cmd(client_cmd)
        buff = client_channel.knet_recv_output(wait_time=40)

        # 关闭服务端
        server_channel.knet_channel_stop_process()

        # 获取打流性能平均值
        avg_perf = server_channel.get_tperf_performance(buff)
        return avg_perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

