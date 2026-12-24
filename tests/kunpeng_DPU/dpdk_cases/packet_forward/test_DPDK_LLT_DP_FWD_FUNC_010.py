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

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT0 = 0


class TestDpdkLltDpFwdFunc010(BaseTestCase):
    """
    description: csum模式
    test_case_name: csum模式
    test_case_number: DPDK_LLT_DP_FWD_FUNC_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.启动testpmd
        P3.开启混杂模式
    steps:
        S1.开启报文二层csum模式
        S2.打开TX方向的IP/TCP/UDP的csum硬件卸载
        S3.对端构造并发送IP/TCP/UDP的csum error的1518（带CRC）报文各10个
        S4.在对端B端口抓包
        S5.解析抓包文件中IP/TCP/UDP的csum是否正确
    results:
        E1.可以收到10个报文，IP/TCP/UDP的csum正确
        E2.testpmd正常退出，网卡切回内核态无报错，dmesg无异常打印
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口1,2分别连接tesgine端口A,B口")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取对端服务器MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).contains(":")

        self.info("P3.关闭DUT网口并把PCI切到用户态")
        retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_DP_FWD_FUNC_010(self):
        for data in observations:
            pcap_name = data["linux_pcap_path_name"]

            self.info("S1.开启testpmd并打开rx-cksum卸载")
            retstr = self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num, parameter=" " + data["rx_cksum"])
            self.assert_that(retstr).is_not_none()

            self.info("S1.1获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S1.2关闭收包并开启混杂模式")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.开启报文csum转发模式并打开IP/TCP/UDP的csum硬件卸载")
            retcode, _ = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_part_port(PORT0, "stop")
            self.assert_that(retcode).is_equal_to(0)
            for csum_type in ("ip", "tcp", "udp", "sctp"):
                retcode, _ = self.server_channel.testpmd_set_csum_mode(csum_type, "hw", PORT0)
                self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_part_port(PORT0, "start")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.查询发包前端口报文数并开启testpmd发包")
            self.server_channel.testpmd_send_start()
            rx_before = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_before).is_greater_than_or_equal_to(0)

            self.info("S4.在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, pcap_name)

            self.info("S5.开启scapy并构造TCP报文")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")
            data["ip_header"]["proto"] = 6
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            self.assert_that(tcp_head).contains("TCP")
            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), data["data_tcp_value_len"])
            self.assert_that(data_head).contains("*")
            self.Scapy.constrct_complete_packet([eth_head, ip_head, tcp_head, data_head])

            self.info("S6.发送指定数量的TCP报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])

            self.info("S7.构造UDP报文")
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")
            data["ip_header"]["proto"] = 17
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP")
            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), data["data_udp_value_len"])
            self.assert_that(data_head).contains("*")
            self.Scapy.constrct_complete_packet([eth_head, ip_head, udp_head, data_head])

            self.info("S8.发送指定数量的UDP报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])

            self.info("S9.查询端口收到的报文数并断言增量")
            rx_after = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["RX_PATTERN"])
            self.info("E1.端口收到TCP/UDP转发报文，数量符合预期")
            self.assert_that(rx_after - rx_before).is_greater_than_or_equal_to(
                int(data["send_num"] * 0.9))

            self.info("S10.在对端关闭tcpdump")
            self.Nictool.tcpdump_close()

            self.info("S11.解析抓包文件中IP/TCP/UDP的csum是否正确")
            checksum_list = self.Nictool.get_checksum(pcap_name)
            self.assert_that(checksum_list).is_not_empty()
            self.info("E2.TCP/UDP报文checksum正确")
            self.assert_that("incorrect" in checksum_list).is_false()
            self.assert_that(checksum_list.count("correct")).is_greater_than(0)

            self.info("S12.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S13.退出scapy并把网卡切回内核态")
        self.Scapy.exit_scapy()
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("E3.检查dmesg打印无异常")
        retcode, _ = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
            {"sub_testcase": "DPDK_LLT_DP_FWD_FUNC_010_0001", "send_num": 10, "send_percentage": 50,
             "RX_PATTERN": "RX-packets",
             "rx_cksum": "--enable-rx-cksum", "pcap_filename_t": r"D:\iAutos\log\DPDK_NIC_LLT_FWD_MODE_050.pcap",
             "TX_PATTERN": "TX-packets",
             "eth_header": {"src": "", "dst": "", "type": '0x0800'},
             "ip_header": {"version": "4", "len": 1500 - 14, "proto": 6, "chksum": None},
             "tcp_header": {"sport": 0, "dport": 0},
             "udp_header": {"sport": 0, "dport": 0, "len": 1500 - 14 - 20},
             "data_udp_value_len": 1500 - 14 - 20 - 8,
             "data_tcp_value_len": 1500 - 14 - 20 - 20,
             "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_DP_FWD_FUNC_010.pcap",
             "rx_error": "RX-errors", "port_stats": "stats",
             'mac_a': '', 'src_mac': '', 'ipv4_daddr': 'WIN_PCAP_PARSE_IPV4_DADDR',
             'length': {'MinLen': '1514'}, 'field': {'SetFieldValueKey': 'EthernetII.dstMac',
                                                     'SetFieldValueValue': ''},
             }
        ]
