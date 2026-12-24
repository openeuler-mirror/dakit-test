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


class TestDpdkLltPfRxcsumVxlan010(BaseTestCase):
    """
    description: 网卡正确校验解析内层为IPv4 TCP/UDP vxlan报文Ckecksum卸载验证（PF）
    test_case_name: ipv4 udp vxlan ipv4 tcp/udp 内层L4csum卸载验证
    test_case_number: DPDK_LLT_PF_RXCSUM_VXLAN_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，两端建立vxlan设备，网络通信正常
        P3.安装iperf或其他发包工具
    steps:
        S1.被测网口对接tesgine，本端关闭LRO，开启testpmd并打开rx-cksum卸载
        S2.构造外层IPv4、内层IPv4+TCP IP层checksum正确/错误的vxlan报文并发送
        S3.构造外层IPv4、内层IPv4+TCP TCP层checksum正确/错误的vxlan报文并发送
        S4.构造外层IPv6、内层IPv4+TCP IP层checksum正确/错误的vxlan报文并发送
        S5.构造外层IPv6、内层IPv4+TCP TCP层checksum正确/错误的vxlan报文并发送
        S6.分别统计接收报文数、错包数与ipsu校验错误计数
    results:
        E1.配置正确
        E2.正确报文被全部接收且无错包、无校验错误计数
        E3.错误报文被全部接收，错包数与校验错误计数与发送数一致
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡初始化")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.网卡切内核态后再切用户态")
        self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.info("P3.pci切用户态")
        ret = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(ret[0]).is_equal_to(0)

    def test_DPDK_LLT_PF_RXCSUM_VXLAN_010(self):
        for data in observations:
            self.info("S1.开启testpmd并打开rx-cksum卸载")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num,
                                                  parameter=" --enable-rx-cksum")
            self.assert_that(ret).is_not_none()

            self.info("S1.1获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(0, "info", "MAC address")
            self.assert_that(pf_mac).is_not_none()

            self.info("S1.2关闭混杂模式")
            ret = self.server_channel.testpmd_exec_cmd("set promisc all off")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S1.3设置csum转发模式并开始收包")
            ret = self.server_channel.testpmd_exec_cmd("set fwd csum")
            self.assert_that(ret[0]).is_equal_to(0)
            self.server_channel.testpmd_send_start()
            time.sleep(2)

            self.info("S1.4查询设备的ipsu统计")
            cs_before = self.server_channel.dpdk_nic_get_hinicadm_counter(
                dev=self.ssh_host.pf_hinic, counter_type=2, pattern=data["pattern"])
            if cs_before < 0:
                cs_before = 0

            self.info("S1.5查询port 0 的rx报文数")
            rx_before = self.server_channel.testpmd_show_port(0, data["port_xstats"], data["RX_PATTERN"])
            err_before = self.server_channel.testpmd_show_port(0, data["port_xstats"], data["rx_error"])

            self.info("S2.开启scapy")
            self.Scapy.run_scapy()

            self.info("S2.1设置报文外层Eth层参数")
            data["outer_eth_header"]["src"] = self.client_channel.get_mac(self.ssh_client.port_name)
            data["outer_eth_header"]["dst"] = pf_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])

            self.info("S2.2设置外层IP层参数")
            outer_ip_head = self.Scapy.set_ip_header(data["outer_ip_header"])

            self.info("S2.3设置外层UDP层参数")
            data["outer_udp_header"]["sport"] = data["vxlan_sport"]
            data["outer_udp_header"]["dport"] = data["vxlan_dport"]
            data["outer_udp_header"]["chksum"] = 0
            data["outer_udp_header"]["len"] = data["length"] - 14 - 20
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])

            self.info("S2.4设置vxlan层参数")
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])

            self.info("S2.5设置报文内层Eth层参数")
            data["inner_eth_header"]["src"] = self.client_channel.get_mac(self.ssh_client.port_name)
            data["inner_eth_header"]["dst"] = pf_mac
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])

            self.info("S2.6设置内层IP层参数")
            inner_ip_head = self.Scapy.set_ip_header(data["inner_ip_header"])

            self.info("S2.7设置内层TCP/UDP层参数")
            if data["inner_type"] == "tcp":
                data["tcp_header"]["flags"] = "0x0010"
                tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            else:
                udp_head = self.Scapy.set_udp_header(data["udp_header"])

            self.info("S2.8设置data参数")
            # 14代表eth层长度，20代表ip和tcp层长度，8代表udp层和vxlan层长度
            if data["inner_type"] == "tcp":
                data_len = data["length"] - 14 - 20 - 8 - 8 - 14 - 20 - 20
            else:
                data_len = data["length"] - 14 - 20 - 8 - 8 - 14 - 20 - 8
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)

            self.info("S2.9构造完整报文流")
            if data["inner_type"] == "tcp":
                pkt_header = [outer_eth_head, outer_ip_head, outer_udp_head, vxlan_head,
                              inner_eth_head, inner_ip_head, tcp_head, data_head]
            else:
                pkt_header = [outer_eth_head, outer_ip_head, outer_udp_head, vxlan_head,
                              inner_eth_head, inner_ip_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S3.通过scapy发送指定数量的正确checksum报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(2)

            self.info("S3.1查询设备的ipsu统计")
            cs_after = self.server_channel.dpdk_nic_get_hinicadm_counter(
                dev=self.ssh_host.pf_hinic, counter_type=2, pattern=data["pattern"])
            if cs_after < 0:
                cs_after = 0
            time.sleep(2)

            self.info("S3.2查询port 0 的rx报文数")
            rx_after = self.server_channel.testpmd_show_port(0, data["port_xstats"], data["RX_PATTERN"])
            err_after = self.server_channel.testpmd_show_port(0, data["port_xstats"], data["rx_error"])
            time.sleep(2)

            self.info("S4.查看接收到的正确报文是否与发送报文数一致")
            rx_delta = rx_after - rx_before
            err_delta = err_after - err_before
            cs_delta = cs_after - cs_before
            self.info("E1.正确报文全部接收，无错包与校验错误")
            self.assert_that(rx_delta).is_greater_than_or_equal_to(data["send_num"])
            self.assert_that(err_delta).is_equal_to(0)
            self.assert_that(cs_delta).is_equal_to(0)

            self.info("S5.创建cs错误的报文流")
            if data["inner_type"] == "tcp":
                data["tcp_header"]["flags"] = "0x0010"
                data["tcp_header"]["chksum"] = 1234
                tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
                pkt_header = [outer_eth_head, outer_ip_head, outer_udp_head, vxlan_head,
                              inner_eth_head, inner_ip_head, tcp_head, data_head]
            else:
                data["udp_header"]["chksum"] = 1234
                udp_head = self.Scapy.set_udp_header(data["udp_header"])
                pkt_header = [outer_eth_head, outer_ip_head, outer_udp_head, vxlan_head,
                              inner_eth_head, inner_ip_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S5.1通过scapy发送指定数量的错误checksum报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S5.2查询设备的ipsu统计")
            cs_after1 = self.server_channel.dpdk_nic_get_hinicadm_counter(
                dev=self.ssh_host.pf_hinic, counter_type=2, pattern=data["pattern"])
            if cs_after1 < 0:
                cs_after1 = 0

            self.info("S5.3查询port 0 的rx报文数")
            rx_after1 = self.server_channel.testpmd_show_port(0, data["port_xstats"], data["RX_PATTERN"])
            err_after1 = self.server_channel.testpmd_show_port(0, data["port_xstats"], data["rx_error"])

            self.info("S6.查看接收到的错误报文是否与发送报文数一致")
            rx_delta1 = rx_after1 - rx_after
            err_delta1 = err_after1 - err_after
            cs_delta1 = cs_after1 - cs_after
            self.info("E2.错误报文全部接收，错包数与校验错误计数等于发送数")
            self.assert_that(rx_delta1).is_equal_to(data["send_num"])
            self.assert_that(err_delta1).is_equal_to(data["send_num"])
            self.assert_that(cs_delta1).is_equal_to(data["send_num"])

            self.info("S7.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S8.关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S9.网卡切内核态")
        ret = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S10.判断有无CPB泄露")
        ret = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, "")
        self.assert_that(ret[0]).is_equal_to(0)

        self.info("S11.检查dmesg打印")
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
    {"sub_testcase": "DPDK_LLT_PF_RXCSUM_VXLAN_010_0001", "send_num": 100, "send_percentage": 0.12,
     "RX_PATTERN": "RX-packets",
     "rx_cksum": "--enable-rx-cksum", "port_xstats": "stats", "pattern": "ipsurx_tcp_cs_ilgl_cnt",
     "linux_pcap_path_name1": r"/home/pcap/tes_config/DPDK_LLT_PF_RXCSUM_VXLAN_010_001.pcap",
     "linux_pcap_path_name2": r"/home/pcap/tes_config/DPDK_LLT_PF_RXCSUM_VXLAN_010_001_err.pcap",
     "rx_error": "RX-errors", "stream_name1": "add_l3_stream_cs", "stream_name2": "add_l3_stream_cs_err",
     "vxlan_sport": 1024, "vxlan_dport": 4789, "length": 1514, "inner_type": "tcp",
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1514 - 14},
     "outer_udp_header": {"sport": 1024, "dport": 4789, "len": 1514 - 14 - 20, "chksum": None},
     "inner_eth_header": {"src": "", "dst": ""},
     "inner_ip_header": {"version": "4", "proto": 6, "chksum": None, "len": 1514 - 14 - 20 - 8 - 8 - 14},
     "tcp_header": {"flags": "0x0010", "chksum": None},
     "vxlan_header": {},
     },
    {"sub_testcase": "DPDK_LLT_PF_RXCSUM_VXLAN_010_0002", "send_num": 100, "send_percentage": 0.12,
     "RX_PATTERN": "RX-packets",
     "rx_cksum": "--enable-rx-cksum", "port_xstats": "stats", "pattern": "ipsurx_tunnel_udp_cs_ilgl_cnt",
     "linux_pcap_path_name1": r"/home/pcap/tes_config/DPDK_LLT_PF_RXCSUM_VXLAN_010_001.pcap",
     "linux_pcap_path_name2": r"/home/pcap/tes_config/DPDK_LLT_PF_RXCSUM_VXLAN_010_001_err.pcap",
     "rx_error": "RX-errors", "stream_name1": "add_l3_stream_udp", "stream_name2": "add_l3_stream_udp",
     "vxlan_sport": 1024, "vxlan_dport": 4789, "length": 1514, "inner_type": "udp",
     "outer_eth_header": {"src": "", "dst": ""},
     "outer_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1514 - 14},
     "outer_udp_header": {"sport": 1024, "dport": 4789, "len": 1514 - 14 - 20, "chksum": None},
     "inner_eth_header": {"src": "", "dst": ""},
     "inner_ip_header": {"version": "4", "proto": 17, "chksum": None, "len": 1514 - 14 - 20 - 8 - 8 - 14},
     "udp_header": {"chksum": None},
     "vxlan_header": {},
     }
]
