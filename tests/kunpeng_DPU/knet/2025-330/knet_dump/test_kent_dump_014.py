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


class TestKentDump014(BaseTestCase):
    """
    description:支持用户态协议栈抓包，最多可抓192字节报文报文
    test_case_name: 支持用户态协议栈抓包，最多可抓192字节报文报文
    test_case_number: kent_dump_014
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
        S2.host2作为client端，进行redis客户端连接主server端，运行set，指定-d大于192字节，等待约30秒 -c链接为100
        S3.在打流过程中进行抓包 网口名为正确的被劫持的网口名
    results:
        E1.vm1启动服务进程+kent成功
        E2.client链接成功，进行打流
        E3.最多只能抓包192字节（含报文头）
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
        self.server_channel3 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        # 配置使能多进程,telmetry
        self.knet_comm_conf["common"]["mode"] = 1
        self.knet_comm_conf["proto_stack"]["max_worker_num"] = 2
        self.knet_comm_conf["dpdk"]["telemetry"] = 1
        self.knet_comm_conf["dpdk"]["core_list_global"] = "1-2"
        self.knet_comm_conf["dpdk"]["queue_num"] = 2

        self.server_channel.knet_set_config(self.knet_comm_conf)

        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = 11111
        self.file_name = "knet_dump_014.pcap"

        self.client_channel.knet_send_cmd("ip a")
        self.client_channel.knet_recv_output()
        self.server_channel.knet_send_cmd("ip a")
        self.server_channel.knet_recv_output()

    def test_kent_dump_014(self):
        self.info("S1.host1作为server端，在vm1使用k-net加速启动一个redis进程")
        self.server_channel.knet_send_cmd("knet_mp_daemon &")
        time.sleep(5)
        ret1 = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)
        ret2 = self.server_channel2.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port + 1)

        self.info("E1.vm1启动服务进程+kent成功")
        self.assert_that(ret1).is_not_equal_to("")
        self.assert_that(ret2).is_not_equal_to("")

        # 在打流前先启动抓包进程
        file_name = self.server_channel3.knet_start_dumpcap(w=self.file_name)
        time.sleep(3)

        self.info("S2.host2作为client端，进行redis客户端连接主server端，运行set，指定-d大于192字节，等待约30秒 -c链接为100")
        # 用iperf3来构造大于mtu包长的流量来测试,这样正常是能抓到1500以上包长的报文的
        self.client_channel.knet_start_iperf3_benchmark(self.iperf3_ip, self.iperf3_port, run_bytes=81920, pktlen=4096)
        ret = self.client_channel.knet_recv_output(wait_time=10)

        self.info("E2.client链接成功，进行打流")
        self.assert_that(ret).contains("iperf Done")

        self.info("S3.在打流过程中进行抓包 网口名为正确的被劫持的网口名")
        self.server_channel3.knet_channel_stop_process()

        self.info("E3.最多只能抓包192字节（含报文头）")
        self.server_channel3.knet_send_cmd(f"tcpdump -r {file_name} tcp -e -nn")
        ret = self.server_channel3.knet_recv_output()
        # 报文总长度不大于192
        match = re.findall("IPv4 \(0x0800\), length (\d+):", ret)
        self.server_channel3.knet_print(match)
        self.assert_that(all(int(x) < 192 for x in match)).is_true()

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel3.knet_channel_close()
        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("pkill knet_mp_daemon")
        time.sleep(2)
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
