# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, Scapy, Nictool
import random
import time


class TestDpdkLltPfRxcsumNtunnel070(BaseTestCase):
    """
    description: 接收端网卡对UDP IPv4分片报文 Checksum测试
    test_case_name: 接收端网卡对UDP IPv4分片报文 Checksum测试
    test_case_number: DPDK_LLT_PF_RXCSUM_NTUNNEL_070
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建对接tesgine测试环境
        P2.网卡初始化，成功加载驱动，网络通信正常
        P3.网卡pci切用户态（vfio-pci）后启动testpmd
    steps:
        S1.被测网口对接tesgine，本端打开checksum rx卸载，关闭LRO、GRO，tesgine构造UDP（IPv4、报文长度大于MTU+14）的正确checksum报文发给被测网口
        S2.统计本次接收由网卡处理L4校验和的报文个数，并抓包观测IP分片后的checksum处理是否正确
        S3.tesgine构造UDP IPv4分片报文checksum error的报文发给被测网口，统计接收与校验错误计数
        S4.关闭testpmd并恢复环境
    results:
        E1.正确UDP分片报文全部接收，无错包与校验错误统计
        E2.错误UDP分片报文对应的rx、RX-errors与ipsurx UDP校验错误计数均增加发送个数
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建对接tesgine测试环境")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.网卡初始化后pci切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        ret = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(ret[0]).is_equal_to(0)

    def test_DPDK_LLT_PF_RXCSUM_NTUNNEL_070(self):
        for data in observations:
            pcap_name = data["linux_pcap_path_name"]
            pcap_name2 = data["linux_pcap_path_name2"]

            self.info("S1.开启testpmd并打开checksum rx卸载")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num,
                                                  parameter=" " + data["rx_cksum"])
            self.assert_that(ret).is_not_none()

            self.info("S1.1获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(0, "info", "MAC address")
            self.assert_that(pf_mac).is_not_none()

            self.info("S1.2关闭混杂模式")
            ret = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S1.3设置csum转发模式并开始收包")
            ret = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(ret[0]).is_equal_to(0)
            self.server_channel.testpmd_send_start()
            time.sleep(2)

            self.info("S1.4查询port 0 的rx报文数")
            rx_before = self.server_channel.testpmd_show_port(
                0, data["port_xstats"], data["RX_PATTERN"])
            err_before = self.server_channel.testpmd_show_port(
                0, data["port_xstats"], data["rx_error"])
            self.assert_that(rx_before).is_greater_than_or_equal_to(0)
            self.assert_that(err_before).is_greater_than_or_equal_to(0)

            self.info("S1.5查询设备的ipsu统计")
            cs_before = self.server_channel.dpdk_nic_get_hinicadm_counter(
                dev=self.ssh_host.pf_hinic, counter_type=2, pattern=data["pattern"])
            if cs_before < 0:
                cs_before = 0

            self.info("S2.开启scapy")
            self.Scapy.run_scapy()

            self.info("S2.1设置报文外层Eth层参数")
            peer_mac = self.client_channel.get_mac(self.ssh_client.port_name)
            self.assert_that(peer_mac).is_not_empty()
            data["outer_eth_header"]["src"] = peer_mac
            data["outer_eth_header"]["dst"] = pf_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            self.assert_that(outer_eth_head).is_not_empty()

            self.info("S2.2设置外层IP层参数")
            data["outer_ip_header"]["proto"] = 17
            if getattr(self.ssh_client, "port_ipv4", None):
                data["outer_ip_header"]["src"] = self.ssh_client.port_ipv4
            if getattr(self.ssh_host, "pf_ipv4", None):
                data["outer_ip_header"]["dst"] = self.ssh_host.pf_ipv4
            outer_ip_head = self.Scapy.set_ip_header(data["outer_ip_header"])
            self.assert_that(outer_ip_head).is_not_empty()

            self.info("S2.3设置外层UDP层参数")
            data["outer_udp_header"]["len"] = data["length"] - 14 - 20
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
            self.assert_that(outer_udp_head).is_not_empty()

            self.info("S2.4设置data参数")
            data_len = data["length"] - 14 - 20 - 8
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
            self.assert_that(data_head).is_not_empty()

            self.info("S2.5构造完整报文流")
            pkt_header = [outer_eth_head, outer_ip_head, outer_udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S3.在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, pcap_name)

            self.info("S3.1通过scapy发送指定数量的正确checksum报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(2)
            self.Nictool.tcpdump_close()

            self.info("S4.查询port 0 的rx报文数")
            rx_after = self.server_channel.testpmd_show_port(
                0, data["port_xstats"], data["RX_PATTERN"])
            err_after = self.server_channel.testpmd_show_port(
                0, data["port_xstats"], data["rx_error"])

            self.info("S4.1查询设备的ipsu统计")
            cs_after = self.server_channel.dpdk_nic_get_hinicadm_counter(
                dev=self.ssh_host.pf_hinic, counter_type=2, pattern=data["pattern"])
            if cs_after < 0:
                cs_after = 0

            self.info("S5.查看接收到的正确报文是否与发送报文数一致")
            rx_delta = rx_after - rx_before
            err_delta = err_after - err_before
            cs_delta = cs_after - cs_before
            self.info("E1.正确报文全部接收，无错包与校验错误")
            self.assert_that(rx_delta).is_greater_than_or_equal_to(data["send_num"])
            self.assert_that(err_delta).is_equal_to(0)
            self.assert_that(cs_delta).is_equal_to(0)

            self.info("S6.创建cs错误的报文流")
            data["outer_udp_header"]["chksum"] = 1234
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
            self.assert_that(outer_udp_head).is_not_empty()
            pkt_header = [outer_eth_head, outer_ip_head, outer_udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S6.1在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, pcap_name2)

            self.info("S6.2通过scapy发送指定数量的错误checksum报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(2)
            self.Nictool.tcpdump_close()

            self.info("S7.查询port 0 的rx报文数")
            rx_after1 = self.server_channel.testpmd_show_port(
                0, data["port_xstats"], data["RX_PATTERN"])
            err_after1 = self.server_channel.testpmd_show_port(
                0, data["port_xstats"], data["rx_error"])

            self.info("S7.1查询设备的ipsu统计")
            cs_after1 = self.server_channel.dpdk_nic_get_hinicadm_counter(
                dev=self.ssh_host.pf_hinic, counter_type=2, pattern=data["pattern"])
            if cs_after1 < 0:
                cs_after1 = 0

            self.info("S8.查看接收到的错误报文是否与发送报文数一致")
            rx_delta1 = rx_after1 - rx_after
            err_delta1 = err_after1 - err_after
            cs_delta1 = cs_after1 - cs_after
            self.info("E2.错误报文全部接收，错包数与校验错误计数等于发送数")
            self.assert_that(rx_delta1).is_equal_to(data["send_num"])
            self.assert_that(err_delta1).is_equal_to(data["send_num"])
            self.assert_that(cs_delta1).is_equal_to(data["send_num"])

            self.info("S9.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S10.关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S11.网卡切内核态")
        ret = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S12.判断有无CPB泄露")
        ret = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, "")
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S13.检查dmesg打印")
        ret = self.server_channel.dmesg_check()
        self.assert_that(ret[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_LLT_PF_RXCSUM_NTUNNEL_070_0001", "send_num": 100,
     "send_percentage": 0.12,
     "RX_PATTERN": "RX-packets", "length": 1514,
     "rx_cksum": "--enable-rx-cksum", "port_xstats": "stats",
     "pattern": "ipsurx_udp_cs_ilgl_cnt",
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_PF_RXCSUM_NTUNNEL_070_001.pcap",
     "linux_pcap_path_name2": r"/home/pcap/tes_config/DPDK_LLT_PF_RXCSUM_NTUNNEL_070_001_err.pcap",
     "rx_error": "RX-errors", "stream_name1": "add_l3_stream_cs",
     "stream_name2": "add_l3_stream_cs_err",
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1514 - 14},
     "outer_udp_header": {"sport": 2001, "dport": 3001, "len": 1514 - 14 - 20, "chksum": None},
     "option": {}
     },
]
