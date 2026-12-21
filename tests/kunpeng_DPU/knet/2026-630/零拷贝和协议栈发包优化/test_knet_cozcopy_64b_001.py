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


class TestKnetCozcopy64b001(BaseTestCase):
    """
    description:劫持场景下共线程+零拷贝tperf 64B性能测试
    test_case_name: 劫持场景下共线程+零拷贝tperf 64B性能测试
    test_case_number: knet_cozcopy_64b_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.OS：openeuler 2203 LTS SP4,dpdk：21.11,服务器：920 7260
    steps:
        S1.knet劫持启动tperf_knetcozcopy，使用零拷贝+共线程模式，在64B数据长度下进行读/写打流，有预期结果E1
    results:
        E1.读和写性能达到2.2Gbps
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 17
    """
    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.OS：openeuler 2203 LTS SP4,dpdk：21.11,服务器：920 7260")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.tperf_knetcozcopy = f"{self.server_channel.remote_items_path}tperf_knetcozcopy"
        self.server_ip = self.server_channel.int_info.ip
        self.client_ip = self.client_channel.int_info.ip
        self.port = 11111

        # 两边都安装的有tperf
        ret = self.server_channel.check_file_exist(self.tperf_knetcozcopy)
        self.assert_that(ret).is_equal_to(True)
        ret = self.client_channel.check_file_exist(self.tperf_knetcozcopy)
        self.assert_that(ret).is_equal_to(True)

        self.server_numamin = self.server_channel.int_info.numaMin
        self.client_numamin = self.client_channel.int_info.numaMin

        self.server_channel.knet_set_temp_port(self.server_channel.int_info)
        self.client_channel.knet_set_temp_port(self.client_channel.int_info)
        self.server_channel.ping_remote(self.client_ip)

        # 配置双端劫持
        self.preapare_dpdk_bind(self.server_channel)
        self.preapare_dpdk_bind(self.client_channel)

    def test_knet_cozcopy_64b_001(self):
        self.info("S1.knet劫持启动tperf_knetcozcopy，使用零拷贝+共线程模式，在64B数据长度下进行读/写打流，有预期结果E1")
        server_taskset = f"{self.server_numamin}-{self.server_numamin + 10}"
        client_taskset = f"{self.client_numamin}-{self.client_numamin + 10}"

        server_cmd = (f"taskset -c {server_taskset} {self.tperf_knetcozcopy} -s "
                      f"-l {self.server_ip} -p {self.port} -n 1 -S {self.server_numamin + 11}")

        # 先打一次流
        client_cmd = (f"taskset -c {client_taskset} {self.tperf_knetcozcopy} -l {self.client_ip} -c {self.server_ip} -p {self.port} "
                        f"-m 64 -n 1 -N 1 -S {self.client_numamin + 11} -t write -d 31")
        buff = self.server_channel.knet_channel_start_process(server_cmd, expect_output="Listening on", wait_time=10)
        self.assert_that(buff).is_not_equal_to("")
        self.client_channel.knet_send_cmd(client_cmd)
        buff = self.client_channel.knet_recv_output(wait_time=40)
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        time.sleep(3)

        for run_type in ["write", "read"]:
            client_cmd = (f"taskset -c {client_taskset} {self.tperf_knetcozcopy} -l {self.client_ip} -c {self.server_ip} -p {self.port} "
                        f"-m 64 -n 1 -N 1 -S {self.client_numamin + 11} -t {run_type} -d 31")

            buff = self.server_channel.knet_channel_start_process(server_cmd, expect_output="Listening on", wait_time=10)
            self.assert_that(buff).is_not_equal_to("")

            # 客户端打流
            self.client_channel.knet_send_cmd(client_cmd)
            buff = self.client_channel.knet_recv_output(wait_time=40)

            # 关闭服务端
            self.server_channel.knet_channel_stop_process()

            # 获取打流性能平均值
            avg_perf = self.server_channel.get_tperf_performance(buff, run_type)

            self.info("E1.读和写性能达到2.2Gbps")
            self.assert_that(avg_perf).is_greater_than(2.2)

            self.server_channel.knet_channel_stop_process()
            self.client_channel.knet_channel_stop_process()
            time.sleep(3)

    def preapare_dpdk_bind(self, channel: KnetChannel):
        # 配置劫持
        ret = channel.knet_set_dpdk_bind_port(channel.int_info)
        self.assert_that(ret).is_equal_to(0)
        channel.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        channel.knet_set_config(channel.knet_comm_conf)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_channel_stop_process()
        self.server_channel.knet_unbind_dpdk_port(self.server_channel.int_info)
        self.client_channel.knet_unbind_dpdk_port(self.client_channel.int_info)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()

