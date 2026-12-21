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


class TestKnetOffload001(BaseTestCase):
    """
    description:checksum tcp验证
    test_case_name: checksum tcp验证
    test_case_number: knet_offload_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.knet配置文件中，配置checksum为使能 1,有预期结果E1
        S2.启动redis，客户端进行打流，tcp协议报文,有预期结果E2
        S3.使用抓包工具抓包，查看checksum的值,有预期结果E3
        S4.修改配置为不使能，check为0，重复2-3步,有预期结果E4
    results:
        E1.配置正常，启动knet正确
        E2.客户端打流正常，流量正常
        E3.服务端发包 查看抓包内容，checksum因为卸载了报文，checksum为错误值
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境cpu为920型号，网卡为sp670/680")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = 6379

        self.file_name = "knet_offload_001.pcap"

    def test_knet_offload_001(self):
        self.info("S1.knet配置文件中，配置checksum为使能 1,有预期结果E1")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 1
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置正常，启动knet正确")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.启动redis，客户端进行打流，tcp协议报文,有预期结果E2")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)

        # 在打流前先启动抓包进程
        file_name = self.server_channel2.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        self.client_channel.knet_start_iperf3_benchmark(self.redis_ip, self.redis_port, run_time=10)
        ret = self.client_channel.knet_recv_output(wait_time=12)

        self.info("S3.使用抓包工具抓包，查看checksum的值,有预期结果E2")
        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_send_cmd(f"tcpdump -r {file_name} tcp -vv")
        ret = self.server_channel2.knet_recv_output()

        self.info("E2.服务端发包 查看抓包内容，checksum因为卸载了报文，checksum为错误值")
        self.assert_that(ret).contains("incorrect")

        self.info("S4.修改配置为不使能，check为0，重复2-3步,有预期结果E3")
        self.knet_comm_conf["hw_offload"]["tcp_checksum"] = 0
        self.server_channel.knet_set_config(self.knet_comm_conf)

        ret = self.server_channel.knet_start_redis_server(self.redis_ip, redis_port=self.redis_port)
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(3)
        # 在打流前先启动抓包进程
        file_name = self.server_channel2.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        self.client_channel.knet_start_iperf3_benchmark(self.redis_ip, self.redis_port, run_time=10)
        ret = self.client_channel.knet_recv_output(wait_time=12)

        self.server_channel2.knet_channel_stop_process()
        self.server_channel.knet_channel_stop_process()
        self.server_channel2.knet_send_cmd(f"tcpdump -r {file_name} tcp -vv")
        ret = self.server_channel2.knet_recv_output()

        self.info("E3.服务端发包 查看抓包内容，checksum因为未使能checksum，checksum为正确值")
        self.assert_that(ret).does_not_contain("incorrect")

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
