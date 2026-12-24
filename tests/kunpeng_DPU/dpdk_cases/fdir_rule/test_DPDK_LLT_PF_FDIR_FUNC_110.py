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

ETH_HEADERLEN = 14
IP_HEADERLEN = 20
UDP_HEADERLEN = 8
VXLAN_HEADERLEN = 8
TCP_HEADERLEN = 20


class TestDpdkLltPfFdirFunc110(BaseTestCase):
    """
    description: 隧道报文支持eth + ipv4 + vxlan + ipv4 + tcp规则添加和删除测试（外层dip + 外层sip，内层dip + 内层sip，内层dport + 内层sport）
    test_case_name: 隧道报文支持eth + ipv4 + vxlan + ipv4 + tcp规则添加和删除测试（外层dip + 外层sip，内层dip + 内层sip，内层dport + 内层sport）
    test_case_number: DPDK_LLT_PF_FDIR_FUNC_110
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，网络通信正常
        P3.启动testpmd，停止testpmd收包
        P4.关闭混杂模式
    steps:
        S1.设置testpmd工作模式为rxonly
        S2.驱动设备添加DIP+内层port的vxlan报文规则，查看mac表规则是否一致，发送特定报文并检查是否接收到报文，清除所有报文
        S3.驱动设备删除DIP+内层port的vxlan报文规则，查看mac表规则是否一致，发送特定报文并检查是否接收到报文，清除所有报文
        S4.退出testpmd工具
    results:
        E1.设置成功
        E2.mac表规则一致，规则队列接收到报文
        E3.规则删除后mac表无对应key，报文不再上送规则队列
        E4.退出成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡初始化，驱动加载正常，启动testpmd并停止收包")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取本端与对端服务器MAC地址")
        self.pf_mac = self.server_channel.get_mac(self.ssh_host.pf_name)
        self.assert_that(self.pf_mac).is_not_empty()
        self.peer_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.peer_mac).is_not_empty()

        self.info("P3.pci切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(self.server_channel.change_pci_to_igb(
            self.ssh_host.pf_pci_num, bind_type="vfio-pci")[0]).is_equal_to(0)

    def test_DPDK_LLT_PF_FDIR_FUNC_110(self):
        for data in observations:
            self.info("S1.1开启testpmd 并停止收包")
            retstr = self.server_channel.testpmd_run(dpdk_version="21.11",
                                                     pci_No1=self.ssh_host.pf_pci_num,
                                                     rxq=16, txq=16)
            self.assert_that(retstr).contains("testpmd>")
            self.server_channel.testpmd_send_stop()

            self.info("S1.2关闭混杂模式")
            self.assert_that(self.server_channel.testpmd_set_promisc("all", "off")[0]).is_equal_to(0)

            self.info("S1.3设置testpmd工作模式为rxonly")
            self.assert_that(self.server_channel.testpmd_set_mode(data["option2"])[0]).is_equal_to(0)

            for i in range(2):
                if i == 0:
                    expect_info = data["hinicadm_table_check_info"]
                    self.info("S2.1将设备驱动起来并下发DIP+内层port的vxlan报文的规则命令")
                    retcode, rule = self.server_channel.flow_create_message_type_rules(
                        sip=data["src_ipv4"], dip=data["dst_ipv4"],
                        message_type=data["message_type"], queue_num=data["queue_num"],
                        src=data["src"])
                    self.assert_that(retcode).is_equal_to(0)
                else:
                    expect_info = "NO key"
                    self.info("S3.1删除相应的规则")
                    retcode, ret_str = self.server_channel.flow_del_message_type_rules()
                    self.assert_that(retcode).is_equal_to(0)

                self.info("S2.2新服务器窗口查看芯片配置")
                retcode, fdir_info = self.server_channel.get_table_mac_info(
                    self.ssh_host.pf_hinic, rule=rule)
                self.assert_that(retcode).is_equal_to(0)

                self.info("E1.判断mac表规则是否一致")
                self.assert_that(
                    self.server_channel.check_fdir(fdir_info, expect_info)[0]).is_equal_to(0)

                self.info("S2.3 testpmd开启发包功能")
                self.server_channel.testpmd_send_start()

                self.info("S2.4开启scapy")
                self.Scapy.run_scapy()

                self.info("S2.5设置报文外层Eth层参数")
                data["outer_eth_header"]["src"] = self.peer_mac
                data["outer_eth_header"]["dst"] = self.pf_mac
                outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
                self.assert_that(outer_eth_head).contains("Ether(")

                self.info("S2.6设置外层IP层参数")
                data["outer_ipv4_header"]["src"] = data["src_ipv4"]
                data["outer_ipv4_header"]["dst"] = data["dst_ipv4"]
                outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])
                self.assert_that(outer_ipv4_head).contains("IP(")

                self.info("S2.7设置外层UDP层参数")
                outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
                self.assert_that(outer_udp_head).contains("UDP(")

                self.info("S2.8设置vxlan层参数")
                vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
                self.assert_that(vxlan_head).contains("VXLAN(")

                self.info("S2.9设置报文内层Eth层参数")
                inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
                self.assert_that(inner_eth_head).contains("Ether(")

                self.info("S2.10设置内层IP层参数")
                data["inner_ipv4_header"]["src"] = data["inner_src_ipv4"]
                data["inner_ipv4_header"]["dst"] = data["inner_dst_ipv4"]
                inner_ipv4_head = self.Scapy.set_ip_header(data["inner_ipv4_header"])
                self.assert_that(inner_ipv4_head).contains("IP(")

                self.info("S2.11设置内层TCP层参数")
                data["inner_tcp_header"]["sport"] = data["tcp_sport"]
                data["inner_tcp_header"]["dport"] = data["tcp_dport"]
                inner_tcp_head = self.Scapy.set_tcp_header(data["inner_tcp_header"])
                self.assert_that(inner_tcp_head).contains("TCP(")

                self.info("S2.12设置data参数")
                data_len = data["length"] - ETH_HEADERLEN - IP_HEADERLEN - UDP_HEADERLEN - \
                    VXLAN_HEADERLEN - ETH_HEADERLEN - IP_HEADERLEN - TCP_HEADERLEN
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).is_not_none()

                self.info("S2.13构造完整报文流")
                pkt_header = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                              inner_eth_head, inner_ipv4_head, inner_tcp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)
                self.assert_that(len(pkt_header)).is_equal_to(8)

                self.info("S2.14通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                time.sleep(3)

                self.info("E2.查询最后队列是否接收到报文")
                rx_packets = self.server_channel.testpmd_show_port(
                    data["PORT_ID"], data["port_stats"], 'rx_q14_*packets')
                if i == 0:
                    self.assert_that(rx_packets).is_equal_to(data["send_num"])
                else:
                    self.assert_that(rx_packets).is_equal_to(0)

                self.info("S2.15清除所有报文")
                self.assert_that(self.server_channel.testpmd_clear_port_xstats(
                    data["PORT_ID"])[0]).is_equal_to(0)

            self.info("S4.退出testpmd工具")
            self.server_channel.testpmd_quit()

            self.info("S4.1网卡切内核态")
            self.assert_that(self.server_channel.change_pci_to_hinic(
                self.ssh_host.pf_pci_num)[0]).is_equal_to(0)

            self.info("E4.检查dmesg打印")
            self.assert_that(self.server_channel.dmesg_check()[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_FEATURE = "DPDK_NIC"
TESTCASE_NAME = "DIP+VXLAN+IPV6+TCP+源SPORT添加和删除测试"
TESTCASE_NUMBER = ["DPDK_LLT_PF_FDIR_FUNC_110"]
TESTCASE_TOPOLOGY = 5
# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
MESSAGE = ["TCP", "UDP", "ICMP"]


observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",
             "option2": "rxonly", "devname": "hinic0", "src_ipv4": "", "dst_ipv4": "",
             "stream_name": "DPDK_NIC_LLT_FDIR_DIP_VXLAN_SPORT_01", "inner_src_ipv4": "", "src": 2,
             "inner_dst_ipv4": "", "tcp_sport": 21, "tcp_dport": 22,
             "send_num": 100, "speed_rate": 20, "time_sleep": 5, "PORT_ID": "all", "port_stats": "xstats",
             "message_type": "udp / vxlan / eth / ipv4 src mask 0xffffffff src spec 0x1020304 dst mask 0xffffffff "
                             "dst spec 0x1020305 / tcp src mask 0xffff src spec 0x0015 dst mask 0xffff dst spec 0x0016",
             "length": 1514, "dst_ip": "", 'queue_num': '14', "src_port": 21, "udp_cs": 0, "tcp_ack": 1,
             'hinicadm_table_check_info': ['key_info:tunnel_flag=0x1', 'key_info:sip=', 'key_info:dip=',
                                           'key_info:protocol=0x6', 'key_info:src_port=0x15', 'key_info:dst_port=0x16',
                                           'key_info:ext_sip=', 'key_info:ext_dip=', 'fdir q_id=0xe'],
             'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
             'outer_ipv4_header': {"version": "4", "proto": 17, "len": 1500},
             'outer_udp_header': {'len': 1480, 'dport': 4789, 'chksum': 0},
             'vxlan_header': {}, 'inner_eth_header': {}, 'inner_ipv4_header': {"version": "4", "proto": 6, "len": 1450},
             'inner_tcp_header': {"flags": "0x0010", "chksum": None}
             }
        ]
