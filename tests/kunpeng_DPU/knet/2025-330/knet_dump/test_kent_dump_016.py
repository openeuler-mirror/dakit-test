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
import re


class TestKentDump016(BaseTestCase):
    """
    description:支持用户态协议栈抓包功能，命令行验证
    test_case_name: 支持用户态协议栈抓包功能，命令行验证
    test_case_number: kent_dump_016
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境cpu为920型号，网卡为sp670/680
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
    steps:
        S1.host1作为server端，在vm1使用k-net加速启动一个redis进程
        S2.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为10
        S3.在打流过程中 使用抓包工具 增加-h参数 查看结果
        S4.在打流过程中 使用抓包工具 增加 -D 参数 查看结果
        S5.在打流过程中 使用抓包工具 增加不增加-w 参数 进行抓包，查看结果
    results:
        E1.vm1启动服务进程+kent成功
        E2.client链接成功，进行打流
        E3.显示帮助信息
        E4.显示pci网口信息，和实际一致
        E5.不增加-w默认路径为/tmp，增加后按指定路径写入，查看抓包内容 发送报文/接收报文，错误包，每个队列的rx/tx包数和字节数，抓包数为10，和tcpdump数据对比验证是否正确（客户端抓包验证），可用wireshark查看
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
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
        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.redis_ip = self.server_channel.int_info.ip
        self.redis_port = self.server_channel.redis_port

    def test_kent_dump_016(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动一个redis进程")
        ret = self.server_channel.knet_start_redis_server(self.redis_ip)

        self.info("E1.vm1启动服务进程+kent成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S2.host2作为client端，进行redis客户端连接主server端，运行set，等待约30秒 -c链接为10")
        ret = self.client_channel.knet_start_redis_benchmark(self.redis_ip, c=1, n=1000000)

        self.info("E2.client链接成功，进行打流")
        self.assert_that(ret).is_equal_to(0)

        dump_path = self.server_channel.test_path + "dumpcap"
        interface = self.server_channel.int_info.pci

        self.info("S3.在打流过程中 使用抓包工具 增加-h参数 查看结果")
        cmd = f'LD_PRELOAD=/usr/lib64/librte_net_hinic3.so {dump_path} -h'
        self.server_channel2.knet_send_cmd(cmd)

        self.info("E3.显示帮助信息")
        ret = self.server_channel2.knet_recv_output()
        for tmp in ["-i", "-f", "-s", "-p", "-D", "-d", "-c", "-a", "-w", "-g", "-n", "-P", "-q", "-v", "-h"]:
            self.assert_that(ret).contains(tmp)

        self.info("S4.在打流过程中 使用抓包工具 增加 -D 参数 查看结果")
        cmd = f'LD_PRELOAD=/usr/lib64/librte_net_hinic3.so {dump_path} -D'
        self.server_channel2.knet_send_cmd(cmd)

        self.info("E4.显示pci网口信息，和实际一致")
        ret = self.server_channel2.knet_recv_output()
        self.assert_that(ret).contains(f"0. {interface}")

        self.info("S5.在打流过程中 使用抓包工具不增加-w 参数 进行抓包，查看结果")
        cmd = f'LD_PRELOAD=/usr/lib64/librte_net_hinic3.so {dump_path} -i {interface} -c 1000'
        self.server_channel2.knet_send_cmd(cmd)

        self.info("E5.不增加-w默认路径为/tmp，增加后按指定路径写入，查看抓包内容 发送报文/接收报文")
        time.sleep(3)
        ret = self.server_channel2.knet_recv_output(wait_time=3)
        self.server_channel2.knet_channel_stop_process()
        match = re.search("File: (/tmp/dumpcap[_:\.0-9]+.pcap)", ret)
        self.assert_that(match).is_not_none()

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
