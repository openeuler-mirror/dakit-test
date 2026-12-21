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


class TestBondBifurPerf0002(BaseTestCase):
    """
    description:terpf性能测试
    test_case_name: terpf性能测试
    test_case_number: bond_bifur_perf_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，双端使能流分叉功能，模板三，双端knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，双端参考验收文档，配置maxmbuff,sendbuff等配置项为对应值
    steps:
        S1.参考验收文档里的命令，服务端劫持启动tperf_os（不同并发需要配置不同队列数）服务端，有预期结果E1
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

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.bond_server_ip = self.server.bond_ip
        self.bond_client_ip = self.client.bond_ip

        self.server_port = 11111
        self.bench_type = "tperf_os"
        self.tperf_os = self.server.demo_path["tperf_os"]

    def test_bond_bifur_perf_0002(self):
        configs = [
            [1, 1, f"{self.server_numamin + 16}", 17.26, f"{self.server_numamin + 17}-{self.server_numamin + 31}", f"{self.server_numamin + 17}", ""],
            [2, 2, f"{self.server_numamin + 16}-{self.server_numamin + 17}", 30.1, f"{self.server_numamin + 18}-{self.server_numamin + 31}", f"{self.server_numamin + 18}", "-P 33910,20580"],
            [4, 4, f"{self.server_numamin + 16}-{self.server_numamin + 19}", 60, f"{self.server_numamin + 12}-{self.server_numamin + 15}", f"{self.server_numamin + 12}", "-P 33941,20622,12892,6961"],
            [8, 8, f"{self.server_numamin + 16}-{self.server_numamin + 23}", 107.4, f"{self.server_numamin + 8}-{self.server_numamin + 15}", f"{self.server_numamin + 8}", "-P 40297,40474,40347,40173,40237,40473,40083,40174"]
        ]

        perf_list = []
        for config in configs:
            self.knet_comm_conf["common"]["cothread_enable"] = 0
            self.knet_comm_conf["common"]["zcopy_enable"] = 0
            self.knet_comm_conf["proto_stack"]["max_worker_num"] = config[0]
            self.knet_comm_conf["dpdk"]["queue_num"] = config[1]
            self.knet_comm_conf["dpdk"]["core_list_global"] = config[2]
            server_cmd = (f"taskset -c {config[4]} env LD_PRELOAD=/usr/lib64/libknet_frame.so {self.tperf_os} -s "
                          f"-l {self.bond_server_ip} -p {self.server_port} -n {config[0]} -S {config[5]}")

            client_cmd = (f"taskset -c {self.client_numamin + 16}-{self.client_numamin + 31} {self.tperf_os} -l {self.bond_client_ip} -c {self.bond_server_ip} -p {self.server_port} -m 4096 "
                          f"-n {config[0]} -N {config[0]} -S {self.client_numamin + 16} -t write -d 31 {config[6]}")

            self.info("S1.参考验收文档里的命令，客户端劫持tperf_os进行4096包长，1,2,4,8并发打流（不同并发可能需要指定cport），有预期结果E1")
            avg_perf = self.tperf_benchmark(self.server_channel, self.client_channel, server_cmd, client_cmd)
            self.server_channel.write_excel_bifur_bond_perf(self.bench_type, config[0], config[3], avg_perf)
            perf_list.append([avg_perf, config[3]])

            self.info("E1.性能满足基线值，1-8并发基线性能分别为17.26，30.1，60，107.4")
            self.assert_that(avg_perf).is_greater_than(config[3])

        KnetChannel.knet_print("----- tperf_os benchmark: -----")
        KnetChannel.knet_print(perf_list)

    def tperf_benchmark(self, server_channel: KnetChannel, client_channel: KnetChannel, server_cmd, client_cmd):
        # 修改配置文件
        server_channel.knet_set_config(self.knet_comm_conf)
        
        self.info("S1.参考验收文档里的命令，服务端劫持启动tperf_os（不同并发需要配置不同队列数）服务端，有预期结果E1")
        buff = server_channel.knet_channel_start_process(server_cmd, expect_output="Listening on", wait_time=10)
        
        self.info("E1.启动成功")
        self.assert_that(buff).is_not_equal_to("")

        # 客户端打流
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

