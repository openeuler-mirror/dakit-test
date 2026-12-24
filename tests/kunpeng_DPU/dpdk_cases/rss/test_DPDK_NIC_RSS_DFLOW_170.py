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
import time
import random

PORT_ID = 0


class TestDpdkNicRssDflow170(BaseTestCase):
    """
    description: 能够对UDP6分片报文分流映射
    test_case_name: 能够对UDP6分片报文分流映射
    test_case_number: DPDK_NIC_RSS_DFLOW_170
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1连接tesgine端口A
        P2.启动testpmd
        P3.关闭端口0/1混杂模式
        P4.开启自收发模式
    steps:
        S1.设置hash-type的值为ip
        S2.发送报文1：修改内层sip：count=300的用例相关报文，检查 port xstats收到报文的情况
        S3.发送报文2：修改内层dip：count=300的用例相关报文，检查 port xstats收到报文的情况
        S4.设置hash-type的值为all重复上述步骤
    results:
        E1.收到的报文不散列
        E2.收到的报文散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口1连接tesgine端口A，启动testpmd，关闭端口0/1混杂模式，开启自收发模式")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取对端网口MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).is_not_empty()

        self.info("P3.pci切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(self.server_channel.change_pci_to_igb(
            self.ssh_host.pf_pci_num, bind_type="vfio-pci")[0]).is_equal_to(0)

    def test_DPDK_NIC_RSS_DFLOW_170(self):
        for data in observations:
            pcap_client_name = data["linux_pcap_path_name"]

            self.info("S1.1开启scapy")
            self.Scapy.run_scapy()

            self.info("S1.2开启testpmd")
            retstr = self.server_channel.testpmd_run(dpdk_version="21.11",
                                                     pci_No1=self.ssh_host.pf_pci_num, rxq=4)
            self.assert_that(retstr).contains("testpmd>")

            self.info("S1.3获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, "info", pattern="MAC address")
            self.assert_that(pf_mac).is_not_none()

            self.info("S1.4 testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S1.5关闭混杂模式")
            self.assert_that(self.server_channel.testpmd_set_promisc("all", "off")[0]).is_equal_to(0)

            self.info("S1.6开启报文自收发模式")
            self.assert_that(self.server_channel.testpmd_set_mode("macswap")[0]).is_equal_to(0)

            for hash_type in data["hash_type_list"]:
                self.info("S2.设置hash_type值")
                self.assert_that(self.server_channel.testpmd_port_config("rss", hash_type)[0]).is_equal_to(0)

                self.info("S3.1设置报文外层Eth层参数")
                data["eth_header"]["src"] = self.port1_mac
                data["eth_header"]["dst"] = pf_mac
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).contains("Ether(")

                self.info("S3.2设置%s跳变" % data["value_type"])
                dst_list = self.Scapy.set_modifier(first_value=data["first_value"],
                                                   value_type=data["value_type"], count=16)
                self.assert_that(len(dst_list)).is_equal_to(16)

                self.info("S3.3设置IPv6层参数")
                if data["value_type"] == "ipv6":
                    data["ip_header"]["src"] = dst_list
                ip_head = self.Scapy.set_ipv6_header(data["ip_header"])
                self.assert_that(ip_head).contains("IPv6(")

                self.info("S3.4设置IPv6 扩展头参数")
                ipv6_fragment = self.Scapy.set_ipv6_exthdrfragment(data["ipv6_fragment"])
                self.assert_that(ipv6_fragment).contains("IPv6ExtHdrFragment(")

                self.info("S3.5设置UDP层参数")
                if data["value_type"] == "udp":
                    data["udp_header"]["sport"] = dst_list
                udp_head = self.Scapy.set_udp_header(data["udp_header"])
                self.assert_that(udp_head).contains("UDP(")

                self.info("S3.6设置data参数")
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data["data_value_len"])
                self.assert_that(data_head).is_not_none()

                self.info("S4.构造完整报文流%s" % data["stream_name"])
                pkt_header = [eth_head, ip_head, ipv6_fragment, udp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)
                self.assert_that(len(pkt_header)).is_equal_to(5)

                self.info("S4.1 testpmd停止收包")
                self.server_channel.testpmd_send_stop()

                self.info("S4.2发包前清理统计信息")
                self.assert_that(self.server_channel.testpmd_clear_port(PORT_ID)[0]).is_equal_to(0)
                self.assert_that(self.server_channel.testpmd_clear_port_xstats(PORT_ID)[0]).is_equal_to(0)
                time.sleep(2)

                self.info("S4.3 testpmd开启发包功能")
                self.server_channel.testpmd_send_start()
                time.sleep(2)

                self.info("S5.在对端开启tcpdump")
                self.Nictool.tcpdump(self.ssh_client.port_name, pcap_client_name)

                self.info("S6.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                time.sleep(2)

                self.info("S7.在对端关闭tcpdump")
                self.Nictool.tcpdump_close()

                self.info("S8.查验设置hash type为%s时是否按照预期散列" % data["value_type"])
                queue_count = self.server_channel.rss_hash_type_judgment(PORT_ID)
                if data["value_type"] == "ipv6":
                    self.info("E2.收到的报文散列")
                    self.assert_that(queue_count).is_greater_than(1)
                else:
                    self.info("E1.收到的报文不散列")
                    self.assert_that(queue_count).is_equal_to(1)

            self.info("S9.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S10.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S11.网卡切内核态")
            self.assert_that(self.server_channel.change_pci_to_hinic(
                self.ssh_host.pf_pci_num)[0]).is_equal_to(0)

            self.info("S12.检查dmesg打印")
            self.assert_that(self.server_channel.dmesg_check()[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_FEATURE = "DPDK_LLT"
TESTCASE_NAME = "能够对UDP4_IP分片报文进行分流映射"
TESTCASE_NUMBER = ["DPDK_NIC_RSS_DFLOW_170"]
TESTCASE_TOPOLOGY = 5


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "len": 1500, "stream_name": "sip_ipv4",
             "send_percentage": 50, "send_num": 40, "ipv6_flags": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "test_block": {'TestBlock': 'FALSE'},
             'Header': ['ETHERNET2', 'IPv6', 'IPV6_FRAGMENT', 'UDP'],
             "chk_sum_field": {'L4ChecksumAutoFill': 'TRUE'},
             "len_field": {'L2LengthAutoFill': 'FALSE', 'L3LengthAutoFill': 'FALSE', 'L4LengthAutoFill': 'FALSE'},
             "field": {'SetFieldValueKey': ['EthernetII.dstMac', 'EthernetII.srcMac', 'Ipv6FragmentHeader.m_flag',
                                            'IPv6.sourceAddr', 'IPv6.destAddr'],
                       'SetFieldValueValue': ['', '',
                                              '', '']},
             "field_modifier": {'SetFieldModifierKey': 'IPv6.sourceAddr',
                                'SetFieldModifierName': '7918',
                                'SetFieldModifierNum': '16',
                                'SetFieldModifierStep': '1',
                                'SetFieldModifierModBit': '128',
                                'SetFieldModifierStepType': 'INCREASE',
                                'SetFieldModifierUseMode': 'FALSE',
                                'SetFieldModifierMode': 'STREAM_BLOCK'},
             "value_type": "ipv6", "first_value": 'fd00::8',
             "eth_header": {"src": "", "dst": "", "type": '0x86DD'},
             "ip_header": {"version": "6", "nh": "44", "plen": 1500 - 14 - 40},
             "ipv6_fragment": {"nh": "17", "m": 1},
             "udp_header": {"sport": 0, "dport": 0},
             "data_value_len": 1500 - 14 - 40 - 8 - 8,
             "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_NIC_RSS_DFLOW_170_1.pcap",
             },
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0002", "len": 1500, "stream_name": "sip_ipv4",
             "send_percentage": 50, "send_num": 40, "ipv6_flags": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "test_block": {'TestBlock': 'FALSE'},
             'Header': ['ETHERNET2', 'IPv6', 'IPV6_FRAGMENT', 'UDP'],
             "chk_sum_field": {'L4ChecksumAutoFill': 'TRUE'},
             "len_field": {'L2LengthAutoFill': 'FALSE', 'L3LengthAutoFill': 'FALSE', 'L4LengthAutoFill': 'FALSE'},
             "field": {'SetFieldValueKey': ['EthernetII.dstMac', 'EthernetII.srcMac', 'Ipv6FragmentHeader.m_flag',
                                            'IPv6.sourceAddr', 'IPv6.destAddr'],
                       'SetFieldValueValue': ['', '',
                                              '', '']},
             "field_modifier": {'SetFieldModifierKey': 'Udp.sourcePort',
                                'SetFieldModifierName': '9529',
                                'SetFieldModifierNum': '16',
                                'SetFieldModifierStep': '2',
                                'SetFieldModifierModBit': '16',
                                'SetFieldModifierStepType': 'INCREASE',
                                'SetFieldModifierUseMode': 'FALSE',
                                'SetFieldModifierMode': 'STREAM_BLOCK'},
             "value_type": "udp", "first_value": "0",
             "eth_header": {"src": "", "dst": "", "type": '0x86DD'},
             "ip_header": {"version": "6", "nh": "17", "plen": 1500 - 14 - 40},
             "ipv6_fragment": {"nh": "17", "m": 1},
             "udp_header": {"sport": 0, "dport": 0},
             "data_value_len": 1500 - 14 - 40 - 8 - 8,
             "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_NIC_RSS_DFLOW_170_2.pcap",
             },
        ]
