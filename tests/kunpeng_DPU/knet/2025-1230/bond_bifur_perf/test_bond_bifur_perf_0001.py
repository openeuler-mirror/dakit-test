# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from lib.dpu.get_env import env
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re


class TestBondBifurPerf0001(BaseTestCase):
    """
    description:iperf性能测试
    test_case_name: iperf性能测试
    test_case_number: bond_bifur_perf_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.双端组好bond组网，mode4，使能流分叉功能，模板三，knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，参考验收文档，配置maxmbuff,sendbuff等配置项为对应值
    steps:
        S1.参考验收文档里的命令，劫持启动iperf（不同并发需要配置不同队列数）服务端，有预期结果E1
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
        self.info("P1.双端组好bond组网，mode4，使能流分叉功能，模板三，knet配置文件使能流分叉，开启tso,lro,checksum，并指定bond其中一个网口，参考验收文档，配置maxmbuff,sendbuff等配置项为对应值")
        self.server, self.client = init_env

        self.client_channel = KnetChannel(self.server)
        self.server_channel = KnetChannel(self.client)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.bond_server_ip = self.client.bond_ip
        self.bond_client_ip = self.server.bond_ip
        self.server_port = 11111
        self.bench_type = "iperf"

    def test_bond_bifur_perf_0001(self):
        configs = [
            [1, 1, f"{self.server_numamin + 16}", 18, f"taskset -c {self.client_numamin + 16}-{self.client_numamin + 25} iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l 4096 -P 1"],
            [2, 2, f"{self.server_numamin + 16}-{self.server_numamin + 17}", 33, f"taskset -c {self.client_numamin + 16}-{self.client_numamin + 25} iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l 4096 -P 2"],
            [4, 4, f"{self.server_numamin + 16}-{self.server_numamin + 19}", 59, f"taskset -c {self.client_numamin + 16}-{self.client_numamin + 25} iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l 4096 -P 4 --cport 33348"],
            [8, 8, f"{self.server_numamin + 16}-{self.server_numamin + 23}", 98, f"taskset -c {self.client_numamin + 16}-{self.client_numamin + 25} iperf3 -c {self.bond_server_ip} -p {self.server_port} -t 30 -b 0 -l 4096 -P 8 --cport 33340"]
        ]

        perf_list = []
        for config in configs:
            self.knet_comm_conf["common"]["cothread_enable"] = 0
            self.knet_comm_conf["common"]["zcopy_enable"] = 0
            self.knet_comm_conf["proto_stack"]["max_worker_num"] = config[0]
            self.knet_comm_conf["dpdk"]["queue_num"] = config[1]
            self.knet_comm_conf["dpdk"]["core_list_global"] = config[2]
            cmd = config[4]

            self.info("S1.参考验收文档里的命令，对iperf进行4096包长，1,2,4,8并发打流（不同并发可能需要指定cport），有预期结果E1")
            avg_perf = self.iperf_benchmark(self.server_channel, self.client_channel, cmd, config[0])
            KnetChannel.knet_print(f"{config[0]}并发打流结果: {avg_perf}/{config[3]}")
            self.server_channel.write_excel_bifur_bond_perf(self.bench_type, config[0], config[3], avg_perf)
            perf_list.append([avg_perf, config[3]])

            self.info("E1.性能满足基线值，1-8并发分别为18，33，59，98")
            self.assert_that(avg_perf).is_greater_than(config[3])

        KnetChannel.knet_print("----- iperf benchmark: -----")
        KnetChannel.knet_print(perf_list)

    def iperf_benchmark(self, server_channel: KnetChannel, client_channel: KnetChannel, client_cmd, p):
        # 修改配置文件
        server_channel.knet_set_config(self.knet_comm_conf)

        self.info("S1.参考验收文档里的命令，劫持启动iperf（不同并发需要配置不同队列数）服务端，有预期结果E1")
        ret = server_channel.knet_start_iperf3_server(self.bond_server_ip,
                                                      self.server_port,
                                                      task_set=f"{self.server_numamin + 5}-{self.server_numamin + 15}")
        
        self.info("E1.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        client_channel.knet_send_cmd(client_cmd)
        buff = client_channel.knet_recv_output(special_end="iperf Done.", wait_time=30)

        # 关闭服务端
        server_channel.knet_channel_stop_process()

        # 获取打流性能平均值
        avg_perf = server_channel.get_iperf3_performance(buff, p)
        return avg_perf

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

