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


class TestDpdkLltEthPromiscFunc020(BaseTestCase):
    """
    description: 开启混杂模式
    test_case_name: 开启混杂模式
    test_case_number: DPDK_LLT_ETH_PROMISC_FUNC_020
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.获取对端服务器MAC地址
        P3.关闭DUT网口并把PCI切到用户态
    steps:
        S1.启动testpmd并获取端口0的MAC地址
        S2.停止收包并设置报文二层转发模式为io
        S3.开启端口0混杂模式、关闭全组广播、关闭vlan过滤
        S4.清除端口报文统计并读取发送前的TX包数
        S5.开启scapy并启动testpmd发包
        S6.构造目的MAC为端口MAC的单播报文（Eth/IP/TCP/data）
        S7.通过scapy发送指定数量的报文
        S8.查询是否收到报文（预期能收到）
        S9.关闭testpmd、退出scapy、网卡切内核态并检查dmesg打印
    results:
        E1.启动testpmd、开启混杂模式/allmulti关闭/vlan过滤关闭均无报错
        E2.目的MAC为端口MAC的单播报文可以接收，TX包数差值不小于1
        E3.网卡切内核态无报错，dmesg无异常打印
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

    def test_DPDK_LLT_ETH_PROMISC_FUNC_020(self):
        for data in observations:
            self.info("S1.启动testpmd并获取端口0的MAC地址")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(retstr).is_not_none()
            pf_mac = self.server_channel.testpmd_show_port(PORT0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S2.停止收包并设置报文二层转发模式为io")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_set_mode("io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.开启端口0混杂模式、关闭全组广播、关闭vlan过滤")
            retcode, _ = self.server_channel.testpmd_set_promisc(str(PORT0), "on")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_vlan_set("off", PORT0)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_allmulti(PORT0, "off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.清除端口报文统计并读取发送前的TX包数")
            retcode, _ = self.server_channel.testpmd_clear_port(PORT0)
            self.assert_that(retcode).is_equal_to(0)
            tx_before = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["TX_PATTERN"])
            self.assert_that(tx_before).is_greater_than_or_equal_to(0)

            self.info("S5.开启scapy并启动testpmd发包")
            self.Scapy.run_scapy()
            self.server_channel.testpmd_send_start()

            self.info("S6.构造目的MAC为端口MAC的单播报文")
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")
            data["tcp_header"]["flags"] = "0x0010"
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            self.assert_that(tcp_head).contains("TCP")
            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), 1500 - 20 - 20)
            self.assert_that(data_head).contains("*")
            pkt_header = [eth_head, ip_head, tcp_head, data_head]
            self.assert_that(len(pkt_header)).is_equal_to(4)
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S7.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])

            self.info("S8.查询是否收到报文（预期能收到）")
            tx_after = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["TX_PATTERN"])
            self.info("E2.目的MAC为端口MAC的单播报文可以接收")
            self.assert_that(tx_after - tx_before).is_greater_than_or_equal_to(1)

            self.info("S9.关闭testpmd、退出scapy、网卡切内核态并检查dmesg打印")
            self.server_channel.testpmd_quit()
            self.Scapy.exit_scapy()
            retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)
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
            {"sub_testcase": "DPDK_LLT_ETH_PROMISC_FUNC_020_0001",
             "send_num": 10, "send_percentage": 50,
             "RX_PATTERN": "RX-packets",
             "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "rx_cksum": "--enable-rx-cksum",
             "TX_PATTERN": "TX-packets",
             "eth_header": {"src": "", "dst": "", "type": '0x0800'},
             "ip_header": {"version": "4", "len": 1500, "proto": 6, "chksum": None},
             "tcp_header": {"sport": 0, "dport": 0},
             "rx_error": "RX-errors", "length": 1514, "port_stats": "stats",
             "dmac": ""}
        ]
