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
import re


class TestDpdkNicLltLinkEventFunc080(BaseTestCase):
    """
    description: vf场景下配置端口link up/down（5个VF纳管4个）
    test_case_name: vf场景下配置端口link up/down（5个VF纳管4个）
    test_case_number: DPDK_NIC_LLT_LINK_EVENT_FUNC_080
    version: 1.0
    author: TestMate
    preconditions:
        P1.网卡分5个vf，纳管4个，启动dpdk-testpmd
    steps:
        S1.网卡分5个vf，纳管4个，启动dpdk-testpmd
        S2.set link-down port_id，并查询
        S3.scapy构造包，给每个port发送一个报文
        S4.ifconfig eth_vf down
    results:
        E1.启动成功
        E2.断开link的显示为down，其他为up
        E3.down的port不能收到包，其他port可以收包
        E4.用户态的vf link状态不改变
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.网卡分5个vf，纳管4个，启动dpdk-testpmd")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        # 报文 IP 由平台 env.attr 注入（键名 pf_ipv4 / port_ipv4），缺失时用例跳过
        self.pf_ipv4 = getattr(self.ssh_host, "pf_ipv4", None)
        self.port_ipv4 = getattr(self.ssh_client, "port_ipv4", None)

    def test_DPDK_NIC_LLT_LINK_EVENT_FUNC_080(self):
        if not (self.pf_ipv4 and self.port_ipv4):
            pytest.skip("两端 IPv4 未注入：需要 ssh_host.pf_ipv4 / ssh_client.port_ipv4")

        self.info("P2.获取对端服务器MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).is_not_empty()

        self.info("P3.创建5个VF")
        retstr = self.server_channel.create_vf_get_pcie_num(self.ssh_host.pf_name, vf_num=0)
        self.assert_that(retstr).is_not_none()
        vf_pci = self.server_channel.create_vf_get_pcie_num(
            self.ssh_host.pf_name, vf_num=5,
            pattern_pcie=r'[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F]')
        self.assert_that(isinstance(vf_pci, list)).is_true()
        self.assert_that(len(vf_pci)).is_greater_than_or_equal_to(5)

        self.info("P4.把纳管的4个VF的PCI切到用户态")
        for pci in vf_pci[:4]:
            retcode, retstr = self.server_channel.change_pci_to_igb(pci)
            self.assert_that(retcode).is_equal_to(0)

        for data in observations:
            self.info("S1.启动dpdk-testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur2(
                pci_No1=vf_pci[0], pci_No2=vf_pci[1], pci_No3=vf_pci[2], pci_No4=vf_pci[3],
                rxq=4, txq=4)
            self.info("E1.启动成功")
            self.assert_that(retcode).is_equal_to(0)
            self.server_channel.testpmd_send_stop()

            self.info("S1.1获取VF MAC地址")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port info all")
            self.assert_that(retcode).is_equal_to(0)
            pf_mac = re.findall(r"MAC address:\s+(\S+)", retstr)
            self.assert_that(len(pf_mac)).is_greater_than_or_equal_to(2)

            self.info("S1.2清除统计信息")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.3查看端口状态")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port info all")
            self.assert_that(retcode).is_equal_to(0)
            link_status = re.findall(r"Link status:\s+(\S+)", retstr)
            self.assert_that(link_status).is_equal_to(["up", "up", "up", "up"])

            self.info("S1.4开启scapy")
            self.Scapy.run_scapy()

            self.info("S1.5设置报文Eth层参数")
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac[1]
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).is_not_empty()

            self.info("S1.6设置IP层参数")
            data["ip_header"]["src"] = self.port_ipv4
            data["ip_header"]["dst"] = self.pf_ipv4
            data["ip_header"]["len"] = data["length"] - 14 - 4
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).is_not_empty()

            self.info("S1.7设置VLAN层参数")
            vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
            self.assert_that(vlan_head).is_not_empty()

            self.info("S1.8设置data参数")
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)),
                                                  data["length"] - 14 - 4 - 20)
            self.assert_that(data_head).is_not_empty()

            self.info("S1.9构造完整报文流并发送")
            pkt_header = [eth_head, vlan_head, ip_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S1.10查询rx报文数")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port stats all")
            self.assert_that(retcode).is_equal_to(0)
            rx_list = re.findall(r"RX-packets:\s+(\d+)", retstr)
            self.assert_that(rx_list).is_equal_to(["10", "10", "10", "10"])

            self.info("S2.1清除统计信息")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.2设置port 2 link down")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("set link-down port 2")
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(2)

            self.info("S2.3查看端口状态")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port info all")
            self.assert_that(retcode).is_equal_to(0)
            link_status = re.findall(r"Link status:\s+(\S+)", retstr)
            self.info("E2.断开link的显示为down，其他为up")
            self.assert_that(link_status).is_equal_to(["up", "up", "down", "up"])

            self.info("S3.1构造完整报文流并发送")
            self.Scapy.constrct_complete_packet(pkt_header)
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S3.2查询rx报文数")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port stats all")
            self.assert_that(retcode).is_equal_to(0)
            rx_list = re.findall(r"RX-packets:\s+(\d+)", retstr)
            self.info("E3.down的port不能收到包，其他port可以收包")
            self.assert_that(rx_list).is_equal_to(["10", "10", "0", "10"])

            self.info("S4.1设置vf内核网口 down")
            retstr = self.server_channel.dev_down(self.ssh_host.pf_name + "v4")
            self.assert_that(retstr).is_not_none()
            time.sleep(2)

            self.info("S4.2查看端口状态")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show port info all")
            self.assert_that(retcode).is_equal_to(0)
            link_status = re.findall(r"Link status:\s+(\S+)", retstr)
            self.info("E4.用户态的vf link状态不改变")
            self.assert_that(link_status).is_equal_to(["up", "up", "down", "up"])

            self.info("S5.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P5.网卡切回内核态并检查dmesg打印")
            retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_NIC_LLT_LINK_EVENT_FUNC_080_0001", "send_num": 10,
     "send_percentage": 0.12, "stream_name": "ipv4_vlan", "stats": "stats", "off": "off",
     "RX_PATTERN": "RX-packets", "burst_time": 3, "stop_action": "stop",
     "start_action": "start", "tes_mac": "", "rx_cksum": "--enable-rx-cksum",
     "eth_header": {"src": "", "dst": "", "type": "0x8100"},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, "type": "0x0800"},
     "linux_pcap_path_name": r"/home/pcap/LLT_LINK_EVENT_FUNC_030.pcap",
     "pcap_filename_f": "/home/local/pcap/LLT_LINK_EVENT_FUNC_030_cs.pcap",
     "TX_PATTERN": "TX-packets", "rx_error": "RX-errors", "length": 1518,
     "port_stats": "stats", "link_pattern": "Link status"}
]
