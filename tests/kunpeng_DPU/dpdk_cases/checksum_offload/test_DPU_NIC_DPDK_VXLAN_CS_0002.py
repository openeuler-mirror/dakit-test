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
import re
import time


class TestDpuNicDpdkVxlanCs0002(BaseTestCase):
    """
    description: VxLAN场景 外层IPv4 + 内层tcp大包tx-csum使能校验
    test_case_name: 外层IPV4,内层TCP报文TSO校验
    test_case_number: DPU_NIC_DPDK_VXLAN_CS_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.网卡为sp681网卡，版本更新至B081之后
        P2.环境A部署dpdk，环境B为内核态
        P3.环境B已安装scapy与tcpdump/tshark，环境A已安装dpdk-testpmd
    steps:
        S1.环境A启动testpmd，配置内层csum卸载（ip/udp/tcp/sctp）与外层csum卸载（outer-ip/outer-udp），并开启隧道解析
        S2.配置csum转发模式、tunnel_tso 1460与port mtu 9600，启动端口与转发
        S3.环境B设置mtu 9600，开启scapy与tcpdump
        S4.构造外层IPv4+内层IPv4的TCP大包（外层L3/L4与内层L3/L4 checksum置为0xf）发送到环境A
        S5.停止抓包，解析报文长度与checksum
    results:
        E1.发送报文正常，大包有异常标志0xf
        E2.cs重新计算之后的小包无异常(无0xf标志)，checksum全部correct
        E3.报文长度符合tso切片预期
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.网卡与版本满足要求，环境A部署dpdk，环境B为内核态")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.获取对端端口MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).contains(":")

        self.info("P3.获取对端与DUT端口的IPv4地址")
        self.peer_ipv4 = self._get_ipv4(self.client_channel, self.ssh_client.port_name)
        self.assert_that(self.peer_ipv4).contains(".")
        self.pf_ipv4 = self._get_ipv4(self.server_channel, self.ssh_host.pf_name)
        self.assert_that(self.pf_ipv4).contains(".")

        self.info("P4.关闭DUT网口，PCI切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        ret = self.server_channel.change_pci_to_igb(
            self.ssh_host.pf_pci_num, bind_type="vfio-pci")
        self.assert_that(ret[0]).is_equal_to(0)

    def _get_ipv4(self, channel, dev):
        ipv4 = ""
        for line in channel.get_ifconfig(dev).splitlines():
            if line.strip().startswith("inet "):
                ipv4 = line.split()[1].replace("addr:", "").split("/")[0]
                break
        return ipv4

    def test_DPU_NIC_DPDK_VXLAN_CS_0002(self):
        for data in observations:
            pcap_name = data["linux_pcap_path_name"]

            self.info("S1.开启testpmd")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret).is_not_none()

            self.info("S1.1获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(0, "info", "MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S2.设置对端MTU值为%d" % data["mtu"])
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that("No such device" in ret).is_false()

            self.info("S3.testpmd停止收包，所有端口stop，关闭端口混杂")
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_port_run(data["stop_action"], "all")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_promisc(0, data["off_action"])
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S4.开启隧道解析，配置内外层csum卸载")
            ret = self.server_channel.testpmd_set_parse_tunnel(0)
            self.assert_that(ret[0]).is_equal_to(0)
            for para in data["offload_para"]:
                ret = self.server_channel.testpmd_set_csum_mode(para, data["offload_mode"], 0)
                self.assert_that(ret[0]).is_equal_to(0)

            self.info("S5.设置csum转发模式")
            ret = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S6.设置vxlan tso(mss)值")
            ret = self.server_channel.testpmd_tso_set(data["mss"], 0, mode=data["tso_mode"])
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S7.所有端口start并设置mtu")
            ret = self.server_channel.testpmd_port_run(data["start_action"], "all")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_mtu(0, value=data["mtu"])
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S8.开启scapy，设置报文外层Eth层参数")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.port1_mac
            data["outer_eth_header"]["dst"] = pf_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            self.assert_that(outer_eth_head).contains("Ether")

            self.info("S8.1设置外层IPv4层参数")
            data["outer_ip_header"]["src"] = self.peer_ipv4
            data["outer_ip_header"]["dst"] = self.pf_ipv4
            outer_ip_head = self.Scapy.set_ip_header(data["outer_ip_header"])
            self.assert_that(outer_ip_head).contains("IP")

            self.info("S8.2设置外层UDP层参数")
            data["udp_header"]["sport"] = data["vxlan_sport"]
            data["udp_header"]["dport"] = data["vxlan_dport"]
            data["udp_header"]["len"] = data["length"] - 14 - 20
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP")

            self.info("S8.3设置vxlan层参数")
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            self.assert_that(vxlan_head).contains("VXLAN")

            self.info("S8.4设置报文内层Eth层参数")
            data["inner_eth_header"]["src"] = self.port1_mac
            data["inner_eth_header"]["dst"] = pf_mac
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            self.assert_that(inner_eth_head).contains("Ether")

            self.info("S8.5设置内层IPv4层参数")
            data["inner_ip_header"]["src"] = self.peer_ipv4
            data["inner_ip_header"]["dst"] = self.pf_ipv4
            inner_ip_head = self.Scapy.set_ip_header(data["inner_ip_header"])
            self.assert_that(inner_ip_head).contains("IP")

            self.info("S8.6设置内层TCP层参数")
            data["tcp_header"]["flags"] = "0x0010"
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            self.assert_that(tcp_head).contains("TCP")

            self.info("S8.7设置data参数并构造完整报文流")
            # 14代表eth层长度，20代表ip和tcp层长度，8代表udp层和vxlan层长度
            data_len = data["length"] - 14 - 20 - 8 - 8 - 14 - 20 - 20
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
            self.assert_that(data_head).contains("*")
            pkt_header = [outer_eth_head, outer_ip_head, udp_head, vxlan_head,
                          inner_eth_head, inner_ip_head, tcp_head, data_head]
            self.assert_that(len(pkt_header)).is_equal_to(8)
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S9.停止收包，清理统计并开启发包功能")
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_clear_port(0)
            self.assert_that(ret[0]).is_equal_to(0)
            time.sleep(2)
            self.server_channel.testpmd_send_start()
            time.sleep(2)

            self.info("S10.在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, pcap_name)

            self.info("S11.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(2)

            self.info("S12.在对端关闭tcpdump并解析报文长度")
            self.Nictool.tcpdump_close()
            len_list = self.Nictool.pcap_parse(
                pcap_name, "frame.len", filter_str="eth.src==%s" % pf_mac)
            self.assert_that(len_list).is_not_empty()

            self.info("E1.判断报文长度是否符合预期（切片）")
            retcode, err_list = self.server_channel.message_tso_len_compare(
                len_list, data["compare_len"])
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(err_list).is_empty()

            self.info("S13.解析抓包报文的内外层checksum")
            checksum_out = self.client_channel.dpdk_send_recv(
                "tshark -r {} -d udp.port==4789,vxlan -V 2>/dev/null | grep -i checksum".format(
                    pcap_name))
            self.assert_that(checksum_out).is_not_none()
            cs_list = [item.lower() for item in re.findall(r"\[(correct|incorrect)\]", checksum_out, re.IGNORECASE)]

            self.info("E2.内外层checksum重新计算后全部正确")
            self.assert_that(len(cs_list)).is_greater_than(0)
            self.assert_that(cs_list.count("incorrect")).is_equal_to(0)
            self.assert_that(cs_list.count("correct")).is_greater_than_or_equal_to(len(len_list))

            self.info("S14.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S15.关闭scapy，恢复对端MTU值")
            self.Scapy.exit_scapy()
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that("No such device" in ret).is_false()

            self.info("S16.网卡切回内核态，检查dmesg打印")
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
    {"test_sub_case": "DPU_NIC_DPDK_VXLAN_CS_0002_0001", "send_num": 1, "send_percentage": 0.12,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats",
     "length": 9000, "mtu": 9600, "mss": 1460, "default_mtu": 1500,
     "pattern": "TX-errors", "rx_packets": "RX-packets",
     "off_action": "off", "stop_action": "stop", "tso_mode": "tunnel_tso",
     "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
     "stream_name": "vxlan_ipv4_ipv4_tcp", "compare_len": 1460 + 104,
     "hash_type_list": ["all"],
     "vxlan_sport": 1024, "vxlan_dport": 4789,
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"version": "4", "proto": 17, "chksum": '0xf', "len": 9000 - 14},
     "udp_header": {"sport": 1024, "dport": 4789, "len": 9000 - 14 - 20, "chksum": '0xf'},
     "inner_eth_header": {"src": "", "dst": ""},
     "inner_ip_header": {"version": "4", "proto": 6, "chksum": '0xf', "len": 9000 - 14 - 20 - 8 - 8 - 14},
     "tcp_header": {"flags": "0x0010", "chksum": '0xf'},
     "vxlan_header": {},
     "peer_mac": "",
     "linux_pcap_path_name": r"/home/autotest/pcap/dpu_nic_dpdk_vxlan_cs_0002.pcap",
     "tso_option": ["ON"],
     "offload_para": ["ip", "udp", "tcp", "sctp", "outer-udp", "outer-ip"]
     },
]
