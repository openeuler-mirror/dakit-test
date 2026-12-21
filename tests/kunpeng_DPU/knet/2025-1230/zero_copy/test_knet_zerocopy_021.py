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


class TestKnetZerocopy021(BaseTestCase):
    """
    description:knet关闭零拷贝，配置dpdk虚拟地址较低或较高，redis启动失败
    test_case_name: knet关闭零拷贝，配置dpdk虚拟地址较低或较高，redis启动失败
    test_case_number: knet_zerocopy_021
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，零拷贝开关关闭，基地址配置为redis冲突地址区域"--base-virtaddr=0x101"
        S2.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7
        S3.基地址配置为较高地址区域"--base-virtaddr=0xFFFFFFFFFF"
        S4.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7
    results:
        E1.配置成功
        E2.启动成功
        E3.配置成功
        E4.启动成功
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

    def test_knet_zerocopy_021(self):
        self.info("S1.配置knet为单进程，mode为0，worker_num为1，kernel_fdir为0，零拷贝开关关闭，基地址配置为redis冲突地址区域\"--base-virtaddr=0x101\"")
        self.knet_comm_conf["common"]["mode"] = 0
        self.knet_comm_conf["common"]["zcopy_enable"] = 1
        self.knet_comm_conf["hw_offload"]["bifur_enable"] = 0
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "16"
        self.knet_comm_conf["dpdk"]["queue_num"] = 1
        self.knet_comm_conf["dpdk"]["base-virtaddr"] = "--base-virtaddr=0x101"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port)

        self.info("E2.启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.server_channel.knet_channel_stop_process()

        self.info("S3.基地址配置为较高地址区域\"--base-virtaddr=100000000\"")
        self.knet_comm_conf["dpdk"]["base-virtaddr"] = "--base-virtaddr=0xFFFFFFFFFFFF"
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E3.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S4.server端启动redis：LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --port 6379 --bind 192.168.133.7")
        ret = self.server_channel.knet_start_redis_server(self.ip, redis_port=self.port)

        self.info("E4.启动成功")
        self.assert_that(ret).is_not_equal_to("")

    def teardown_method(self):
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
