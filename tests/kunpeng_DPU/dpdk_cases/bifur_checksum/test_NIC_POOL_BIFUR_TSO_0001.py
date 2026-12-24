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
import time


class TestNicPoolBifurTso0001(BaseTestCase):
    """
    description: VxLAN场景 IPv4 + TCP4
    test_case_name: VxLAN场景 IPv4 + TCP4
    test_case_number: NIC_POOL_BIFUR_TSO_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，两端建立vxlan设备，网络通信正常
        P3.安装iperf或其他发包工具
    steps:
        S1.检查option是否为ON
        S2.所有端口start，设置参数发送特定报文
        S3.解析报文长度
    results:
        E1.option为ON时，接收到报文，并判断报文长度是否符合预期（切片）
        E2.option不为ON时，接收到报文，判断报文长度是否符合预期（不切片）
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

        self.info("P2.驱动成功加载，两端建立vxlan设备，网络通信正常")
        self.port_mac = self.ssh_client.port_pci_mac
        self.assert_that(self.port_mac).is_not_none()
        self.pf_mac_env = self.ssh_host.pf_pci_mac
        self.assert_that(self.pf_mac_env).is_not_none()

        self.info("P3.安装发包工具，使能队列池化流量分叉功能")
        ret = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that("No such device" in ret).is_false()
        ret = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, queue_num=0)
        self.assert_that(ret).is_not_empty()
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

    def test_NIC_POOL_BIFUR_TSO_0001(self):
        port_id = 0
        for data in observations:
            self.pcap_client_name = data["linux_pcap_path_name"]

            self.info("S1.开启testpmd，检查option是否为ON")
            ret = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(ret[0]).is_equal_to(0)
            pf_mac = self.server_channel.testpmd_show_port(port_id, pattern="MAC address")
            self.assert_that(pf_mac).is_not_empty()

            self.info("S2.设置对端MTU值为{}".format(data["mtu"]))
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that("No such device" in ret).is_false()

            for option in data["tso_option"]:
                self.info("S3.testpmd停止收包，所有端口stop，关闭端口混杂")
                self.server_channel.testpmd_send_stop()
                ret = self.server_channel.testpmd_port_run(data["stop_action"], "all")
                self.assert_that(ret[0]).is_equal_to(0)
                ret = self.server_channel.testpmd_set_promisc(port_id, data["off_action"])
                self.assert_that(ret[0]).is_equal_to(0)

                self.info("S4.设置csum outer-ip模式为hw，开启隧道解析与csum转发")
                ret = self.server_channel.testpmd_set_csum_mode(
                    data["offload_option"], data["offload_mode"], port_id)
                self.assert_that(ret[0]).is_equal_to(0)
                ret = self.server_channel.testpmd_set_parse_tunnel(port_id)
                self.assert_that(ret[0]).is_equal_to(0)
                ret = self.server_channel.testpmd_set_mode("csum")
                self.assert_that(ret[0]).is_equal_to(0)

                if option == "ON":
                    self.info("S5.option为ON时设置vxlan tso(mss)值")
                    ret = self.server_channel.testpmd_tso_set(
                        data["mss"], port_id, mode=data["tso_mode"])
                    self.assert_that(ret[0]).is_equal_to(0)

                self.info("S6.开启scatter，所有端口start，下发fdir规则")
                ret = self.server_channel.testpmd_port_config(
                    port_id=port_id, option="rx_offload scatter", value="on")
                self.assert_that(ret[0]).is_equal_to(0)
                ret = self.server_channel.testpmd_port_run(data["start_action"], "all")
                self.assert_that(ret[0]).is_equal_to(0)
                ret = self.server_channel.flow_create_rss_message_type_rules(
                    port_id=0, num=data["flow_rule"], flow_type="fdir", queue_num="3")
                self.assert_that(ret[0]).is_equal_to(0)

                self.info("S7.开启scapy，设置报文外层Eth层参数")
                self.Scapy.run_scapy()
                data["outer_eth_header"]["src"] = self.port_mac
                data["outer_eth_header"]["dst"] = self.pf_mac_env
                outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
                self.assert_that(outer_eth_head).is_not_empty()

                self.info("S8.设置外层IP层、UDP层、vxlan层参数")
                data["udp_header"]["sport"] = data["vxlan_sport"]
                data["udp_header"]["dport"] = data["vxlan_dport"]
                data["udp_header"]["len"] = data["length"] - 14 - 20
                outer_ip_head = self.Scapy.set_ip_header(data["outer_ip_header"])
                self.assert_that(outer_ip_head).is_not_empty()
                udp_head = self.Scapy.set_udp_header(data["udp_header"])
                self.assert_that(udp_head).is_not_empty()
                vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
                self.assert_that(vxlan_head).is_not_empty()

                self.info("S9.设置报文内层Eth层、IP层、TCP层参数")
                data["inner_eth_header"]["src"] = self.port_mac
                data["inner_eth_header"]["dst"] = self.pf_mac_env
                inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
                self.assert_that(inner_eth_head).is_not_empty()
                inner_ip_head = self.Scapy.set_ip_header(data["inner_ip_header"])
                self.assert_that(inner_ip_head).is_not_empty()
                data["tcp_header"]["flags"] = "0x0010"
                tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
                self.assert_that(tcp_head).is_not_empty()

                self.info("S10.设置data参数，构造完整报文流")
                # 14代表eth层长度，20代表ip和tcp层长度，8代表udp层和vxlan层长度
                data_len = data["length"] - 14 - 20 - 8 - 8 - 14 - 20 - 20
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).is_not_empty()
                pkt_header = [outer_eth_head, outer_ip_head, udp_head, vxlan_head,
                              inner_eth_head, inner_ip_head, tcp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)
                self.assert_that(pkt_header).is_not_empty()

                self.info("S11.在对端开启tcpdump")
                self.Nictool.tcpdump(self.ssh_client.port_name, self.pcap_client_name)

                self.info("S12.发包前清理统计信息，开启发包功能")
                self.server_channel.testpmd_send_stop()
                ret = self.server_channel.testpmd_clear_port(port_id)
                self.assert_that(ret[0]).is_equal_to(0)
                time.sleep(2)
                self.server_channel.testpmd_send_start()
                time.sleep(3)

                self.info("S13.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])
                time.sleep(2)

                self.info("E1.读取发送后的rx packets数量统计")
                rx_packet_num = self.server_channel.testpmd_show_port(
                    port_id, data["port_stats"], data["rx_packets"])
                self.assert_that(rx_packet_num).is_equal_to(data["send_num"])

                self.info("S14.在对端关闭tcpdump并解析报文长度")
                self.Nictool.tcpdump_close()
                len_list = self.Nictool.pcap_parse(
                    self.pcap_client_name, "frame.len",
                    filter_str="eth.src==%s" % pf_mac)
                self.assert_that(len_list).is_not_empty()

                retcode, err_list = self.server_channel.message_tso_len_compare(
                    len_list, data["compare_len"])
                if option == "ON":
                    self.info("E2.option为ON时判断报文长度是否符合预期（切片）")
                    self.assert_that(retcode).is_equal_to(0)
                else:
                    self.info("E3.option不为ON时判断报文长度是否符合预期（不切片）")
                    self.assert_that(retcode).is_not_equal_to(0)

            self.info("S15.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S16.关闭scapy，恢复对端MTU值")
            self.Scapy.exit_scapy()
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that("No such device" in ret).is_false()

            self.info("S17.网卡切回内核态，检查dmesg打印")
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
    {"test_sub_case": "NIC_POOL_BIFUR_TSO_0001_0001", "send_num": 1, "send_percentage": 0.12,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats",
     "length": 9000, "mtu": 9600, "mss": 1460, "default_mtu": 1500,
     "pattern": "TX-errors", "rx_packets": "RX-packets",
     "off_action": "off", "stop_action": "stop", "tso_mode": "tunnel_tso",
     "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
     "stream_name": "vxlan_ipv4_ipv4_tcp", "compare_len": 1460 + 104,
     "hash_type_list": ["all"],
     "flow_rule": "ipv4 src is  / udp / vxlan ",
     "vxlan_sport": 1024, "vxlan_dport": 4789,
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"version": "4", 'src': '', "dst": "",
                         "proto": 17, "chksum": None, "len": 9000 - 14},
     "udp_header": {"sport": 1024, "dport": 4789, "len": 9000 - 14 - 20, "chksum": None},
     "inner_eth_header": {"src": "", "dst": ""},
     "inner_ip_header": {"version": "4", "src": "", "dst": "",
                         "proto": 6, "chksum": None, "len": 9000 - 14 - 20 - 8 - 8 - 14},
     "tcp_header": {"flags": "0x0010"},
     "vxlan_header": {},
     "linux_pcap_path_name": r"/home/autotest/pcap/DPDK_LLT_PF_TSO_VXLAN_010_tcp.pcap",
     "tso_option": ["OFF", "ON"]
     },
]
