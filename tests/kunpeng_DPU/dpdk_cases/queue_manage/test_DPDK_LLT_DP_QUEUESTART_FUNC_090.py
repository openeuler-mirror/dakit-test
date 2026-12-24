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
# testpmd 启动时配置的 rxq/txq 数量
QUEUE_NUM = 4


class TestDpdkLltDpQueuestartFunc090(BaseTestCase):
    """
    description: 端口启停和队列启停影响验证
    test_case_name: 端口启停和队列启停影响验证
    test_case_number: DPDK_LLT_DP_QUEUESTART_FUNC_090
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动testpmd，rxq和txq为2
        P2.设置端口启停为stop（port stop 0）
        P3.查询端口0所有队列的rxq和txq状态
        P4.设置端口启停为start（port start 0）
        P5.查询端口0所有队列的rxq和txq状态
        P6.对端scapy发送带跳变的报文40个
        P7.查询队列的接收情况
    steps:
        S1.启动testpmd并构造带TCP跳变的报文
        S2.查询端口0所有队列的rxq/txq状态为 started
        S3.打流并查看端口统计
        S4.端口stop并查询所有队列的rxq/txq状态
        S5.端口start并查询所有队列的rxq/txq状态
        S6.再次打流并查询队列接收情况
    results:
        E1.所有队列的txq和rxq均为 start
        E2.端口stop后所有队列的txq和rxq均为 stop
        E3.端口start后所有队列的txq和rxq均为 start
        E4.重新打流后队列接收统计增加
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

    def _check_queue_state(self, state, queue_type):
        """逐个查询端口0所有队列状态。"""
        for qid in range(QUEUE_NUM):
            expect = "{} queue state: {}".format(
                "Rx" if queue_type == "rxq" else "Tx", state)
            retcode, _ = self.server_channel.testpmd_queue_info(
                queue_type, PORT_ID, qid, expect)
            self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_DP_QUEUESTART_FUNC_090(self):
        for data in observations:
            self.info("S1.启动testpmd（rxq=4 txq=4）")
            ret = self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num, rxq=4, txq=4)
            self.assert_that(ret).is_not_none()

            self.info("S2.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S3.开启混杂模式并开启报文二层转发模式")
            retcode, _ = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_mode("io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.读取收包前的 RX-packets 统计")
            rx_before = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_before).is_greater_than_or_equal_to(0)

            self.info("S5.开启scapy并构造带TCP跳变的报文")
            self.Scapy.run_scapy()

            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")

            dst_list = self.Scapy.set_modifier(
                first_value=data["first_value"], value_type="tcp", count=40)
            self.assert_that(len(dst_list)).is_equal_to(40)

            data["tcp_header"]["sport"] = dst_list
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            self.assert_that(tcp_head).contains("TCP")

            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), data["data_value_len"])
            self.assert_that(data_head).contains("*")

            pkt_header = [eth_head, ip_head, tcp_head, data_head]
            self.assert_that(len(pkt_header)).is_equal_to(4)
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S6.开启用户态端口rss散列")
            retcode, _ = self.server_channel.testpmd_port_config(
                "rss", "all", port_id="all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("E1.查询端口0所有队列状态均为 started")
            self._check_queue_state("started", "rxq")
            self._check_queue_state("started", "txq")

            self.info("S7.打流并查看端口统计")
            self.server_channel.testpmd_send_start()
            time.sleep(2)
            self.Nictool.tcpdump(self.ssh_client.port_name, data["linux_pcap_path_name"])
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            self.Nictool.tcpdump_close()

            rx_after = self.server_channel.testpmd_show_port(
                PORT_ID, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_after - rx_before).is_greater_than(0.9 * data["send_num"])
            xstats = self.server_channel.testpmd_show_port("all", "xstats")
            self.assert_that(xstats).contains("rx_q")

            self.info("S8.停止收包后端口 stop")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_port("stop")
            self.assert_that(retcode).is_equal_to(0)

            self.info("E2.端口 stop 后所有队列状态均为 stopped")
            self._check_queue_state("stopped", "rxq")
            self._check_queue_state("stopped", "txq")

            self.info("S9.端口 start 并重新开启转发")
            retcode, _ = self.server_channel.testpmd_port("start")
            self.assert_that(retcode).is_equal_to(0)
            self.server_channel.testpmd_send_start()

            self.info("E3.端口 start 后所有队列状态均为 started")
            self._check_queue_state("started", "rxq")
            self._check_queue_state("started", "txq")

            self.info("S10.读取重新打流前的 rxq 1 统计")
            q1_before = self.server_channel.testpmd_show_port(
                PORT_ID, "xstats", "rx_q1_*packets")
            self.assert_that(q1_before).is_greater_than_or_equal_to(0)

            self.info("S11.重新打流")
            self.server_channel.testpmd_send_start()
            time.sleep(8)
            self.Nictool.tcpdump(self.ssh_client.port_name, data["linux_pcap_path_name"])
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(2)
            self.Nictool.tcpdump_close()
            self.assert_that(
                self.Nictool.tcpdump_count(data["linux_pcap_path_name"])).is_greater_than(0)

            self.info("E4.队列接收统计增加")
            q1_after = self.server_channel.testpmd_show_port(
                PORT_ID, "xstats", "rx_q1_*packets")
            self.assert_that(q1_after - q1_before).is_greater_than(0)

            self.info("S12.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S13.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S14.网卡切内核态")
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
    {"sub_testcase": "DPDK_LLT_DP_QUEUESTART_FUNC_090_0001", "send_num": 1, "send_percentage": 50,
     "RX_PATTERN": "RX-packets",
     "rx_cksum": "--enable-rx-cksum", "TX_PATTERN": "TX-packets",
     "rx_error": "RX-errors", "length": 1518, "port_stats": "stats",
     "eth_header": {"src": "", "dst": "", "type": '0x0800'},
     "ip_header": {"version": "4", "len": 1500 - 14 - 4 - 40, "proto": 6, "chksum": None},
     "tcp_header": {"sport": 0, "dport": 0},
     "vlan_header": {"vlan": 100, 'type': "0x0800"},
     "data_value_len": 1500 - 14 - 20 - 40, "first_value": "0",
     "linux_pcap_path_name": r"/home/pcap/tes_config/DPDK_LLT_DP_QUEUESTART_FUNC_090.pcap",
     "step_mode": "INCREASE", "step_startip": "", "step_value": "10", "step_num": "200"}
]
