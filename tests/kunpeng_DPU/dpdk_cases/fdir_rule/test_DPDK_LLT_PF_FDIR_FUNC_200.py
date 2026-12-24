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


class TestDpdkLltPfFdirFunc200(BaseTestCase):
    """
    description: 隧道报文支持eth + ipv4 + vxlan + ipv6 + tcp(dport 179)规则添加和删除测试（外层dip + 外层sip，内层dip + 内层sip，内层BGP）
    test_case_name: 隧道报文支持eth + ipv4 + vxlan + ipv6 + tcp(dport 179)规则添加和删除测试（外层dip + 外层sip，内层dip + 内层sip，内层BGP）
    test_case_number: DPDK_LLT_PF_FDIR_FUNC_200
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，网络通信正常
        P3.启动testpmd，停止testpmd收包
        P4.关闭混杂模式
    steps:
        S1.设置testpmd工作模式为rxonly
        S2.驱动设备添加DIP+内层port的vxlan报文规则，查看mac表规则是否一致，设置参数发送特定报文，检查是否接收到报文。清除所有报文
        S3.驱动设备删除DIP+内层port的vxlan报文规则，查看mac表规则是否一致，设置参数发送特定报文，检查是否接收到报文。清除所有报文
        S4.退出testpmd工具
    results:
        E1.设置成功
        E2.mac表规则一致，接收到报文
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡进行初始化，驱动加载且网络通信正常")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取本端与对端MAC地址")
        self.pf_mac = self.server_channel.get_mac(self.ssh_host.pf_name)
        self.client_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.pf_mac).contains(":")
        self.assert_that(self.client_mac).contains(":")

        self.info("P3.网口down后PCI切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        ret = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num, bind_type="vfio-pci")
        self.assert_that(ret[0]).is_equal_to(0)

    def test_DPDK_LLT_PF_FDIR_FUNC_200(self):
        for data in observations:
            self.info("S1.开启testpmd，停止收包并关闭混杂模式")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, rxq=16, txq=16)
            self.assert_that(ret).is_not_none()
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S1.1设置testpmd工作模式为rxonly")
            ret = self.server_channel.testpmd_set_mode(data["option2"])
            self.assert_that(ret[0]).is_equal_to(0)

            for i in range(2):
                self.info("S2.清空xstats并读取收包前队列计数")
                self.server_channel.testpmd_clear_port_xstats(data["PORT_ID"])
                rx_before = self.server_channel.testpmd_show_port(
                    data["PORT_ID"], data["port_stats"], "rx_q15_packets")
                self.assert_that(rx_before).is_not_none()

                if i == 0:
                    info_value = data["hinicadm_table_check_info"]
                    self.info("S2.1下发DIP+内层port的vxlan报文规则")
                    ret, rule = self.server_channel.flow_create_message_type_rules(
                        sip=data["src_ipv4"], dip=data["dst_ipv4"], message_type=data["message_type"],
                        queue_num=data["queue_num"], src=data["src"])
                    self.assert_that(ret).is_equal_to(0)
                else:
                    info_value = "NO key"
                    self.info("S3.1删除相应的规则")
                    ret, ret_str = self.server_channel.flow_del_message_type_rules()
                    self.assert_that(ret).is_equal_to(0)

                self.info("S2.2新服务器窗口查看芯片配置")
                ret, fdir_info = self.Nictool_server.get_table_mac_info(
                    self.ssh_host.pf_hinic, rule=rule)
                self.assert_that(ret).is_equal_to(0)

                self.info("S2.3判断mac表规则是否一致")
                ret, ret_str = self.Nictool_server.check_fdir(fdir_info, info_value)
                self.assert_that(ret).is_equal_to(0)

                self.info("S2.4启动scapy")
                self.Scapy.run_scapy()

                self.info("S2.5设置报文外层Eth层参数")
                data["outer_eth_header"]["src"] = self.client_mac
                data["outer_eth_header"]["dst"] = self.pf_mac
                outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])

                self.info("S2.6设置外层IP层参数")
                data["outer_ipv4_header"]["src"] = data["src_ipv4"]
                data["outer_ipv4_header"]["dst"] = data["dst_ipv4"]
                outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])

                self.info("S2.7设置外层UDP层参数")
                outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])

                self.info("S2.8设置vxlan层参数")
                vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])

                self.info("S2.9设置报文内层Eth层参数")
                inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])

                self.info("S2.10设置内层IPV6层参数")
                data["inner_ipv6_header"]["src"] = data["src_ipv6"]
                data["inner_ipv6_header"]["dst"] = data["dst_ipv6"]
                inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])

                self.info("S2.11设置内层TCP参数")
                data["inner_tcp_header"]["sport"] = data["tcp_sport"]
                data["inner_tcp_header"]["dport"] = data["tcp_dport"]
                inner_tcp_head = self.Scapy.set_tcp_header(data["inner_tcp_header"])

                self.info("S2.12设置data参数")
                # 14(Eth头) 20(IPv4头) 8(UDP头) 8(VXLAN头) 14(Eth头) 40(IPv6头) 20(TCP头)
                data_len = data["length"] - 14 - 20 - 8 - 8 - 14 - 40 - 20
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)

                self.info("S2.13构造完整报文流")
                pkt_header = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                              inner_eth_head, inner_ipv6_head, inner_tcp_head, data_head]
                ret = self.Scapy.constrct_complete_packet(pkt_header)
                self.assert_that(ret[0]).is_equal_to(0)

                self.info("S2.14通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                time.sleep(2)

                self.info("S2.15 testpmd开启收包功能")
                self.server_channel.testpmd_send_start()

                self.info("E1.查询最后队列接收报文数，取收包前后差值")
                rx_after = self.server_channel.testpmd_show_port(
                    data["PORT_ID"], data["port_stats"], "rx_q15_packets")
                rx_delta = rx_after - rx_before
                if i == 0:
                    self.assert_that(rx_delta).is_equal_to(data["send_num"])
                else:
                    self.assert_that(rx_delta).is_equal_to(0)

                self.info("S2.16清除所有报文")
                ret = self.server_channel.testpmd_clear_port_xstats(data["PORT_ID"])
                self.assert_that(ret[0]).is_equal_to(0)

            self.info("S4.退出testpmd工具")
            self.server_channel.testpmd_quit()

        self.info("S5.网卡切内核态并检查dmesg打印")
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
    {"sub_testcase": "DPDK_LLT_PF_FDIR_FUNC_200_0001", "stream_type": "ipv6", 'tcp_ack': '1',
     "option2": "rxonly", "devname": "hinic0", "src_ipv4": "", "dst_ipv4": "",
     "length": 1514, "stream_name": "DPDK_NIC_LLT_FDIR_DIP_VXLAN_SPORT_01", "dst_ipv6": "fd00::4",
     "src": 2, "send_num": 100, "speed_rate": 20, "time_sleep": 5, "PORT_ID": "all",
     "port_stats": "xstats", "eth": "eth2", "num": "8", "tcp_sport": 179, "tcp_dport": 179,
     "udp_cs": '0', "src_ipv6": "fd00::5",
     "message_type": "udp / vxlan / eth / ipv6  src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec "
                     "fd00::5 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec "
                     "fd00::4  / tcp src mask 0xffff src spec 179 dst mask 0xffff dst spec 179 ",
     "DST_IP": "0x1020307", "ip": "", "dst_mac1": "", 'queue_num': '15',
     'hinicadm_table_check_info': ['key_info_vxlan:tunnel_flag=0x1', 'key_info_vxlan:ext_sip=',
                                   'key_info_vxlan:ext_dip=', 'key_info_vxlan:ipv6_key0=0x3000',
                                   'key_info_vxlan:protocol=0x6', 'key_info_vxlan:ipv6_key7=0x3',
                                   'key_info_vxlan:src_port=0xb3', 'key_info_vxlan:dst_port=0xb3',
                                   'fdir q_id=0xf'],
     'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
     'outer_ipv4_header': {"version": "4", "proto": 17, "len": 1500},
     'outer_udp_header': {'len': 1480, 'dport': 4789, 'chksum': 0},
     'vxlan_header': {}, 'inner_eth_header': {"type": "0x86dd"},
     'inner_ipv6_header': {"version": "6", "nh": 6, "plen": 1410},
     'inner_tcp_header': {"flags": "0x0010", "chksum": None},
     },
]
