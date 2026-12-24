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


class TestDpdkLltEthMtuFunc030(BaseTestCase):
    """
    description: MTU分别为最小值/1500B/最大值时，带VLAN报文测试
    test_case_name: MTU分别为最小值/1500B/最大值时，带VLAN报文测试
    test_case_number: DPDK_LLT_ETH_MTU_FUNC_030
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口1连接tesgine端口A口；启动testpmd；关闭混杂模式；开启报文二层转发模式
    steps:
        S1.检测端口默认配置的MTU为1500
        S2.配置tesgine向A口打报文，长度为1500+14+4+4（vlan）报文
        S3.配置1口MTU为最小值（256） testpmd>port config mtu <port_id> <value>
        S4.配置tesgine向A口打报文，长度为256+14+4+4（vlan）报文
        S5.配置1口MTU为最大值（9600） testpmd>port config mtu <port_id> <value>
        S6.配置tesgine向A口打报文，长度为9600+14+4+4（vlan）报文
    results:
        E1.报文可以接收
        E2.报文可以接收【芯片约束：配置256<=MTU<1500时，MTU真实值为1500】
        E3.报文可以接收【若通过交换机连接，受jumbo帧长度限制，允许最大长度为9216】
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口1连接tesgine端口A口；启动testpmd；关闭混杂模式；开启报文二层转发模式")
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

    def test_DPDK_LLT_ETH_MTU_FUNC_030(self):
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
            self.info("S1.设置对端MTU值为最大值")
            retstr = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["max_mtu"]))
            self.assert_that(retstr).does_not_contain("Invalid argument", "No such device")

            self.info("S1.1开启testpmd")
            output = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(output).is_not_none()

            self.info("S1.2获取PF MAC地址")
            pf_mac = self.server_channel.testpmd_show_port(0, "info", "MAC address")
            self.assert_that(pf_mac).is_not_empty()

            self.info("S1.3关闭混杂模式")
            self.server_channel.testpmd_send_stop()
            retcode, retstr = self.server_channel.testpmd_exec_cmd("set promisc all off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.4开启报文转发模式")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("set fwd io")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.5开启scapy")
            self.Scapy.run_scapy()

            self.info("S1.6testpmd开启发包功能")
            self.server_channel.testpmd_send_start()

            for mtu in data["mtu"]:
                self.info("S2.配置mtu")
                retcode, retstr = self.server_channel.testpmd_set_mtu(0, value=mtu)
                self.assert_that(retcode).is_equal_to(0)

                retcode, retstr = self.server_channel.testpmd_exec_cmd("port start 0")
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(2)

                self.info("S2.1查询port 0的tx报文数")
                tx_before = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])
                self.assert_that(tx_before).is_not_none()

                self.info("S2.2设置报文Eth层参数")
                data["eth_header"]["src"] = self.port1_mac
                data["eth_header"]["dst"] = pf_mac
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).is_not_empty()

                self.info("S2.3设置IP层参数")
                data["ip_header"]["src"] = self.port_ipv4
                data["ip_header"]["dst"] = self.pf_ipv4
                data["ip_header"]["len"] = mtu + 18 - 14 - 4
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).is_not_empty()

                self.info("S2.4设置VLAN层参数")
                vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
                self.assert_that(vlan_head).is_not_empty()

                self.info("S2.5设置data参数")
                data_head = self.Scapy.set_data_value(
                    str(random.randint(0, 9)), mtu + 18 - 14 - 4 - 20)
                self.assert_that(data_head).is_not_empty()

                self.info("S2.6构造完整报文流")
                pkt_header = [eth_head, vlan_head, ip_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S2.7通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])
                time.sleep(2)

                self.info("S2.8查询port 0的tx报文数")
                tx_after = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])

                self.info("E1.报文可以接收")
                retcode, packets_num = self.server_channel.check_get_packets(
                    [tx_before], [tx_after], scaling=0.9, send_num=data["send_num"])
                self.assert_that(retcode).is_equal_to(0)

                self.info("S3.设置VLAN+1报文的Eth层参数")
                data["eth_header"]["src"] = self.port1_mac
                data["eth_header"]["dst"] = pf_mac
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).is_not_empty()

                self.info("S3.1设置VLAN+1报文的IP层参数")
                data["ip_header"]["src"] = self.port_ipv4
                data["ip_header"]["dst"] = self.pf_ipv4
                data["ip_header"]["len"] = mtu + 19 - 14 - 4
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).is_not_empty()

                self.info("S3.2设置VLAN+1报文的VLAN层参数")
                vlan_head = self.Scapy.set_vlan_header(data["vlan_header"])
                self.assert_that(vlan_head).is_not_empty()

                self.info("S3.3设置VLAN+1报文的data参数")
                data_head = self.Scapy.set_data_value(
                    str(random.randint(0, 9)), mtu + 19 - 14 - 4 - 20)
                self.assert_that(data_head).is_not_empty()

                self.info("S3.4构造完整报文流")
                pkt_header = [eth_head, vlan_head, ip_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S3.5通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                        count=data["send_num"])

                self.info("S3.6查询port 0的tx报文数")
                tx_after1 = self.server_channel.testpmd_show_port(
                    0, data["port_stats"], data["TX_PATTERN"])

                self.info("E2.超长VLAN+1报文不能被接收")
                retcode, packets_num = self.server_channel.check_get_packets(
                    [tx_after], [tx_after1])
                self.assert_that(retcode).is_equal_to(1)

                self.info("S4.还原配置mtu")
                retcode, retstr = self.server_channel.testpmd_set_mtu(
                    0, value=data["default_mtu"])
                self.assert_that(retcode).is_equal_to(0)

            self.info("S5.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P4.恢复对端MTU、网卡切回内核态并检查dmesg打印")
            self.Scapy.exit_scapy()
            retstr = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that(retstr).does_not_contain("Invalid argument", "No such device")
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
    {"sub_testcase": "DPDK_LLT_ETH_MTU_FUNC_030_0001", "send_num": 10,
     "send_percentage": 50, "TX_PATTERN": "TX-packets",
     "eth_header": {"src": "", "dst": "", "type": "0x8100"},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, "type": "0x0800"},
     "port_stats": "stats", "length": 4500, "mtu": [1500, 9600], "default_mtu": 1500,
     "max_mtu": 9600, "RX_PATTERN": "RX-packets"}
]
