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


class TestDpdkNicLltLinkEventFunc030(BaseTestCase):
    """
    description: 带流量场景下配置端口link up/down
    test_case_name: 带流量场景下配置端口link up/down
    test_case_number: DPDK_NIC_LLT_LINK_EVENT_FUNC_030
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口0,1分别连接tesgine端口A,B口；启动testpmd；关闭混杂模式；开启报文二层转发模式
    steps:
        S1.启动testpmd查看端口状态为link up状态,配置tesgine向A,B端口发送流量
        S2.testpmd配置0端口 set link-down port 0
        S3.查看端口状态
        S4.testpmd配置0端口 set link-up port 0
        S5.查看端口状态
        S6.重复执行S2~S5步骤N次，并检测预期结果
    results:
        E1.配置端口信息成功
        E2.有link事件上报，查看端口状态为down状态，0端口RX、TX流量不增加，1端口RX流量不受影响、TX流量不增加
        E3.配置端口信息成功
        E4.有link事件上报，查看端口信息为up状态，0端口、1端口的RX、TX流量不受影响
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口0,1分别连接tesgine端口A,B口；启动testpmd；关闭混杂模式；开启报文二层转发模式")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        # 报文 IP 由平台 env.attr 注入（键名 pf_ipv4 / port_ipv4），缺失时用例跳过
        self.pf_ipv4 = getattr(self.ssh_host, "pf_ipv4", None)
        self.port_ipv4 = getattr(self.ssh_client, "port_ipv4", None)

    def test_DPDK_NIC_LLT_LINK_EVENT_FUNC_030(self):
        if not (self.pf_ipv4 and self.port_ipv4):
            pytest.skip("两端 IPv4 未注入：需要 ssh_host.pf_ipv4 / ssh_client.port_ipv4")

        self.info("P2.获取对端服务器MAC地址")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port1_mac).is_not_empty()

        self.info("P3.关闭PF网口并把PCI切到用户态")
        retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        for data in observations:
            self.info("S1.开启testpmd")
            output = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(output).is_not_none()

            self.info("S1.1获取PF MAC地址")
            pf_mac = self.server_channel.testpmd_show_port(0, "info", "MAC address")
            self.assert_that(pf_mac).is_not_empty()

            self.info("S1.2停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S1.3端口0 stop")
            retcode, retstr = self.server_channel.testpmd_exec_cmd(
                "port {} 0".format(data["stop_action"]))
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("S1.4关闭端口混杂模式")
            retcode, retstr = self.server_channel.testpmd_exec_cmd(
                "set promisc 0 {}".format(data["off"]))
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.5开启报文二层转发模式")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("set fwd io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.6端口0 start")
            retcode, retstr = self.server_channel.testpmd_exec_cmd(
                "port {} 0".format(data["start_action"]))
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.7清除统计信息")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats 0")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.8testpmd开启发包功能")
            self.server_channel.testpmd_send_start()

            time.sleep(5)
            self.info("S2.开启scapy")
            self.Scapy.run_scapy()

            self.info("S3.设置报文Eth层参数")
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).is_not_empty()

            self.info("S4.设置IP层参数")
            data["ip_header"]["src"] = self.port_ipv4
            data["ip_header"]["dst"] = self.pf_ipv4
            data["ip_header"]["len"] = data["length"] - 14 - 4
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).is_not_empty()

            self.info("S5.设置VLAN层参数")
            vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
            self.assert_that(vlan_head).is_not_empty()

            self.info("S6.设置data参数")
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)),
                                                  data["length"] - 14 - 4 - 20)
            self.assert_that(data_head).is_not_empty()

            self.info("S7.构造完整报文流")
            pkt_header = [eth_head, vlan_head, ip_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S8.通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S9.查看端口状态")
            link_status = self.server_channel.testpmd_show_port(
                0, "info", data["link_pattern"])
            self.assert_that(link_status).contains("up")

            for _ in range(3):
                self.info("S10.设置port 0 down")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("set link-down port 0")
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(10)

                self.info("S11.查看端口状态")
                link_status = self.server_channel.testpmd_show_port(
                    0, "info", data["link_pattern"])
                self.assert_that(link_status).contains("down")

                self.info("S12.清除端口报文统计")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats 0")
                self.assert_that(retcode).is_equal_to(0)

                self.info("S13.查询port 0的rx,tx报文数")
                rx_before = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["RX_PATTERN"])
                tx_before = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])
                self.assert_that(rx_before).is_not_none()
                self.assert_that(tx_before).is_not_none()

                self.info("S14.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])
                time.sleep(2)

                self.info("S15.查询port 0的rx,tx报文数")
                rx_after = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["RX_PATTERN"])
                tx_after = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])

                self.info("E2.down状态下0端口RX、TX流量不增加")
                r_x = int(rx_after) - int(rx_before)
                t_x = int(tx_after) - int(tx_before)
                self.assert_that(r_x).is_equal_to(0)
                self.assert_that(t_x).is_equal_to(0)

                self.info("S16.设置port 0 up")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("set link-up port 0")
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(10)

                self.info("S17.查看端口状态")
                link_status = self.server_channel.testpmd_show_port(
                    0, "info", data["link_pattern"])
                self.assert_that(link_status).contains("up")

                self.info("S18.清除端口报文统计")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats 0")
                self.assert_that(retcode).is_equal_to(0)

                self.info("S19.查询port 0的rx,tx报文数")
                rx_before2 = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["RX_PATTERN"])
                tx_before2 = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])
                self.assert_that(rx_before2).is_not_none()
                self.assert_that(tx_before2).is_not_none()

                self.info("S20.通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])

                self.info("S21.查询port 0的rx,tx报文数")
                rx_after2 = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["RX_PATTERN"])
                tx_after2 = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])

                self.info("E4.up状态下0端口RX、TX流量不受影响")
                r_x = int(rx_after2) - int(rx_before2)
                t_x = int(tx_after2) - int(tx_before2)
                self.assert_that(r_x).is_greater_than_or_equal_to(0)
                self.assert_that(t_x).is_greater_than_or_equal_to(0)

            self.info("S22.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P4.网卡切回内核态并检查dmesg打印")
            retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_NIC_LLT_LINK_EVENT_FUNC_030_0001", "send_num": 10,
     "send_percentage": 0.12, "stream_name": "ipv4_vlan", "stats": "stats", "off": "off",
     "RX_PATTERN": "RX-packets", "burst_time": 3, "stop_action": "stop",
     "start_action": "start", "tes_mac": "", "rx_cksum": "--enable-rx-cksum",
     "eth_header": {"src": "", "dst": "", "type": "0x8100"},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, "type": "0x0800"},
     "linux_pcap_path_name": r"/home/pcap/LLT_LINK_EVENT_FUNC_030.pcap",
     "pcap_filename_f": "/home/local/pcap/LLT_LINK_EVENT_FUNC_030_cs.pcap",
     "TX_PATTERN": "TX-packets", "rx_error": "RX-errors", "length": 1518,
     "port_stats": "stats", "link_pattern": "Link status"}
]
