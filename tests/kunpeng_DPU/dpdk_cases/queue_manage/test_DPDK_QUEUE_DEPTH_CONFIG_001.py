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


class TestDpdkQueueDepthConfig001(BaseTestCase):
    """
    description: 支持配置队列深度
    test_case_name: 支持配置队列深度
    test_case_number: DPDK_QUEUE_DEPTH_CONFIG_001
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动dpdk-testpmd启动参数队列深度为1024
        P2.分别配置tx队列深度为16000，rx队列深度为256，并发包验证
    steps:
        S1.启动testpmd（rxq=2 txq=2）
        S2.查看 rxd（期望 1024）
        S3.停止收包，端口 stop
        S4.配置 rxq/txq 深度（rxd 256 / txd 16000）
        S5.端口 start，查看配置是否成功
        S6.构造报文并打流
        S7.对比打流前后的报文数/字节数统计
        S8.清空统计后校验清零
    results:
        E1.启动成功，查询到 rxd 为 1024
        E2.配置成功，查询到队列深度为 16384、256，能收到报文
        E3.收包统计增加 send_num 条、字节数增加 send_num*length
        E4.清空后统计归零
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

        self.info("P3.获取对端/DUT 端口 IPv4 地址")
        self.peer_ipv4 = self.ssh_client.port_ipv4
        self.pf_ipv4 = self.ssh_host.pf_ipv4
        self.assert_that(self.peer_ipv4).contains(".")
        self.assert_that(self.pf_ipv4).contains(".")

        self.info("P4.关闭DUT网口，PCI 切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_QUEUE_DEPTH_CONFIG_001(self):
        for data in observations:
            self.info("S1.启动testpmd（rxq=2 txq=2）")
            ret = self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num, rxq=2, txq=2)
            self.assert_that(ret).is_not_none()

            self.info("E1.查看 rxd，确认为启动参数 1024")
            qid = random.randint(0, 1)
            retcode, _ = self.server_channel.testpmd_queue_info(
                "rxq", PORT_ID, qid, "Number of RXDs: 1024")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S3.停止收包并停止端口0")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_part_port(PORT_ID, data["stop_action"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.配置 rxq txq 深度（rxd 256 / txd 16000）")
            retcode, _ = self.server_channel.testpmd_port_config("rxd", "256", "all")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_port_config("txd", "16000", "all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.启动端口0")
            retcode, _ = self.server_channel.testpmd_part_port(PORT_ID, data["start_action"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("E2.查看队列深度配置是否生效（RXDs 256 / TXDs 16384）")
            retcode, _ = self.server_channel.testpmd_queue_info(
                "rxq", PORT_ID, random.randint(0, 1), "Number of RXDs: 256")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_queue_info(
                "txq", PORT_ID, random.randint(0, 1), "Number of TXDs: 16384")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S6.开启scapy并构造 eth/vlan/ip/data 报文")
            self.Scapy.run_scapy()

            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            data["ip_header"]["src"] = self.peer_ipv4
            data["ip_header"]["dst"] = self.pf_ipv4
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")

            vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
            self.assert_that(vlan_head).contains("Dot1Q")

            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), 1514 - 14 - 20)
            self.assert_that(data_head).contains("*")

            pkt_header = [eth_head, vlan_head, ip_head, data_head]
            self.assert_that(len(pkt_header)).is_equal_to(4)
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S7.testpmd开启发包功能并清除统计")
            self.server_channel.testpmd_send_start()
            time.sleep(5)
            retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_clear_port_xstats(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S8.读取发送前的 rx packets / rx bytes 统计")
            rx_pkt_bef = self.server_channel.testpmd_show_port(
                PORT_ID, data["stats"], data["rx_pattern"])
            rx_bytes_bef = self.server_channel.testpmd_show_port(
                PORT_ID, data["stats"], data["rx_bytes"])
            self.assert_that(rx_pkt_bef).is_greater_than_or_equal_to(0)
            self.assert_that(rx_bytes_bef).is_greater_than_or_equal_to(0)

            self.info("S9.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("E3.收包个数增加 send_num")
            rx_pkt_aft = self.server_channel.testpmd_show_port(
                PORT_ID, data["stats"], data["rx_pattern"])
            self.assert_that(rx_pkt_aft - rx_pkt_bef).is_equal_to(data["send_num"])

            self.info("E4.收报文字节数增加 send_num*length")
            rx_bytes_aft = self.server_channel.testpmd_show_port(
                PORT_ID, data["stats"], data["rx_bytes"])
            self.assert_that(
                rx_bytes_aft - rx_bytes_bef).is_equal_to(data["send_num"] * data["length"])

            self.info("S10.清除端口报文统计并校验清零")
            retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_clear_port_xstats(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)
            rx_pkt = self.server_channel.testpmd_show_port(
                PORT_ID, data["stats"], data["rx_pattern"])
            rx_bytes = self.server_channel.testpmd_show_port(
                PORT_ID, data["stats"], data["rx_bytes"])
            self.assert_that(rx_pkt).is_equal_to(0)
            self.assert_that(rx_bytes).is_equal_to(0)

            self.info("S11.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S12.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S13.网卡切内核态")
            retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("E5.检查dmesg打印")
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
    {"sub_testcase": "DPDK_QUEUE_DEPTH_CONFIG_001_0001", "send_num": 10, "send_percentage": 0.12,
     "rx_pattern": "RX-packets", "stream_name": "ipv4_vlan", "stats": "stats", "off": "off",
     "burst_time": 3, "stop_action": "stop", "start_action": "start", "tes_mac": "",
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "rx_cksum": "--enable-rx-cksum",
     "pcap_filename_t": r"/home/local/pcap/DPDK_QUEUE_DEPTH_CONFIG_001", "TX_PATTERN": "TX-packets",
     "pcap_filename_f": r"/home/local/pcap/DPDK_QUEUE_DEPTH_CONFIG_001", "rx_error": "RX-errors",
     "eth_header": {"src": "", "dst": "", "type": '0x8100'},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, 'type': "0x0800"},
     "length": 1518, "port_stats": "stats"}
]
