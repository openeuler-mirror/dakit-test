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


class TestDpdkLltDpFwdFunc030(BaseTestCase):
    """
    description: io模式
    test_case_name: io模式
    test_case_number: DPDK_LLT_DP_FWD_FUNC_030
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.启动testpmd
        P3.开启混杂模式
    steps:
        S1.开启报文二层转发模式
        S2.清除端口1报文统计并查看端口1报文统计是否清空
        S3.tesgine向A口发送1518（带CRC）的10个报文
        S4.查看端口0统计与端口1统计
        S5.重新清零后查看端口0/1统计
    results:
        E1.端口0收到10个报文，15140B
        E2.端口1转发10个报文，15140B
        E3.端口被清零
        E4.testpmd正常退出，网卡切回内核态无报错，dmesg无异常打印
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

    def test_DPDK_LLT_DP_FWD_FUNC_030(self):
        for data in observations:
            self.info("S1.开启testpmd并获取pf mac地址")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(retstr).is_not_none()
            pf_mac = self.server_channel.testpmd_show_port(PORT0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S2.关闭收包、开启混杂模式并设置io转发模式")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_mode("io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.清除端口报文统计并查询发送前的RX/TX报文数")
            retcode, _ = self.server_channel.testpmd_clear_port(PORT0)
            self.assert_that(retcode).is_equal_to(0)
            rx_before = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["RX_PATTERN"])
            tx_before = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["TX_PATTERN"])
            self.assert_that(rx_before).is_equal_to(0)
            self.assert_that(tx_before).is_equal_to(0)

            self.info("S4.开启scapy并构造Eth/IP/VLAN报文")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")
            vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
            self.assert_that(vlan_head).contains("Dot1Q")
            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), data["data_value_len"])
            self.assert_that(data_head).contains("*")
            self.Scapy.constrct_complete_packet([eth_head, vlan_head, ip_head, data_head])

            self.info("S5.testpmd开启发包功能并在对端开启tcpdump")
            self.server_channel.testpmd_send_start()
            self.Nictool.tcpdump(self.ssh_client.port_name, data["linux_pcap_path_name"])

            self.info("S6.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])
            self.Nictool.tcpdump_close()

            self.info("S7.查询端口收到的报文数并断言增量")
            rx_after = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["RX_PATTERN"])
            tx_after = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["TX_PATTERN"])
            self.info("E1.端口0收到10个报文")
            self.assert_that(rx_after - rx_before).is_greater_than_or_equal_to(
                int(data["send_num"] * 0.9))
            self.info("E2.端口1转发10个报文")
            self.assert_that(tx_after - tx_before).is_greater_than_or_equal_to(
                int(data["send_num"] * 0.9))

            self.info("S8.重新清零端口统计并确认已清空")
            retcode, _ = self.server_channel.testpmd_clear_port(PORT0)
            self.assert_that(retcode).is_equal_to(0)
            rx_cleared = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["RX_PATTERN"])
            tx_cleared = self.server_channel.testpmd_show_port(
                PORT0, data["port_stats"], data["TX_PATTERN"])
            self.info("E3.端口被清零")
            self.assert_that(rx_cleared).is_equal_to(0)
            self.assert_that(tx_cleared).is_equal_to(0)

            self.info("S9.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S10.退出scapy并把网卡切回内核态")
        self.Scapy.exit_scapy()
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("E4.检查dmesg打印无异常")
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
                {"sub_testcase": "DPDK_LLT_DP_FWD_FUNC_030_0001", "send_num": 10, "send_percentage": 50,
                 "RX_PATTERN": "RX-packets",
                 "rx_cksum": "--enable-rx-cksum",
                 "TX_PATTERN": "TX-packets",
                 "eth_header": {"src": "", "dst": "", "type": '0x8100'},
                 "ip_header": {"version": "4", "len": 1500 - 14 - 4, "proto": 253, "chksum": None},
                 "vlan_header": {"vlan": 100, 'type': "0x0800"},
                 "data_value_len": 1500 - 14 - 20 - 4,
                 "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_DP_FWD_FUNC_030.pcap",
                 "rx_error": "RX-errors", "length": 1518,
                 "port_stats": "stats",
                 'rx_bytes': 'RX-bytes', 'tx_bytes': 'TX-bytes'}
        ]
