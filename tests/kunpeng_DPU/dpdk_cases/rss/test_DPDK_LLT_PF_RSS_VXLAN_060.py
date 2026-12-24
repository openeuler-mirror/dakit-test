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
import random

import pytest

from lib.base import BaseTestCase
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, Scapy, Nictool
import time


class TestDpdkLltPfRssVxlan060(BaseTestCase):
    """
    description: VxLAN场景 IPv4 （option）+ IPv6 （EXT）+TCP
    test_case_name: IPv4 （option）+ IPv6 （EXT）+TCP
    test_case_number: DPDK_LLT_PF_RSS_VXLAN_060
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，两端建立vxlan设备，网络通信正常
        P3.安装iperf或其他发包工具
    steps:
        S1.开启scapy
        S2.开启testpmd并获取pf mac地址
        S3.testpmd停止收包、关闭混杂模式、开启macswap自收发模式
        S4.遍历L3 L4散列（内层IPv6源地址/内层TCP源端口），设置hash_type与各层报文头
        S5.构造完整VxLAN报文流（外层IPv4带option，内层IPv6带扩展头+TCP），清理统计信息
        S6.对端开启tcpdump，scapy发送指定数量报文后关闭tcpdump
        S7.查验设置hash type时是否按照预期散列
        S8.关闭testpmd与scapy，网卡切回内核态并检查dmesg
    results:
        E1.testpmd正常启动并读取到pf mac地址
        E2.hash type按照预期散列到4个队列；内层带option且TCP源端口跳变时不按4队列散列
        E3.testpmd退出、网卡回切内核态、dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡进行初始化")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.网卡down并切换用户态驱动")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num,
                                                                bind_type="vfio-pci")
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_PF_RSS_VXLAN_060(self):
        port_id = 0
        for data in observations:
            pcap_client_name = data["linux_pcap_path_name"]

            self.info("S1.开启scapy")
            self.Scapy.run_scapy()

            self.info("S2.开启testpmd")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, rxq=4)
            self.assert_that(retstr).contains("testpmd>")

            self.info("S2.1 获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(port_id, pattern="MAC address")
            self.assert_that(pf_mac).is_not_none()
            self.info("E1.testpmd启动成功，pf mac地址为%s" % pf_mac)

            self.info("S3.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S3.1 关闭混杂模式")
            retcode, retstr = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.2 开启报文自收发模式macswap")
            retcode, retstr = self.server_channel.testpmd_set_mode("macswap")
            self.assert_that(retcode).is_equal_to(0)

            # 遍历两种跳变类型，1、按源ip散列 2、按端口散列
            for field_type in data["field_modifier"]:
                self.info("S4.设置hash_type值为%s" % data["hash_type_list"][0])
                retcode, retstr = self.server_channel.testpmd_port_config("rss", data["hash_type_list"][0])
                self.assert_that(retcode).is_equal_to(0)

                self.info("S4.1 设置报文外层Eth层参数")
                data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
                data["outer_eth_header"]["dst"] = pf_mac
                outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
                self.assert_that(outer_eth_head).contains("Ether(")

                self.info("S4.2 设置外层IPv4层参数（带option）")
                data["outer_ip_header"]["options"] = data["outer_ip_option"]
                outer_ip_head = self.Scapy.set_ip_header(data["outer_ip_header"])
                self.assert_that(outer_ip_head).contains("IP(")

                self.info("S4.3 设置外层UDP层参数")
                data["udp_header"]["sport"] = data["vxlan_sport"]
                data["udp_header"]["dport"] = data["vxlan_dport"]
                udp_head = self.Scapy.set_udp_header(data["udp_header"])
                self.assert_that(udp_head).contains("UDP(")

                self.info("S4.4 设置vxlan层参数")
                vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
                self.assert_that(vxlan_head).contains("VXLAN(")

                self.info("S4.5 设置报文内层Eth层参数")
                data["inner_eth_header"]["src"] = self.ssh_client.port_pci_mac
                data["inner_eth_header"]["dst"] = pf_mac
                inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
                self.assert_that(inner_eth_head).contains("Ether(")

                self.info("S4.6 设置%s跳变" % field_type["value_type"])
                dst_list = self.Scapy.set_modifier(first_value=field_type["first_value"],
                                                   value_type=field_type["value_type"],
                                                   count=32)
                self.assert_that(len(dst_list)).is_equal_to(32)

                self.info("S4.7 设置内层IPv6层参数")
                data["inner_ip_header"]["src"] = 'fd00::8'
                if field_type["value_type"] == "ipv6":
                    data["inner_ip_header"]["src"] = dst_list
                inner_ip_head = self.Scapy.set_ipv6_header(data["inner_ip_header"])
                self.assert_that(inner_ip_head).contains("IPv6(")

                self.info("S4.7.1 设置IPv6扩展头参数")
                inner_ipv6_ext = self.Scapy.set_ipv6_ext(data["inner_ipv6_ext"])
                self.assert_that(inner_ipv6_ext).contains("IPv6ExtHdrHopByHop(")

                self.info("S4.8 设置内层TCP层参数")
                if field_type["value_type"] == "tcp":
                    data["tcp_header"]["sport"] = dst_list
                tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
                self.assert_that(tcp_head).contains("TCP(")

                self.info("S4.9 设置data参数")
                # 14代表eth层长度，20代表ip和tcp层长度，8代表udp层和vxlan层长度
                data_len = data["data_value_len"]
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).contains("'*")

                self.info("S5.构造完整报文流%s" % data["stream_name"])
                if data["test_sub_case"] != TESTCASE_NUMBER[0] + "_0001":
                    pkt_header = [outer_eth_head, outer_ip_head, udp_head, vxlan_head,
                                  inner_eth_head, inner_ip_head, inner_ipv6_ext, tcp_head, data_head]
                else:
                    pkt_header = [outer_eth_head, outer_ip_head, udp_head, vxlan_head,
                                  inner_eth_head, inner_ip_head, tcp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S6.testpmd停止收包")
                self.server_channel.testpmd_send_stop()

                self.info("S6.1 发包前清理统计信息")
                retcode, retstr = self.server_channel.testpmd_clear_port(port_id)
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(2)

                self.info("S6.2 testpmd开启发包功能")
                self.server_channel.testpmd_send_start()
                time.sleep(2)

                self.info("S6.3 在对端开启tcpdump")
                self.Nictool.tcpdump(self.ssh_client.port_name, pcap_client_name)

                self.info("S6.4 通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                time.sleep(2)

                self.info("S6.5 在对端关闭tcpdump")
                self.Nictool.tcpdump_close()

                self.info("S7.查验设置hash type为%s时是否按照预期散列" % field_type["value_type"])
                rx_queue_num = self.server_channel.rss_hash_type_judgment(port_id)
                self.info("E2.实际散列到的队列数为%d" % rx_queue_num)
                if data["inside_option"] and field_type["SetFieldModifierKey"] == "Tcp.sourcePort":
                    self.info("E2.内层带option且TCP源端口跳变时，不按4个队列散列")
                    self.assert_that(rx_queue_num).is_not_equal_to(4)
                else:
                    self.assert_that(rx_queue_num).is_equal_to(4)

            self.info("S8.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S8.1 关闭scapy")
            self.Scapy.exit_scapy()

        self.info("S9.网卡切内核态")
        retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S9.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E3.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_FEATURE = "DPDK_LLT"
TESTCASE_NAME = "VxLAN场景 IPv4 （option）+ IPv6 （EXT）+TCP"
TESTCASE_NUMBER = ["DPDK_LLT_PF_RSS_VXLAN_060", ]
TESTCASE_TOPOLOGY = 5


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"test_sub_case": TESTCASE_NUMBER[0] + "_0001", "len": 1514, "stream_name": "vxlan_ipv4_option_ipv6_tcp",
             "send_percentage": 0.12, "send_num": 40, "udp_chsum": "0000", "inside_option": False, "ack_bit": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "test_block": {'TestBlock': 'FALSE'},
             'Header': ['ETHERNET2', 'IPv4', 'UDP', 'VxLAN', 'ETHERNET2', 'IPv6', 'TCP'],
             "chk_sum_field": {'L4ChecksumAutoFill': 'FALSE'},
             'option': {'OptionPath': 'IPv4.options', 'OptionType': 'timestamp'},
             "len_field": {'L2LengthAutoFill': 'FALSE', 'L3LengthAutoFill': 'FALSE', 'L4LengthAutoFill': 'FALSE'},
             "field": {'SetFieldValueKey': ['EthernetII.dstMac', 'EthernetII.srcMac', 'Tcp.ControlBits.ackBit',
                                            'IPv4.sourceAddr', 'IPv4.destAddr',
                                            'Udp.checksum', 'EthernetII_2.dstMac', 'EthernetII_2.srcMac',
                                            'IPv6.sourceAddr', 'IPv6.destAddr'],
                       'SetFieldValueValue': ['', '', '1',
                                              '5', '', '']},
             "field_modifier": [{'SetFieldModifierKey': 'IPv6.sourceAddr',
                                 "value_type": "ipv6", "first_value": 'fd00::8',
                                 'SetFieldModifierName': '7918', 'SetFieldModifierNum': '16',
                                 'SetFieldModifierStep': '1', 'SetFieldModifierModBit': '128',
                                 'SetFieldModifierStepType': 'INCREASE', 'SetFieldModifierUseMode': 'FALSE',
                                 'SetFieldModifierMode': 'STREAM_BLOCK'},
                                {'SetFieldModifierKey': 'Tcp.sourcePort', "value_type": "tcp", "first_value": "0",
                                 'SetFieldModifierName': '7918', 'SetFieldModifierNum': '16',
                                 'SetFieldModifierStep': '1', 'SetFieldModifierModBit': '16',
                                 'SetFieldModifierStepType': 'INCREASE', 'SetFieldModifierUseMode': 'FALSE',
                                 'SetFieldModifierMode': 'STREAM_BLOCK'}, ],
             "outer_eth_header": {"src": "", "dst": ""},
             "outer_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1500 - 14},
             "udp_header": {"sport": 0, "dport": 0, "len": 1500 - 14 - 32, "chksum": None},
             "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
             "inner_ip_header": {"version": "6", "nh": "6", "plen": 1500 - 14 - 32 - 8 - 8 - 14 - 40},
             "outer_ip_option": 'IPOption_Timestamp()',
             "inner_ipv6_ext": {},
             "tcp_header": {"flags": "0x0010"},
             "vxlan_sport": 1024, "vxlan_dport": 4789,
             "vxlan_header": {},
             "data_value_len": 1500 - 14 - 32 - 8 - 8 - 14 - 40 - 20,
             "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_NIC_RSS_VXLAN_060_tcp1.pcap",
             },
            {"test_sub_case": TESTCASE_NUMBER[0] + "_0002", "len": 1514, "stream_name": "vxlan_ipv4_ipv6_ext_tcp",
             "send_percentage": 0.12, "send_num": 40, "udp_chsum": "0000", "inside_option": True, "ack_bit": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "test_block": {'TestBlock': 'FALSE'},
             'Header': ['ETHERNET2', 'IPv4', 'UDP', 'VxLAN', 'ETHERNET2', 'IPv6', 'IPV6_HOPOPT', 'TCP'],
             "chk_sum_field": {'L4ChecksumAutoFill': 'FALSE'},
             'option': {'OptionPath': ['Ipv6HopByHopHeader.options', 'Ipv6HopByHopHeader.options',
                                       'Ipv6HopByHopHeader.options'],
                        'OptionType': ['pad1', 'padN', 'custom']},
             "len_field": {'L2LengthAutoFill': 'FALSE', 'L3LengthAutoFill': 'FALSE', 'L4LengthAutoFill': 'FALSE'},
             "field": {'SetFieldValueKey': ['EthernetII.dstMac', 'EthernetII.srcMac', 'Tcp.ControlBits.ackBit',
                                            'IPv4.sourceAddr', 'IPv4.destAddr',
                                            'Udp.checksum', 'EthernetII_2.dstMac', 'EthernetII_2.srcMac',
                                            'IPv6.sourceAddr', 'IPv6.destAddr'],
                       'SetFieldValueValue': ['', '', '1',
                                              '5', '', '']},
             "field_modifier": [{'SetFieldModifierKey': 'IPv6.sourceAddr',
                                 "value_type": "ipv6", "first_value": 'fd00::8',
                                 'SetFieldModifierName': '7918', 'SetFieldModifierNum': '16',
                                 'SetFieldModifierStep': '1', 'SetFieldModifierModBit': '128',
                                 'SetFieldModifierStepType': 'INCREASE', 'SetFieldModifierUseMode': 'FALSE',
                                 'SetFieldModifierMode': 'STREAM_BLOCK'},
                                {'SetFieldModifierKey': 'Tcp.sourcePort', "value_type": "tcp", "first_value": "0",
                                 'SetFieldModifierName': '7918', 'SetFieldModifierNum': '16',
                                 'SetFieldModifierStep': '1', 'SetFieldModifierModBit': '16',
                                 'SetFieldModifierStepType': 'INCREASE', 'SetFieldModifierUseMode': 'FALSE',
                                 'SetFieldModifierMode': 'STREAM_BLOCK'}, ],
             "outer_eth_header": {"src": "", "dst": ""},
             "outer_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1500 - 14},
             "udp_header": {"sport": 0, "dport": 0, "len": 1500 - 14 - 20, "chksum": None},
             "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
             "inner_ip_header": {"version": "6", "nh": "0", "plen": 1500 - 14 - 20 - 8 - 8 - 14 - 40},
             "outer_ip_option": [],
             "inner_ipv6_ext": {"nh": "6"},
             "tcp_header": {"flags": "0x0010"},
             "vxlan_sport": 1024, "vxlan_dport": 4789,
             "vxlan_header": {},
             "data_value_len": 1500 - 14 - 20 - 8 - 8 - 14 - 48 - 20,
             "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_NIC_RSS_VXLAN_060_tcp2.pcap",
             },
            {"test_sub_case": TESTCASE_NUMBER[0] + "_0003", "len": 1514,
             "stream_name": "vxlan_ipv4_option_ipv6_ext_tcp",
             "send_percentage": 0.12, "send_num": 40, "udp_chsum": "0000", "inside_option": True, "ack_bit": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "test_block": {'TestBlock': 'FALSE'},
             'Header': ['ETHERNET2', 'IPv4', 'UDP', 'VxLAN', 'ETHERNET2', 'IPv6', 'IPV6_HOPOPT', 'TCP'],
             "chk_sum_field": {'L4ChecksumAutoFill': 'FALSE'},
             'option': {'OptionPath': ['Ipv6HopByHopHeader.options', 'Ipv6HopByHopHeader.options',
                                       'Ipv6HopByHopHeader.options', 'IPv4.options'],
                        'OptionType': ['pad1', 'padN', 'custom', 'timestamp']},
             "len_field": {'L2LengthAutoFill': 'FALSE', 'L3LengthAutoFill': 'FALSE', 'L4LengthAutoFill': 'FALSE'},
             "field": {'SetFieldValueKey': ['EthernetII.dstMac', 'EthernetII.srcMac', 'Tcp.ControlBits.ackBit',
                                            'IPv4.sourceAddr', 'IPv4.destAddr',
                                            'Udp.checksum', 'EthernetII_2.dstMac', 'EthernetII_2.srcMac',
                                            'IPv6.sourceAddr', 'IPv6.destAddr'],
                       'SetFieldValueValue': ['', '', '1',
                                              '5', '', '']},
             "field_modifier": [{'SetFieldModifierKey': 'IPv6.sourceAddr',
                                 "value_type": "ipv6", "first_value": 'fd00::8',
                                 'SetFieldModifierName': '7918', 'SetFieldModifierNum': '16',
                                 'SetFieldModifierStep': '1', 'SetFieldModifierModBit': '128',
                                 'SetFieldModifierStepType': 'INCREASE', 'SetFieldModifierUseMode': 'FALSE',
                                 'SetFieldModifierMode': 'STREAM_BLOCK'},
                                {'SetFieldModifierKey': 'Tcp.sourcePort', "value_type": "tcp", "first_value": "0",
                                 'SetFieldModifierName': '7918', 'SetFieldModifierNum': '16',
                                 'SetFieldModifierStep': '1', 'SetFieldModifierModBit': '16',
                                 'SetFieldModifierStepType': 'INCREASE', 'SetFieldModifierUseMode': 'FALSE',
                                 'SetFieldModifierMode': 'STREAM_BLOCK'}, ],
             "outer_eth_header": {"src": "", "dst": ""},
             "outer_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1500 - 14},
             "udp_header": {"sport": 0, "dport": 0, "len": 1500 - 14 - 32, "chksum": None},
             "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
             "inner_ip_header": {"version": "6", "nh": "0", "plen": 1500 - 14 - 32 - 8 - 8 - 14 - 40},
             "outer_ip_option": 'IPOption_Timestamp()',
             "inner_ipv6_ext": {"nh": "6"},
             "tcp_header": {"flags": "0x0010"},
             "vxlan_sport": 1024, "vxlan_dport": 4789,
             "vxlan_header": {},
             "data_value_len": 1500 - 14 - 32 - 8 - 8 - 14 - 48 - 20,
             "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_NIC_RSS_VXLAN_060_tcp3.pcap",
             },
        ]
