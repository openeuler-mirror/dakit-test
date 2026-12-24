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

# testpmd 被测端口号
PORT_ID = 0
# 带 CRC 的 1518B 报文，scapy 构造时去掉 4B CRC，按 1514B 计算
FRAME_LEN = 1514


class TestDpdkNicLltXstatFunc020(BaseTestCase):
    """
    description: 扩展统计
    test_case_name: 扩展统计
    test_case_number: DPDK_NIC_LLT_XSTAT_FUNC_020
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1,2分别连接tesgine端口A,B口
        P2.本端网口 down，PCI 切用户态
        P3.对端删除IPv4，避免active报文影响；scapy 可用
    steps:
        S1.启动testpmd，停止转发和端口，关闭混杂模式，设置io转发模式后启动端口，有预期结果E1
        S2.清除stats/xstats统计，读取收包/转发基线，有预期结果E2
        S3.构造并发送10个1518B（带CRC）IPv4+VLAN报文，有预期结果E3
        S4.查看端口0收包stats和xstats，有预期结果E4
        S5.查看端口0转发stats和xstats，有预期结果E5
        S6.重新清零，查看stats/xstats，有预期结果E6
    results:
        E1.testpmd启动成功，端口MAC获取成功
        E2.统计清零，rx/tx基线为0
        E3.报文发送成功
        E4.端口0收到10个报文（rx_good_packets/rx_unicast_pkts_vport/mac_rx_good_pkt_num），15140B（rx_good_bytes/rx_unicast_bytes_vport），15180（mac_rx_good_oct_num）
        E5.端口0转发10个报文（tx_good_packets/tx_unicast_pkts_vport/mac_tx_uni_pkt_num/mac_tx_1024_1518_oct_pkt_num），15140B（tx_good_bytes/tx_unicast_bytes_vport）
        E6.端口stats/xstats被清零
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

        self.server_channel.dmesg_check()
        self.info("P2.关闭本端网口，PCI 切用户态")
        self.server_channel.dev_down(self.server_channel.int_info.logic)
        retcode, _ = self.server_channel.change_pci_to_igb(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)

        self.info("P3.删除对端IPv4，获取MAC/IP，开启scapy")
        self.client_channel.dpdk_send_recv("ifconfig {} 0.0.0.0".format(self.client_channel.int_info.logic))
        time.sleep(2)
        self.port1_mac = self.client_channel.int_info.mac
        self.peer_ipv4 = self.client_channel.int_info.ip
        self.pf_ipv4 = self.server_channel.int_info.ip
        self.assert_that(self.port1_mac).contains(":")
        self.assert_that(self.peer_ipv4).contains(".")
        self.Scapy.run_scapy()

    def test_DPDK_NIC_LLT_XSTAT_FUNC_020(self):
        for data in observations:
            self.info("S1.启动testpmd，停止转发和端口，关闭混杂模式，设置io转发模式后启动端口，有预期结果E1")
            ret = self.server_channel.testpmd_run(pci_No1=self.server_channel.int_info.pci, rxq=4, txq=4)
            self.assert_that(ret).is_not_none()

            pf_mac = self.server_channel.testpmd_get_port_mac(PORT_ID)
            self.assert_that(pf_mac).contains(":")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_exec_cmd("port stop {}".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(2)

            retcode, _ = self.server_channel.testpmd_exec_cmd("set promisc {} off".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd io")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_exec_cmd("port start {}".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            self.info("E1.testpmd启动成功，端口MAC获取成功")
            self.assert_that(pf_mac).contains(":")

            self.info("S2.清除stats/xstats统计，读取收包/转发基线，有预期结果E2")
            retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_clear_port_xstats(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)

            rx_pkt_bef = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["rx_pattern"]))
            rx_bytes_bef = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["rx_bytes"]))
            tx_pkt_bef = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["TX_PATTERN"]))
            tx_bytes_bef = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["tx_bytes"]))
            self.info("E2.统计清零，rx/tx基线为0")
            self.assert_that(rx_pkt_bef).is_equal_to(0)
            self.assert_that(rx_bytes_bef).is_equal_to(0)
            self.assert_that(tx_pkt_bef).is_equal_to(0)
            self.assert_that(tx_bytes_bef).is_equal_to(0)

            # xstats 基线必须在打流前读取；MAC 硬件计数不会被 clear port xstats 清零，只做差值
            rx_xstat_bef = {}
            tx_xstat_bef = {}
            for name in data["rx_pattern_list"]:
                rx_xstat_bef[name] = int(self.server_channel.testpmd_show_port_xstats(PORT_ID, name))
            for name in data["tx_pattern_list"]:
                tx_xstat_bef[name] = int(self.server_channel.testpmd_show_port_xstats(PORT_ID, name))

            self.info("S3.构造并发送10个1518B（带CRC）IPv4+VLAN报文，有预期结果E3")
            data["length"] = FRAME_LEN
            data["vlan_ids"] = [data["vlan_header"]["vlan"]]
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            data["ip_header"]["src"] = self.peer_ipv4
            data["ip_header"]["dst"] = self.pf_ipv4
            self.Scapy.scapy_build_packect(data)
            self.server_channel.testpmd_send_start()
            time.sleep(2)
            self.Scapy.send_packets(iface=self.client_channel.int_info.logic, count=data["send_num"])
            time.sleep(2)
            self.info("E3.报文发送成功")

            self.info("S4.查看端口0收包stats和xstats，有预期结果E4")
            rx_pkt_aft = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["rx_pattern"]))
            rx_bytes_aft = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["rx_bytes"]))
            self.assert_that(rx_pkt_aft - rx_pkt_bef).is_equal_to(data["send_num"])
            self.assert_that(rx_bytes_aft - rx_bytes_bef).is_equal_to(data["send_num"] * FRAME_LEN)

            rx_xstat_aft = {}
            for name in data["rx_pattern_list"]:
                rx_xstat_aft[name] = int(self.server_channel.testpmd_show_port_xstats(PORT_ID, name))
            self.info("E4.端口0收到10个报文，15140B（各xstats计数）")
            for name in ("rx_good_packets", "rx_unicast_pkts_vport", "mac_rx_good_pkt_num"):
                self.assert_that(rx_xstat_aft[name] - rx_xstat_bef[name]).is_equal_to(data["send_num"])
            for name in ("rx_good_bytes", "rx_unicast_bytes_vport"):
                self.assert_that(rx_xstat_aft[name] - rx_xstat_bef[name]).is_equal_to(data["send_num"] * FRAME_LEN)
            mac_oct_diff = (rx_xstat_aft.get("mac_rx_good_oct_num", 0)
                            - rx_xstat_bef.get("mac_rx_good_oct_num", 0))
            self.assert_that(mac_oct_diff).is_equal_to(data.get("send_num", 0) * (FRAME_LEN + 4))

            self.info("S5.查看端口0转发stats和xstats，有预期结果E5")
            tx_pkt_aft = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["TX_PATTERN"]))
            tx_bytes_aft = int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["tx_bytes"]))
            self.assert_that(tx_pkt_aft - tx_pkt_bef).is_equal_to(data["send_num"])
            self.assert_that(tx_bytes_aft - tx_bytes_bef).is_equal_to(data["send_num"] * FRAME_LEN)

            tx_xstat_aft = {}
            for name in data["tx_pattern_list"]:
                tx_xstat_aft[name] = int(self.server_channel.testpmd_show_port_xstats(PORT_ID, name))
            self.info("E5.端口0转发10个报文，15140B（各xstats计数）")
            for name in ("tx_good_packets", "tx_unicast_pkts_vport",
                         "mac_tx_uni_pkt_num", "mac_tx_1024_1518_oct_pkt_num"):
                self.assert_that(tx_xstat_aft[name] - tx_xstat_bef[name]).is_equal_to(data["send_num"])
            for name in ("tx_good_bytes", "tx_unicast_bytes_vport"):
                self.assert_that(tx_xstat_aft[name] - tx_xstat_bef[name]).is_equal_to(data["send_num"] * FRAME_LEN)

            self.info("S6.重新清零，查看stats/xstats，有预期结果E6")
            retcode, _ = self.server_channel.testpmd_clear_port(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_clear_port_xstats(PORT_ID)
            self.assert_that(retcode).is_equal_to(0)
            self.info("E6.端口stats/软件xstats被清零（MAC硬件计数不清零）")
            self.assert_that(int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["rx_pattern"]))).is_equal_to(0)
            self.assert_that(int(self.server_channel.testpmd_show_port_stats(PORT_ID, data["TX_PATTERN"]))).is_equal_to(0)
            for name in ("rx_good_packets", "tx_good_packets",
                         "rx_unicast_pkts_vport", "tx_unicast_pkts_vport"):
                self.assert_that(int(self.server_channel.testpmd_show_port_xstats(PORT_ID, name))).is_equal_to(0)

    def teardown_method(self):
        self.info("关闭testpmd")
        self.server_channel.testpmd_quit()
        self.info("关闭scapy")
        self.Scapy.exit_scapy()
        self.info("网卡切回内核态")
        retcode, _ = self.server_channel.change_pci_to_hinic(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)
        self.info("判断有无CPB泄露")
        retcode, _ = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, "dpdk")
        self.assert_that(retcode).is_equal_to(0)
        self.info("检查dmesg打印")
        retcode, _ = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            channel.dpdk_channel_close()


observations = [
    {
        "sub_testcase": "DPDK_NIC_LLT_XSTAT_FUNC_020_0001", "send_num": 10,
        "rx_pattern": "RX-packets", "stats": "stats",
        "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "TX_PATTERN": "TX-packets",
        "eth_header": {"src": "", "dst": "", "type": '0x8100'},
        "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
        "vlan_header": {"vlan": 100, 'type': "0x0800"},
        "length": 1514, "xstats": "xstats",
        "rx_pattern_list": ["rx_good_packets", "rx_good_bytes", "rx_unicast_pkts_vport",
                            "rx_unicast_bytes_vport", "mac_rx_good_pkt_num", "mac_rx_good_oct_num"],
        "tx_pattern_list": ["tx_good_packets", "tx_good_bytes", "tx_unicast_pkts_vport",
                            "tx_unicast_bytes_vport", "mac_tx_uni_pkt_num", "mac_tx_1024_1518_oct_pkt_num"]
    }
]
