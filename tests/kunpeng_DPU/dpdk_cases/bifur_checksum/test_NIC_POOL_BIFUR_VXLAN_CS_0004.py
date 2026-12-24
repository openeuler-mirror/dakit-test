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


class TestNicPoolBifurVxlanCs0004(BaseTestCase):
    """
    description: 外层IPV4/IPV6，内层IPV4/IPV6分片的TCP/UDP/icmp报文tx-csum使能校验
    test_case_name: 外层IPV4/IPV6，内层IPV4/IPV6分片的TCP/UDP/icmp报文tx-csum使能校验
    test_case_number: NIC_POOL_BIFUR_VXLAN_CS_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动用户态DPDK和scapy发包工具
        P2.DPDK使能内外层checksum：set fwd csum、csum set ip/udp/tcp/outer-ip/outer-udp hw 0、
           csum parse-tunnel on 0
    steps:
        S1.使用scapy报文，覆盖外层IPV4/IPV6，内层IPV4/IPV6分片的TCP/UDP/icmp报文，
           内外层L3 L4 checksum错误，发送到dpdk纳管的设备mac
        S2.在发送端使用tcpdump抓包dpdk返回的报文，查看内外层checksum是否计算正确
        S3.关闭checksum使能，重复步骤S1-S2
    results:
        E1.发送报文正常
        E2.返回的报文，外层checksum值计算正确
        E3.返回的报文，内层checksum值计算正确
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡进行初始化")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.驱动成功加载，获取两端MAC地址")
        self.port_mac = self.ssh_client.port_pci_mac
        self.assert_that(self.port_mac).is_not_none()
        self.pf_mac_env = self.ssh_host.pf_pci_mac
        self.assert_that(self.pf_mac_env).is_not_none()

        self.info("P3.up对端网口，使能队列池化流量分叉功能")
        ret = self.client_channel.dpdk_send_recv(
            "ifconfig {} up".format(self.ssh_client.port_name))
        self.assert_that("No such device" in ret).is_false()
        ret = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that("No such device" in ret).is_false()
        ret = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, queue_num=0)
        self.assert_that(ret).is_not_empty()
        ret = self.server_channel.dev_up(self.ssh_host.pf_name)
        self.assert_that("No such device" in ret).is_false()
        ret = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.assert_that(ret[0]).is_equal_to(0)
        ret = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that("No such device" in ret).is_false()
        ret = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, queue_num=32)
        self.assert_that(ret).is_not_empty()
        ret = self.server_channel.dev_up(self.ssh_host.pf_name)
        self.assert_that("No such device" in ret).is_false()
        ret = self.server_channel.dpdk_send_recv(
            "ifconfig {} mtu 9600".format(self.ssh_host.pf_name))
        self.assert_that("No such device" in ret).is_false()

        self.info("P4.对端删除ip，避免active报文影响")
        ret = self.client_channel.dpdk_send_recv(
            "ip -4 addr flush dev {}".format(self.ssh_client.port_name))
        self.assert_that(ret).is_not_none()

        self.info("P5.被测网卡切用户态驱动")
        ret = self.server_channel.change_pci_to_igb(
            self.ssh_host.pf_pci_num, bind_type="vfio-pci")
        self.assert_that(ret[0]).is_equal_to(0)

    def check_packet_and_queue(self, rx_before, packet_number):
        self.info("S7.检查上送到用户态的报文数量")
        rx_after = self.server_channel.testpmd_show_port(
            0, "stats", "RX-packets")
        self.assert_that(rx_after - rx_before).is_equal_to(packet_number)

    def test_NIC_POOL_BIFUR_VXLAN_CS_0004(self):
        port_id = 0
        for data in observations:
            self.info("S1.开启scapy与testpmd，关闭混杂模式")
            self.Scapy.run_scapy()
            ret = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S2.开启用户态端口rss散列")
            ret = self.server_channel.testpmd_port_config(
                port_id="all", option="rss", value="all")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S3.开启dpdk checksum卸载")
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_port_run("stop", "all")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(ret[0]).is_equal_to(0)
            for csum_type in ("ip", "udp", "tcp", "outer-ip", "outer-udp"):
                ret = self.server_channel.testpmd_set_csum_mode(csum_type, "hw", port_id)
                self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_parse_tunnel(port_id)
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_port_run("start", "all")
            self.assert_that(ret[0]).is_equal_to(0)
            self.server_channel.testpmd_send_start()

            self.info("S4.testpmd向port0下发IPv4/IPv6 fdir规则")
            ret = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0, num="ipv4 src is  / udp / vxlan ",
                flow_type="fdir", queue_num="3")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0, num="ipv6 src is 3333::2222 / udp / vxlan ",
                flow_type="fdir", queue_num="3")
            self.assert_that(ret[0]).is_equal_to(0)
            time.sleep(10)

            for i in range(1, 5):
                self.info("S5.testpmd读取端口发送前的rx数量")
                rx_before = self.server_channel.testpmd_show_port(
                    0, "stats", "RX-packets")
                self.assert_that(rx_before).is_greater_than_or_equal_to(0)

                self.info("S5.1发包前查看checksum统计计数")
                cnt_before = self.Nictool_server.hinicadm3_counter_ipsurx_cs(
                    self.ssh_host.pf_hinic)
                self.assert_that(cnt_before).is_greater_than_or_equal_to(0)

                self.info("S5.2读取发送端发包前rx数量统计")
                total_rx_before = self.Nictool.ifconfig(self.ssh_client.port_name)
                self.assert_that(total_rx_before).is_greater_than_or_equal_to(0)

                self.info("S6.在对端开启tcpdump")
                tcpdump_name = data["tcpdump_server_name_{}".format(i)]
                self.Nictool.tcpdump(self.ssh_client.port_name, tcpdump_name)

                self.info("S6.1 scapy构造并发送报文")
                scapy_cmd = data["scapy_cmd_{}".format(i)]
                scapy_cmd = scapy_cmd.format(dst_mac=self.pf_mac_env,
                                             iface=self.ssh_client.port_name,
                                             count=data["send_num"])
                ret = self.Scapy.send_cmd(scapy_cmd, wait_rsp_timeout=60)
                self.assert_that(ret[0]).is_equal_to(0)
                time.sleep(3)

                self.info("S6.2在对端关闭tcpdump")
                self.Nictool.tcpdump_close()

                self.check_packet_and_queue(rx_before, data["send_num"])

                self.info("S8.读取发送端发包后rx数量统计并检查收发包个数一致")
                total_rx_after = self.Nictool.ifconfig(self.ssh_client.port_name)
                self.assert_that(total_rx_after - total_rx_before).is_equal_to(
                    data["send_num"])

                self.info("S9.检查checksum统计值")
                cnt_after = self.Nictool_server.hinicadm3_counter_ipsurx_cs(
                    self.ssh_host.pf_hinic)
                self.assert_that(cnt_after).is_equal_to(cnt_before)

                self.info("E1.查看对端抓到checksum值")
                checksum_list = self.Nictool.get_checksum(tcpdump_name)
                self.assert_that(checksum_list).is_not_empty()
                self.assert_that("incorrect" in checksum_list).is_false()
                self.assert_that(checksum_list.count("correct")).is_greater_than(0)

            self.info("S10.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

        self.info("S11.关闭testpmd与scapy")
        self.server_channel.testpmd_quit()
        self.Scapy.exit_scapy()

        self.info("S12.判断有无CPB泄露")
        ret = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S13.检查dmesg打印")
        ret = self.server_channel.dmesg_check()
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S14.网卡切回内核态")
        ret = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(ret[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "NIC_POOL_BIFUR_VXLAN_CS_0004_0001", "send_num": 1,
     "tcpdump_server_name_1": "/home/autotest/pcap/NIC_POOL_BIFUR_VXLAN_CS_0004_1.pcap",
     "tcpdump_server_name_2": "/home/autotest/pcap/NIC_POOL_BIFUR_VXLAN_CS_0004_2.pcap",
     "tcpdump_server_name_3": "/home/autotest/pcap/NIC_POOL_BIFUR_VXLAN_CS_0004_3.pcap",
     "tcpdump_server_name_4": "/home/autotest/pcap/NIC_POOL_BIFUR_VXLAN_CS_0004_4.pcap",
     "scapy_cmd_1": """pkt = Ether(dst="{dst_mac}") / IP(src="", dst="",options=IPOption_Timestamp()) / UDP(sport=6666, dport=4789) / VXLAN(flags=0x8) / Ether(dst="", src="")/  IP(src="", dst="",options=IPOption_Timestamp(), flags=0x1) / TCP(sport=6666, dport=30000) / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_2": """pkt = Ether(dst="{dst_mac}") / IP(src="", dst="",options=IPOption_Timestamp()) / UDP(sport=6666, dport=4789) / VXLAN(flags=0x8) / Ether(dst="", src="")/  IPv6(version=6, src="2222::2222", dst="2222::2223") / UDP(sport=6666, dport=30000) / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_3": """pkt = Ether(dst="{dst_mac}") / IPv6(version=6, src="3333::2222", dst="3333::2223") / UDP(sport=6666, dport=4789) / VXLAN(flags=0x8) / Ether(dst="", src="")/  IP(src="", dst="",options=IPOption_Timestamp()) / ICMP() / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_4": """pkt = Ether(dst="{dst_mac}") / IPv6(version=6, src="3333::2222", dst="3333::2223") / UDP(sport=6666, dport=4789) / VXLAN(flags=0x8) / Ether(dst="", src="")/  IPv6(version=6, src="2222::2222", dst="2222::2223") / TCP(sport=6666, dport=30000) / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     }
]
