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
from conftest import knetUserBond


class TestKnetBond015(BaseTestCase):
    """
    description:knet配置文件中，bond配置正常，打小于mtu的包
    test_case_name: knet配置文件中，bond配置正常，打小于mtu的包
    test_case_number: knet_bond_015
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署完成
        P2.软件包正常安装
    steps:
        S1.服务端配置文件中bond_enable为1，bdf_nums配置正常，mac配置为pf1的mac，mtu值为3000
        S2.server端，使用k-net加速启动一个iperf3进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w a.pcap -f "udp"
        S3.对端启动iperf3打udp大包 iperf3 -k 10 -l 2500 -u -c 192.168.133.100（对端ip）
        S4.保存抓包文件 并使用wireshark查看
        S5.对端启动redis打tcp大包 iperf3 -k 10 -l 5000 -c 192.168.133.100（对端ip）
        S6.保存抓包文件 并使用wireshark查看
    results:
        E1.配置成功
        E2.iperf3+knet启动成功
        E3.打流成功
        E4.抓包查看报文正常
        E5.打流成功
        E6.抓包查看报文正常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 13
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署完成")
        self.info("P2.软件包正常安装")
        self.server, self.server2, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server2)
        self.client_channel = KnetChannel(self.client)

        self.ip = self.server_channel.int_info.ip
        self.port = 10001

        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.server_channel.knet_set_config(self.knet_comm_conf)

        # 配置客户端mtu 3000
        self.client_channel.knet_send_cmd(f"ip link set mtu 3000 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        if "mtu 3000" not in ret:
            KnetChannel.knet_print_failed("配置客户端mtu失败!")
            self.assert_that(1).is_equal_to(0)
        self.client_channel.knet_set_temp_port(self.client_channel.int_info)

    def test_knet_bond_015(self):
        self.info("S1.服务端配置文件中bond_mode为1，bdf_nums，mac配置为pf1的mac，mtu值为3000")
        self.knet_comm_conf["interface"]["user_bond_enable"] = 1
        self.knet_comm_conf["interface"]["mac"] = self.server_channel.int_info.mac
        self.knet_comm_conf["interface"]["mtu"] = 3000
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.server端，使用k-net加速启动一个iperf3进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w b.pcap -f \"udp\"")
        ret = self.server_channel.knet_start_iperf3_server(self.ip, self.port, wait_time=10)

        self.info("E2.iperf3+knet启动成功")
        self.assert_that(ret).is_not_equal_to("")
        time.sleep(10)

        # 测试大于1500的包长能否ping通
        self.client_channel.knet_send_cmd(f"ping -c 3 -M do -s 2000 {self.ip}")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("0% packet loss")
        self.assert_that(ret).does_not_contain("100% packet loss")

        # 开启抓包
        file_name = self.server_channel2.knet_start_dumpcap(w="knet_bond_015_iperf.pcap")
        time.sleep(3)

        self.info("S3.对端启动iperf3打udp大包 iperf3 -k 10 -l 2500 -u -c 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port} -k 10 -l 2500 -u ")

        self.info("E3.打流成功")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("0/10 (0%)")

        self.info("S4.保存抓包文件 并使用wireshark查看是否分片")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(2)
        ret = knetUserBond.check_packets_segment(self.server_channel2, file_name, "udp", 3000, "udp", pktlen=2500)

        self.info("E4.抓包查看报文正常")
        self.assert_that(ret).is_equal_to(0)

        # 开启抓包
        file_name = self.server_channel2.knet_start_dumpcap(w="knet_bond_014_iperf.pcap")
        time.sleep(3)

        self.info("S5.对端启动redis打tcp大包 iperf3 -k 10 -l 5000 -c 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"iperf3 -c {self.ip} -p {self.port} -k 10 -l 5000")

        self.info("E5.打流成功")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        perf = self.client_channel.get_iperf3_performance(ret, p=1)
        self.assert_that(perf).is_greater_than(0)

        self.info("S6.保存抓包文件 并使用wireshark查看是否分片")
        self.server_channel2.knet_channel_stop_process()
        time.sleep(2)
        ret = knetUserBond.check_packets_segment(self.server_channel2, file_name, "tcp", 3000, "tcp", pktlen=5000)

        self.info("E6.抓包查看报文正常")
        self.assert_that(ret).is_equal_to(0)

    def teardown_method(self):
        self.server_channel.knet_channel_stop_process()
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        if "mtu 1500" not in ret:
            KnetChannel.knet_print_failed("恢复客户端mtu失败!")
        self.client_channel.knet_set_temp_port(self.client_channel.int_info)
        self.server_channel.knet_channel_close()
        self.server_channel2.knet_channel_close()
        self.client_channel.knet_channel_close()
