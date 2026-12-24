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


class TestDpdkLltPfTsoVxlan080(BaseTestCase):
    """
    description: VxLAN场景 IPv6 （EXT）+ IPv6 （EXT）+TCP
    test_case_name: VxLAN场景 IPv6 （EXT）+ IPv6 （EXT）+TCP
    test_case_number: DPDK_LLT_PF_TSO_VXLAN_080
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，两端建立vxlan设备，网络通信正常
        P3.安装iperf或其他发包工具
    steps:
        S1.检查option是否为ON
        S2.所有端口start，设置参数发送特定报文
        S3.解析报文长度
    results:
        E1.option为ON时，接收到报文，并判断报文长度是否符合预期（切片）
        E2.option不为ON时，接收到报文，判断报文长度是否符合预期（不切片）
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

        self.info("P2.驱动成功加载，两端建立vxlan设备，网络通信正常")
        self.port_mac = self.ssh_client.port_pci_mac
        self.assert_that(self.port_mac).is_not_none()

        self.info("P3.网卡切用户态，安装发包工具")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        ret = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num, bind_type="vfio-pci")
        self.assert_that(ret[0]).is_equal_to(0)

    def test_DPDK_LLT_PF_TSO_VXLAN_080(self):
        port_id = 0
        for data in observations:
            self.pcap_client_name = data["linux_pcap_path_name"]

            self.info("S1.开启testpmd，检查option是否为ON")
            self.assert_that(self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num)).contains("testpmd>")
            pf_mac = self.server_channel.testpmd_show_port(port_id, pattern="MAC address")
            self.assert_that(pf_mac).is_not_empty()

            self.info("S2.设置对端MTU值为{}".format(data["mtu"]))
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that("No such device" in ret).is_false()

            for option in data["tso_option"]:
                self.info("S3.testpmd停止收包，所有端口stop，关闭端口混杂")
                self.server_channel.testpmd_send_stop()
                self.server_channel.testpmd_port_run(data["stop_action"], "all")
                self.server_channel.testpmd_set_promisc(port_id, data["off_action"])

                self.info("S4.设置csum outer-ip模式为hw并开启隧道解析")
                ret = self.server_channel.testpmd_set_csum_mode(
                    data["offload_option"], data["offload_mode"], port_id)
                self.assert_that(ret[0]).is_equal_to(0)
                ret = self.server_channel.testpmd_set_parse_tunnel(port_id)
                self.assert_that(ret[0]).is_equal_to(0)

                self.info("S5.设置csum模式，option为ON时设置vxlan tso(mss)值")
                ret = self.server_channel.testpmd_set_mode("csum")
                self.assert_that(ret[0]).is_equal_to(0)
                if option == "ON":
                    ret = self.server_channel.testpmd_tso_set(
                        data["mss"], port_id, mode=data["tso_mode"])
                    self.assert_that(ret[0]).is_equal_to(0)

                self.info("S6.开启scatter，所有端口start，设置mtu值")
                ret = self.server_channel.testpmd_port_config(
                    port_id=port_id, option="rx_offload scatter", value="on")
                self.assert_that(ret[0]).is_equal_to(0)
                self.server_channel.testpmd_port_run(data["start_action"], "all")
                self.server_channel.testpmd_set_mtu(port_id, value=data["mtu"])

                self.info("S7.开启scapy，设置报文外层Eth层参数")
                self.Scapy.run_scapy()
                data["outer_eth_header"]["src"] = self.port_mac
                data["outer_eth_header"]["dst"] = pf_mac
                outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
                self.assert_that(outer_eth_head).is_not_empty()

                self.info("S8.设置外层IPv6层、IPv6扩展头、UDP层、vxlan层参数")
                outer_ipv6_head = self.Scapy.set_ipv6_header(data["outer_ipv6_header"])
                self.assert_that(outer_ipv6_head).is_not_empty()
                outer_ipv6_ext = self.Scapy.set_ipv6_ext(data["outer_ipv6_ext"])
                self.assert_that(outer_ipv6_ext).is_not_none()
                data["udp_header"]["sport"] = data["vxlan_sport"]
                data["udp_header"]["dport"] = data["vxlan_dport"]
                udp_head = self.Scapy.set_udp_header(data["udp_header"])
                self.assert_that(udp_head).is_not_empty()
                vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
                self.assert_that(vxlan_head).is_not_empty()

                self.info("S9.设置报文内层Eth层、IPv6层、IPv6扩展头、TCP层参数")
                data["inner_eth_header"]["src"] = self.port_mac
                data["inner_eth_header"]["dst"] = pf_mac
                inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
                self.assert_that(inner_eth_head).is_not_empty()
                inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ip_header"])
                self.assert_that(inner_ipv6_head).is_not_empty()
                inner_ipv6_ext = self.Scapy.set_ipv6_ext(data["inner_ipv6_ext"])
                self.assert_that(inner_ipv6_ext).is_not_none()
                data["inner_tcp_header"]["options"] = data["inner_tcp_option"]
                tcp_head = self.Scapy.set_tcp_header(data["inner_tcp_header"])
                self.assert_that(tcp_head).is_not_empty()

                self.info("S10.设置data参数，构造完整报文流{}".format(data["stream_name"]))
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)),
                                                      data["data_value_len"])
                self.assert_that(data_head).is_not_empty()
                if data["test_sub_case"].endswith("_0001"):
                    pkt_header = [outer_eth_head, outer_ipv6_head, outer_ipv6_ext,
                                  udp_head, vxlan_head, inner_eth_head, inner_ipv6_head,
                                  tcp_head, data_head]
                elif data["test_sub_case"].endswith("_0002"):
                    pkt_header = [outer_eth_head, outer_ipv6_head, udp_head, vxlan_head,
                                  inner_eth_head, inner_ipv6_head, inner_ipv6_ext,
                                  tcp_head, data_head]
                else:
                    pkt_header = [outer_eth_head, outer_ipv6_head, outer_ipv6_ext,
                                  udp_head, vxlan_head, inner_eth_head, inner_ipv6_head,
                                  inner_ipv6_ext, tcp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S11.在对端开启tcpdump")
                self.Nictool.tcpdump(dev=self.ssh_client.port_name,
                                     filename=self.pcap_client_name)

                self.info("S12.发包前清理统计信息，开启发包功能")
                self.server_channel.testpmd_send_stop()
                ret = self.server_channel.testpmd_clear_port(port_id)
                self.assert_that(ret[0]).is_equal_to(0)
                time.sleep(2)
                self.server_channel.testpmd_send_start()
                time.sleep(10)

                self.info("S13.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])
                time.sleep(2)

                self.info("E1.读取发送后的rx packets数量统计")
                rx_packet_num = self.server_channel.testpmd_show_port(
                    port_id, data["port_stats"], data["rx_packets"])
                self.assert_that(rx_packet_num).is_equal_to(data["send_num"])

                self.info("S14.在对端关闭tcpdump并解析报文长度")
                self.Nictool.tcpdump_close()
                len_list = self.Nictool.pcap_parse(
                    self.pcap_client_name, "frame.len",
                    filter_str="eth.src==%s" % pf_mac)
                self.assert_that(len_list).is_not_empty()

                retcode, err_list = self.server_channel.message_tso_len_compare(
                    len_list, data["compare_len"])
                if option == "ON":
                    self.info("E2.option为ON时判断报文长度是否符合预期（切片）")
                    self.assert_that(retcode).is_equal_to(0)
                else:
                    self.info("E3.option不为ON时判断报文长度是否符合预期（不切片）")
                    self.assert_that(retcode).is_equal_to(1)

            self.info("S15.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S16.关闭scapy，恢复对端MTU值")
            self.Scapy.exit_scapy()
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that("No such device" in ret).is_false()

            self.info("S17.网卡切回内核态，检查dmesg打印")
            ret = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(ret[0]).is_equal_to(0)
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
    {"test_sub_case": "DPDK_LLT_PF_TSO_VXLAN_080_0001", "send_num": 1, "send_percentage": 0.12,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats", "custom_value": "",
     "length": 9000, "mtu": 9600, "mss": 1460, "pattern": "TX-errors", "rx_packets": "RX-packets",
     "off_action": "off", "stop_action": "stop", "tso_mode": "tunnel_tso",
     "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
     "stream_name": "ipv6 + ext + udp + vxlan + mac + ipv6 + tcp", "compare_len": 1616,
     "default_mtu": 1500,
     "hash_type_list": ["all"],
     "vxlan_sport": 1024, "vxlan_dport": 4789,
     "outer_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "outer_ipv6_header": {"src": "2001:db8::10", "dst": "2001:db8::20",
                           "version": "6", "nh": "0", "plen": 9000 - 14},
     "outer_ipv6_ext": {"nh": "17"},
     "inner_ipv6_ext": {"nh": "6"},
     "udp_header": {"sport": 1024, "dport": 4789, "len": 9000 - 14 - 48, "chksum": None},
     "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "inner_ip_header": {"src": "2001:db8::10", "dst": "2001:db8::20",
                         "version": "6", "nh": "6", "plen": 8908},
     "inner_tcp_header": {"flags": "0x0010"},
     "vxlan_header": {},
     "inner_ip_option": [],
     "inner_tcp_option": b'',
     "data_value_len": 8848,
     'Header': ['ETHERNET2', 'IPv4', 'UDP', 'VxLAN', 'ETHERNET2', 'IPv6', 'TCP'],
     'option': {'OptionPath': 'IPv4.options', 'OptionType': 'timestamp'},
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_PF_TSO_VXLAN_080_tcp1.pcap",
     "tso_option": ["OFF", "ON"]
     },
    {"test_sub_case": "DPDK_LLT_PF_TSO_VXLAN_080_0002", "send_num": 1, "send_percentage": 0.12,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats", "custom_value": "",
     "length": 9000, "mtu": 9600, "mss": 1460, "pattern": "TX-errors", "rx_packets": "RX-packets",
     "off_action": "off", "stop_action": "stop", "tso_mode": "tunnel_tso",
     "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
     "stream_name": "ipv6 + udp + vxlan + mac + ipv6 + ext + tcp", "compare_len": 1616,
     "default_mtu": 1500,
     "hash_type_list": ["all"],
     "vxlan_sport": 1024, "vxlan_dport": 4789,
     "outer_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "outer_ipv6_header": {"src": "2001:db8::10", "dst": "2001:db8::20",
                           "version": "6", "nh": "17", "plen": 9000 - 14},
     "outer_ipv6_ext": {"nh": "17"},
     "udp_header": {"sport": 1024, "dport": 4789, "len": 9000 - 14 - 40, "chksum": None},
     "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "inner_ip_header": {"src": "2001:db8::10", "dst": "2001:db8::20",
                         "version": "6", "nh": "0", "plen": 8916},
     "inner_ipv6_ext": {"nh": "6"},
     "inner_tcp_header": {"flags": "0x0010"},
     "vxlan_header": {},
     "inner_ip_option": [],
     "inner_tcp_option": b'',
     "data_value_len": 8848,
     'Header': ['ETHERNET2', 'IPv4', 'UDP', 'VxLAN', 'ETHERNET2', 'IPv6', 'IPV6_HOPOPT', 'TCP'],
     "chk_sum_field": {'L4ChecksumAutoFill': 'FALSE'},
     'option': {'OptionPath': 'IPv4_2.options', 'OptionType': 'timestamp'},
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_PF_TSO_VXLAN_080_tcp2.pcap",
     "tso_option": ["OFF", "ON"]
     },
    {"test_sub_case": "DPDK_LLT_PF_TSO_VXLAN_080_0003", "send_num": 1, "send_percentage": 0.12,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats", "custom_value": "12345678",
     "length": 9000, "mtu": 9600, "mss": 1460, "pattern": "TX-errors", "rx_packets": "RX-packets",
     "off_action": "off", "stop_action": "stop", "tso_mode": "tunnel_tso", "tcp_hdr_len": 6,
     "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
     "stream_name": "ipv6 + ext + udp + vxlan + mac + ipv6 + ext + tcp", "compare_len": 1624,
     "default_mtu": 1500,
     "hash_type_list": ["all"],
     "vxlan_sport": 1024, "vxlan_dport": 4789,
     "outer_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "outer_ipv6_header": {"src": "2001:db8::10", "dst": "2001:db8::20",
                           "version": "6", "nh": "0", "plen": 9000 - 14},
     "outer_ipv6_ext": {"nh": "17"},
     "udp_header": {"sport": 1024, "dport": 4789, "len": 9000 - 14 - 48, "chksum": None},
     "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "inner_ip_header": {"src": "2001:db8::10", "dst": "2001:db8::20",
                         "version": "6", "nh": "0", "plen": 8908},
     "inner_ipv6_ext": {"nh": "6"},
     "inner_tcp_header": {"flags": "0x0010"},
     "vxlan_header": {},
     "inner_ip_option": [],
     "inner_tcp_option": b'',
     "data_value_len": 8840,
     'Header': ['ETHERNET2', 'IPv4', 'UDP', 'VxLAN', 'ETHERNET2', 'IPv4', 'TCP', 'Custom'],
     "chk_sum_field": {'L4ChecksumAutoFill': 'FALSE'},
     'option': {'OptionPath': ['IPv4.options', 'IPv4_2.options'],
                'OptionType': ['timestamp', 'timestamp']},
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_PF_TSO_VXLAN_080_tcp3.pcap",
     "tso_option": ["OFF", "ON"]
     },
]
