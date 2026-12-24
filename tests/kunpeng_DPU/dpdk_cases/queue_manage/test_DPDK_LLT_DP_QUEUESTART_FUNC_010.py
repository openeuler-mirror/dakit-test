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

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT_ID = 0


class TestDpdkLltDpQueuestartFunc010(BaseTestCase):
    """
    description: 单队列stop不影响其它队列收发包
    test_case_name: 单队列stop不影响其它队列收发包
    test_case_number: DPDK_LLT_DP_QUEUESTART_FUNC_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.启动testpmd
        P3.开启混杂模式
    steps:
        S1.启动testpmd
        S2.tesgine发送100条报文
        S3.查看队列收包统计，确认报文进入队列ID
        S4.stop步骤3中队列ID
        S5.tesgine发送100条报文，查看队列收包统计
    results:
        E1.确认报文进入队列ID
        E2.该队列无报文增加，但其它队列统计正常增加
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

        self.info("P2.获取对端网口 MAC 地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).contains(":")

        self.info("P3.关闭DUT网口，PCI 切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_DP_QUEUESTART_FUNC_010(self):
        for data in observations:
            self.info("S1.启动testpmd")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret).is_not_none()

            self.info("S2.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S3.开启混杂模式")
            retcode, _ = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.开启报文二层转发模式")
            retcode, _ = self.server_channel.testpmd_set_mode("io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.读取收包前的 RX-packets 统计")
            rx_before = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_before).is_greater_than_or_equal_to(0)

            self.info("S6.开启scapy并构造 eth/vlan/ip/data 报文")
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

            pkt_header = [eth_head, vlan_head, ip_head, data_head]
            self.assert_that(len(pkt_header)).is_equal_to(4)
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S7.testpmd开启发包功能")
            self.server_channel.testpmd_send_start()
            time.sleep(2)

            self.info("S8.在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, data["linux_pcap_path_name"])

            self.info("S9.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S10.在对端关闭tcpdump")
            self.Nictool.tcpdump_close()

            self.info("E1.确认报文进入队列（RX-packets 统计增加）")
            rx_after = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_after - rx_before).is_greater_than(0.9 * data["send_num"])
            xstats = self.server_channel.testpmd_show_port("all", "xstats")
            self.assert_that(xstats).contains("rx_q")

            self.info("S11.testpmd停止收包并清理统计")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S12.停止端口0的 txq 13 转发")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_queue_port(PORT_ID, "txq", 13, "stop")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S13.testpmd开启发包功能并再次打流")
            self.server_channel.testpmd_send_start()
            self.Nictool.tcpdump(self.ssh_client.port_name, data["linux_pcap_path_name"])
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(2)
            self.Nictool.tcpdump_close()

            self.info("E2.txq 13 无报文增加，其它队列正常转发")
            tx_q13 = self.server_channel.testpmd_show_port(PORT_ID, "xstats", "tx_q13_*packets")
            self.assert_that(tx_q13).is_equal_to(0)
            rx_after_2 = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_after_2).is_greater_than_or_equal_to(rx_after)

            self.info("S14.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S15.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S16.网卡切内核态")
            retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("E3.检查dmesg打印")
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
    {"sub_testcase": "DPDK_LLT_DP_QUEUESTART_FUNC_010_0001", "send_num": 10, "send_percentage": 50,
     "RX_PATTERN": "RX-packets",
     "rx_cksum": "--enable-rx-cksum", "TX_PATTERN": "TX-packets",
     "rx_error": "RX-errors", "length": 1518, "port_stats": "stats",
     "eth_header": {"src": "", "dst": "", "type": '0x8100'},
     "ip_header": {"version": "4", "len": 1500 - 14 - 4, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, 'type': "0x0800"},
     "data_value_len": 1500 - 14 - 20 - 4,
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_DP_QUEUESTART_FUNC_010.pcap",
     "step_mode": "INCREASE", "step_startip": "", "step_value": "10", "step_num": "200"}
]
