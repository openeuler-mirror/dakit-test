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


class TestNicPoolBifurVxlanCs0005(BaseTestCase):
    """
    description: VxLAN场景 外层IPv4 + 内层IPv6tcp大包tx-csum使能校验
    test_case_name: VxLAN场景 外层IPv4 + 内层IPv6tcp大包tx-csum使能校验
    test_case_number: NIC_POOL_BIFUR_VXLAN_CS_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.网卡：sp681网卡
        P2.版本：版本更新至之后
        P3.环境：一台环境A部署dpdk，一台B为内核态
        P4.环境A部署dpdk，配置DPDK卸载csum set ip/udp/tcp/sctp/outer-ip/outer-udp hw 0，
           配置csum parse-tunnel on、set fwd csum、tunnel_tso set 1460 0、port config mtu 0 9600
        P5.环境B配置mtu大小为9600，安装scapy并运行
    steps:
        S1.环境B进行抓包tcpdump -i 网口名 -w xxx.pcap
        S2.scapy下发发包命令，构造外层IPv4+内层IPv6的VXLAN TCP大包报文流
        S3.取包分析，收到的大包有异常标志，cs重新计算之后的小包无异常
    results:
        E1.判断报文长度是否符合预期（切片）
        E2.大包有异常标志0xf，预期结果A
        E3.cs重新计算之后的小包无异常(无0xf标志)，对端抓到报文Checksum显示为正确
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

        self.info("P2.驱动成功加载，网卡为sp681且版本满足要求")
        self.port_mac = self.ssh_client.port_pci_mac
        self.assert_that(self.port_mac).is_not_none()
        self.pf_mac_env = self.ssh_host.pf_pci_mac
        self.assert_that(self.pf_mac_env).is_not_none()

        self.info("P3.环境A部署dpdk，使能队列池化流量分叉功能")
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

    def test_NIC_POOL_BIFUR_VXLAN_CS_0005(self):
        port_id = 0
        for data in observations:
            self.pcap_client_name = data["linux_pcap_path_name"]

            self.info("S1.开启testpmd，获取pf mac地址")
            ret = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(ret[0]).is_equal_to(0)
            pf_mac = self.server_channel.testpmd_show_port(port_id, pattern="MAC address")
            self.assert_that(pf_mac).is_not_empty()

            self.info("S2.设置对端MTU值为{}".format(data["mtu"]))
            ret = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that("No such device" in ret).is_false()

            self.info("S3.testpmd停止收包，所有端口stop，关闭端口混杂")
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_port_run(data["stop_action"], "all")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_promisc(port_id, data["off_action"])
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S4.配置dpdk卸载命令，设置csum模式与vxlan tso(mss)值")
            ret = self.server_channel.testpmd_set_parse_tunnel(port_id)
            self.assert_that(ret[0]).is_equal_to(0)
            for para in data["offload_para"]:
                ret = self.server_channel.testpmd_set_csum_mode(
                    para, data["offload_mode"], port_id)
                self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_tso_set(
                data["mss"], port_id, mode=data["tso_mode"])
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S5.所有端口start，开启verbose，下发fdir规则")
            ret = self.server_channel.testpmd_port_run(data["start_action"], "all")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_verbose(1)
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0, num=data["flow_rule"], flow_type="fdir", queue_num="3")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S6.开启scapy，设置报文外层Eth层参数")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.port_mac
            data["outer_eth_header"]["dst"] = self.pf_mac_env
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            self.assert_that(outer_eth_head).is_not_empty()

            self.info("S7.设置外层IPv4层、UDP层、vxlan层参数")
            data["udp_header"]["sport"] = data["vxlan_sport"]
            data["udp_header"]["dport"] = data["vxlan_dport"]
            data["udp_header"]["len"] = data["length"] - 14 - 20
            outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ip_header"])
            self.assert_that(outer_ipv4_head).is_not_empty()
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).is_not_empty()
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            self.assert_that(vxlan_head).is_not_empty()

            self.info("S8.设置报文内层Eth层、IPv6层、TCP层参数")
            data["inner_eth_header"]["src"] = self.port_mac
            data["inner_eth_header"]["dst"] = self.pf_mac_env
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            self.assert_that(inner_eth_head).is_not_empty()
            inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])
            self.assert_that(inner_ipv6_head).is_not_empty()
            data["tcp_header"]["flags"] = "0x0010"
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            self.assert_that(tcp_head).is_not_empty()

            self.info("S9.设置data参数，构造完整报文流")
            # 14代表eth层长度，20代表ip和tcp层长度，8代表udp层和vxlan层长度
            data_len = data["length"] - 14 - 20 - 8 - 8 - 14 - 40 - 20
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
            self.assert_that(data_head).is_not_empty()
            pkt_header = [outer_eth_head, outer_ipv4_head, udp_head, vxlan_head,
                          inner_eth_head, inner_ipv6_head, tcp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)
            self.assert_that(pkt_header).is_not_empty()

            self.info("S10.发包前清理统计信息，开启发包功能")
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_clear_port(port_id)
            self.assert_that(ret[0]).is_equal_to(0)
            time.sleep(2)
            self.server_channel.testpmd_send_start()
            time.sleep(2)

            self.info("S11.在对端开启tcpdump")
            self.Nictool.tcpdump(self.ssh_client.port_name, self.pcap_client_name)

            self.info("S12.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])
            time.sleep(2)

            self.info("S13.在对端关闭tcpdump并解析报文长度")
            self.Nictool.tcpdump_close()
            len_list = self.Nictool.pcap_parse(
                self.pcap_client_name, "frame.len",
                filter_str="eth.src==%s && udp.port==4789" % pf_mac)
            self.assert_that(len_list).is_not_empty()

            self.info("E1.判断报文长度是否符合预期（切片）")
            retcode, err_list = self.server_channel.message_tso_len_compare(
                len_list, data["compare_len"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("E2.查看内核态抓到的checksum的值")
            checksum_list = self.Nictool.get_checksum(self.pcap_client_name)
            self.assert_that(checksum_list).is_not_empty()
            self.assert_that("incorrect" in checksum_list).is_false()
            self.info("E3.对端抓到报文Checksum显示为正确")
            self.assert_that(checksum_list.count("correct")).is_equal_to(len(len_list))

        self.info("S14.关闭testpmd，关闭scapy")
        self.server_channel.testpmd_quit()
        self.Scapy.exit_scapy()

        for data in observations:
            self.info("S15.恢复对端MTU值")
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
    {"test_sub_case": "NIC_POOL_BIFUR_VXLAN_CS_0005_0001", "send_num": 1, "send_percentage": 0.12,
     "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats",
     "length": 9000, "mtu": 9600, "mss": 1460, "default_mtu": 1500,
     "pattern": "TX-errors", "rx_packets": "RX-packets",
     "off_action": "off", "stop_action": "stop", "tso_mode": "tunnel_tso",
     "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
     "stream_name": "vxlan_ipv6_ipv4_tcp", "compare_len": 1460 + 124,
     "hash_type_list": ["all"],
     "flow_rule": "ipv4 src is  / udp / vxlan ",
     "vxlan_sport": 1024, "vxlan_dport": 4789,
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"version": "4", 'src': '', "dst": "",
                         "proto": 17, "chksum": 'None', "len": 9000 - 14},
     "udp_header": {"sport": 1024, "dport": 4789, "len": 9000 - 14 - 20, "chksum": 'None'},
     "inner_eth_header": {"src": "", "dst": "", "type": "0x86DD"},
     "inner_ipv6_header": {"version": "6", "nh": "6",
                           "plen": 9000 - 14 - 20 - 8 - 8 - 14, "chksum": 'None'},
     "tcp_header": {"flags": "0x0010", "chksum": 'None'},
     "vxlan_header": {},
     "peer_mac": "",
     "linux_pcap_path_name": r"/home/autotest/pcap/dpu_nic_dpdk_vxlan_cs_0001.pcap",
     "tso_option": ["ON"],
     "offload_para": ["ip", "udp", "tcp", "sctp", "outer-udp", "outer-ip"]
     },
]
