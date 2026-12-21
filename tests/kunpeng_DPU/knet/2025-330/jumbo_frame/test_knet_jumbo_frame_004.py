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
from conftest import knetJumoboFrame


class TestKnetJumboFrame004(BaseTestCase):
    """
    description:配置mtu3000打大于mtu的包
    test_case_name: 配置mtu3000打大于mtu的包
    test_case_number: knet_jumbo_frame_004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境信息os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920
        P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件
        P3.已配置好对应虚机并且进行vf直通场景组网
        P4.host1和host2可通信组网正常
        P5.创建虚机规格为2u8g
        P6.已编译好抓包工具且可正常使用，且修改客户端mtu，本端host的mtu，虚机网口mtu均为3000
    steps:
        S1.配置knet配置文件中，mtu值为1500（小于dpdk的默认值2048）
        S2.host1作为server端，在vm1使用k-net加速启动一个iperf3进程，并启动抓包
        S3.对端启动iperf3打udp大包 iperf3 -k 100 -l 5000 -u -c 192.168.133.100（对端ip）
        S4.保存抓包文件 并使用wireshark查看是否分片
        S5.host1作为server端，在vm1使用k-net加速启动一个iperf3进程，并启动抓包
        S6.对端启动redis打tcp大包 iperf3 -k 100 -l 5000 -c 192.168.133.100（对端ip）
        S7.保存抓包文件 并使用wireshark查看是否分片
    results:
        E1.配置成功
        E2.redis+iperf3启动成功，抓包成功
        E3.打流成功
        E4.大包被分成多个不超出mtu的小包
        E5.iperf3+knet启动成功，抓包成功
        E6.打流成功
        E7.收到的包均不超出mtu
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境信息os:openEuler 22.03 sp4 网卡：sp670/sp680 cpu：鲲鹏920")
        self.info("P2.已安装对应网卡驱动，dpdk，redis，knet、histack包，已配置好大页内存等前置条件")
        self.info("P3.已配置好对应虚机并且进行vf直通场景组网")
        self.info("P4.host1和host2可通信组网正常")
        self.info("P5.创建虚机规格为2u8g")
        self.info("P6.已编译好抓包工具且可正常使用，且修改客户端mtu，本端host的mtu，虚机网口mtu均为3000")
        self.server, self.client = init_env

        self.server_channel = KnetChannel(self.server)
        self.server_channel2 = KnetChannel(self.server)
        self.client_channel = KnetChannel(self.client)
        self.iperf3_ip = self.server_channel.int_info.ip
        self.iperf3_port = 10000

    def test_knet_jumbo_frame_004(self):
        self.info("S1.配置knet配置文件中，mtu值为1500（小于dpdk的默认值2048）")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["mtu"] = 1500
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        # 客户端也需要配置相同大小mtu
        self.client_channel.knet_send_cmd(f"ip link set mtu 1500 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        ret = self.client_channel.knet_recv_output()
        self.assert_that(ret).contains("mtu 1500")

        self.info("S2.host1作为server端，在vm1使用k-net加速启动一个iperf3进程，并启动抓包")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)

        # 测试大于1500的包长不能ping通,小于mtu的可以
        self.client_channel.knet_send_cmd(f"ping -c 3 -M do -s 2000 {self.iperf3_ip}")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("100% packet loss")
        self.client_channel.knet_send_cmd(f"ping -c 3 -M do -s 1000 {self.iperf3_ip}")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("0% packet loss")

        file_name = self.server_channel2.knet_start_dumpcap(w="knet_jumbo_frame_004_udp.pcap")

        self.info("E2.iperf3+knet启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.对端启动iperf3打udp大包 iperf3 -k 100 -l 5000 -u -c 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"iperf3 -k 100 -l 5000 -u -c {self.iperf3_ip} -p {self.iperf3_port}")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.info("E3.打流成功")
        self.assert_that(perf).is_greater_than(0)

        self.info("S4.保存抓包文件 并使用wireshark查看是否分片")
        ret = self.server_channel2.knet_channel_stop_process()
        self.assert_that(ret).contains("Capture finished")
        time.sleep(3)
        ret = knetJumoboFrame.check_packets_segment(self.server_channel2,
                                                    file_name,
                                                    filter=f"dst {self.iperf3_ip}",
                                                    mtu=1500,
                                                    proto="udp",
                                                    pktlen=5000)

        self.info("E4.大包被分成多个不超出mtu的小包")
        self.assert_that(ret).is_equal_to(0)

        self.server_channel.knet_channel_stop_process()
        self.server_channel.knet_send_cmd("")

        self.info("S5.host1作为server端，在vm1使用k-net加速启动一个iperf3进程，并启动抓包")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)
        file_name = self.server_channel2.knet_start_dumpcap(w="knet_jumbo_frame_004_tcp.pcap")

        self.info("E5.iperf3+knet启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S6.对端启动redis打tcp大包 iperf3 -k 100 -l 5000 -c 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"iperf3 -k 100 -l 5000 -c {self.iperf3_ip} -p {self.iperf3_port}")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.info("E6.打流成功")
        self.assert_that(perf).is_greater_than(0)

        self.info("S7.保存抓包文件 并使用wireshark查看是否分片")
        ret = self.server_channel2.knet_channel_stop_process()
        self.assert_that(ret).contains("Capture finished")
        ret = knetJumoboFrame.check_packets_segment(self.server_channel2,
                                                    file_name,
                                                    filter=f"dst {self.iperf3_ip}",
                                                    mtu=1500,
                                                    proto="tcp",
                                                    pktlen=5000)

        self.info("E7.收到的包均不超出mtu")
        self.assert_that(ret).is_equal_to(0)

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_stop_process()
        self.client_channel.knet_send_cmd(f"ip link set mtu 3000 dev {self.client_channel.int_info.logic}")
        self.client_channel.knet_send_cmd(f"ip link show {self.client_channel.int_info.logic}")
        self.client_channel.knet_recv_output()
        self.client_channel.knet_channel_close()
