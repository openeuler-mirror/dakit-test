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


class TestKnetJumboFrame002(BaseTestCase):
    """
    description:vf直通 mtu大于dpdk的mbuf时，支持udp场景大包分片，打大于mtu的包会分片
    test_case_name: vf直通 mtu大于dpdk的mbuf时，支持udp场景大包分片，打大于mtu的包会分片
    test_case_number: knet_jumbo_frame_002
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
        S1.配置knet配置文件中，mtu值为3000（大于dpdk的默认值2048）
        S2.host1作为server端，在vm1使用k-net加速启动一个iperf3进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w b.pcap -f "udp"
        S3.对端启动redis打udp大包 iperf3 -k 100 -l 5000 -u -c 192.168.133.100（对端ip）
        S4.保存抓包文件 并使用wireshark查看是否分片
    results:
        E1.配置成功
        E2.iperf3+knet启动成功，抓包成功
        E3.打流成功
        E4.大包被分成多个不超出mtu的小包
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

    def test_knet_jumbo_frame_002(self):
        self.info("S1.配置knet配置文件中，mtu值为3000（大于dpdk的默认值2048）")
        self.knet_comm_conf = self.server_channel.knet_comm_conf
        self.knet_comm_conf["interface"]["mtu"] = 3000
        ret = self.server_channel.knet_set_config(self.knet_comm_conf)

        self.info("E1.配置成功")
        self.assert_that(ret).is_equal_to(0)

        self.info("S2.host1作为server端，在vm1使用k-net加速启动一个iperf3进程，并启动抓包 python3 knetdfx.py --dump -i 0000:06:00.0 -c 100 -w b.pcap -f \"udp\"")
        ret = self.server_channel.knet_start_iperf3_server(self.iperf3_ip, self.iperf3_port)


        # 测试大于1500的包长能否ping通
        self.client_channel.knet_send_cmd(f"ping -c 3 -M do -s 2000 {self.iperf3_ip}")
        ret = self.client_channel.knet_recv_output(wait_time=10)
        self.assert_that(ret).contains("0% packet loss")
        self.assert_that(ret).does_not_contain("100% packet loss")

        file_name = self.server_channel2.knet_start_dumpcap(w="knet_jumbo_frame_002.pcap")

        self.info("E2.iperf3+knet启动成功")
        self.assert_that(ret).is_not_equal_to("")

        self.info("S3.对端启动redis打udp大包 iperf3 -k 100 -l 5000 -u -c 192.168.133.100（对端ip）")
        self.client_channel.knet_send_cmd(f"iperf3 -k 100 -l 5000 -u -c {self.iperf3_ip} -p {self.iperf3_port}")
        time.sleep(3)
        ret = self.client_channel.knet_recv_output()
        perf = self.client_channel.get_iperf3_performance(ret, 1)

        self.info("E3.打流成功")
        self.assert_that(perf).is_greater_than(0)

        self.info("S4.保存抓包文件 并使用wireshark查看是否分片")
        ret = self.server_channel2.knet_channel_stop_process()
        self.assert_that(ret).contains("Capture finished")
        ret = knetJumoboFrame.check_packets_segment(self.server_channel2,
                                                    file_name,
                                                    filter=f"dst {self.iperf3_ip}",
                                                    mtu=3000,
                                                    proto="udp",
                                                    pktlen=5000)

        self.info("E4.大包被分成多个不超出mtu的小包")
        self.assert_that(ret).is_equal_to(0)

    def teardown_method(self):
        self.server_channel2.knet_channel_close()
        self.server_channel.knet_channel_close()
        self.client_channel.knet_channel_close()
