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

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT0 = 0


class TestDpdkLltDpFwdFunc110(BaseTestCase):
    """
    description: kill -9 后dpdk重启能正常收发包
    test_case_name: kill -9 后dpdk重启能正常收发包
    test_case_number: DPDK_LLT_DP_FWD_FUNC_110
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
        P2.启动dpdk后kill -9
    steps:
        S1.再次启动dpdk-testpmd，有预期结果E1
        S2.依次发送ipv4 udp、ipv4 tcp、ipv6 udp、ipv6 tcp报文到dpdk接管的端口
        S3.对端tcpdump抓包并校验转发报文是否被改变
    results:
        E1.能够正确启动
        E2.对端tcpdump抓包，能接受到转发回来的报文，报文未被改变
        E3.testpmd正常退出，网卡切回内核态无报错，dmesg无异常打印
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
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

    def test_DPDK_LLT_DP_FWD_FUNC_110(self):
        for data in observations:
            pcap_name = data["linux_pcap_path_name"]

            self.info("S1.第一次开启testpmd并强制杀掉dpdk进程")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(retstr).is_not_none()
            kill_ret = self.Nictool_server.pkill("testpmd")
            self.assert_that(kill_ret).is_not_none()
            time.sleep(data["kill_wait_time"])

            self.info("S1.1再次开启testpmd并获取pf mac地址")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.info("E1.kill -9 后testpmd能够正确重启")
            self.assert_that(retstr).is_not_none()
            pf_mac = self.server_channel.testpmd_show_port(PORT0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S1.2关闭收包、开启混杂模式并设置io转发模式")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_mode("io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.3开启scapy")
            self.Scapy.run_scapy()

            for index, pkt_header in enumerate(data["packet_groups"], start=1):
                self.info("S2.测试第{}组报文并查询发送前端口RX报文数".format(index))
                rx_before = self.server_channel.testpmd_show_port(
                    PORT0, data["port_stats"], data["RX_PATTERN"])
                self.assert_that(rx_before).is_greater_than_or_equal_to(0)

                self.info("S2.1构造完整报文流")
                pkt_header = [pkt.format(src_mac=self.port1_mac, dst_mac=pf_mac)
                              for pkt in pkt_header]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S2.2开启testpmd发包功能并在对端开启tcpdump")
                self.server_channel.testpmd_send_start()
                self.Nictool.tcpdump(self.ssh_client.port_name, pcap_name)

                self.info("S2.3通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])

                self.info("S2.4在对端关闭tcpdump")
                self.Nictool.tcpdump_close()

                self.info("S2.5验证对端收到的报文是否一致")
                same = self.Nictool.verify_pkt_is_same(self.ssh_client.port_name, pcap_name)
                self.info("E2.重启后转发报文未被改变")
                self.assert_that(same).is_true()

                self.info("S2.6查询端口收到的报文数并断言增量")
                rx_after = self.server_channel.testpmd_show_port(
                    PORT0, data["port_stats"], data["RX_PATTERN"])
                self.assert_that(rx_after - rx_before).is_greater_than_or_equal_to(
                    int(data["send_num"] * 0.9))

                self.info("S2.7清除端口报文统计")
                retcode, _ = self.server_channel.testpmd_clear_port(PORT0)
                self.assert_that(retcode).is_equal_to(0)

            self.info("S3.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S4.退出scapy并把网卡切回内核态")
        self.Scapy.exit_scapy()
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("E3.检查dmesg打印无异常")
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
    {"sub_testcase": "DPDK_LLT_DP_FWD_FUNC_110_0001", "send_num": 10, "send_percentage": 50,
     "RX_PATTERN": "RX-packets",
     "rx_cksum": "--enable-rx-cksum",
     "TX_PATTERN": "TX-packets",
     "eth_header": {"src": "", "dst": "", "type": "0x8000"},
     "ip_header": {"version": "4", "len": None, "proto": None, "chksum": None},
     "ipv6_header": {"version": "6", "nh": "None", "plen": None},
     "udp_header": {"sport": 179, "dport": 179},
     "tcp_header": {"sport": 179, "dport": 179},
     "data_value_len": 1500 - 14 - 20 - 8,
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_DP_FWD_FUNC_100.pcap",
     "rx_error": "RX-errors", "length": 1518,
     "port_stats": "stats",
     "kill_wait_time": 3,
     'rx_bytes': 'RX-bytes', 'tx_bytes': 'TX-bytes',
     "packet_groups": [
         [
             "Ether(src='{src_mac}', dst='{dst_mac}', type=0x8000)",
             "IP(version=4, ihl=None, tos=0, len=None, id=0, src='', dst='', flags=0, frag=0, ttl=64, chksum=None, proto=17, options=[])",
             "UDP(sport=179, dport=179, len=None, chksum=None)",
             "('4' * 1458)"
         ],
         [
             "Ether(src='{src_mac}', dst='{dst_mac}', type=0x8000)",
             "IP(version=4, ihl=None, tos=0, len=None, id=0, src='', dst='', flags=0, frag=0, ttl=64, chksum=None, proto=6, options=[])",
             "TCP(sport=179, dport=179, seq=0, ack=0, dataofs=None, reserved=0, flags=0x002, window=8192, chksum=None, urgptr=0, options=b'')",
             "('9' * 1446)"
         ],
         [
             "Ether(src='{src_mac}', dst='{dst_mac}', type=0x86DD)",
             "IPv6(version=6, tc=0, fl=0, plen=None, nh=6, hlim=255, src='fd00::8', dst='fd00::7')",
             "UDP(sport=179, dport=179, len=None, chksum=None)",
             "('5' * 1438)"
         ],
         [
             "Ether(src='{src_mac}', dst='{dst_mac}', type=0x86DD)",
             "IPv6(version=6, tc=0, fl=0, plen=None, nh=6, hlim=255, src='fd00::8', dst='fd00::7')",
             "TCP(sport=179, dport=179, seq=0, ack=0, dataofs=None, reserved=0, flags=0x002, window=8192, chksum=None, urgptr=0, options=b'')",
             "('7' * 1426)"
         ]
     ]
     }
]
