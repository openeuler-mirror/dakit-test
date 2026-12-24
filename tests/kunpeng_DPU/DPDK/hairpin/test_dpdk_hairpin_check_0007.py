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


class TestDpdkHairpinCheck0007(BaseTestCase):
    """
    description:hairpin模式能配置mtu
    test_case_name: hairpin模式能配置mtu
    test_case_number: dpdk_hairpin_check_0007
    version: 1.0
    author: TestMate
    preconditions:
        P1.固件支持harpin功能，环境已经搭建完毕，dpdk版本为24.11或更高
    steps:
        S1.启动dpdk，纳管两个口启动参数为--rxq=4 --txq=4 -i  --hairpin-mode=0x11（环回模式） --hairpinq=4，有预期结果E1
        S2.下发流规则ipv4 + vxlan / geneve + ipv4 到harpin队列，有预期结果E2
        S3.hinicadm3 table -t -16查询tcam，有预期结果E3
        S4.对端scapy发送匹配流规则的报文，包长大于1500B，有预期结果E4
        S5.配置RX端MTU，再次发包，有预期结果E5
        S6.配置TX端MTU，再次发包，有预期结果E6
        S7.flow flush 0 清除流规则,对端scapy发送匹配流规则的报文，有预期结果E7
        S8.flow flush 0 清除流规则
        S9.对端scapy发送匹配流规则的报文，有预期结果E5
    results:
        E1.启动成功
        E2.下发流规则成功
        E3.回显的tcam值为预期结果
        E4.dpdk未统计到包，对端内核态的端口不能收到转发回来的包
        E5.dpdk未统计到包，对端内核态的端口不能收到转发回来的包
        E6.dpdk未统计到包，对端内核态的端口能收到转发回来的包
        E7.对端dpdk能收到包
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 23
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.固件支持harpin功能，环境已经搭建完毕，dpdk版本为24.11或更高")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.server_channel2 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.server_channel1)
        self.Nictool2 = Nictool(self.server_channel2)

        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf1_name))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf1_pci_num))

    def test_dpdk_hairpin_check_0007(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk，纳管两个口启动参数为--rxq=4 --txq=4 -i  --hairpin-mode=0x00（自转发模式） --hairpinq=4，有预期结果E1")
            ret = self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num, rxq=4,
                                                  txq=4, hairpin_mode=0x11, hairpinq=4)
            self.info("E1.启动成功")
            self.assert_that(ret).contains("testpmd>")
            self.Nictool.channel.dpdk_send_cmd("ifconfig {} mtu 9600".format(self.ssh_client.port_name))
            self.Nictool.channel.dpdk_send_cmd("ifconfig {} mtu 9600".format(self.ssh_client.port1_name))
            self.client_channel.testpmd_start()

            self.info("S2.构造报文")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["outer_eth_header"]["dst"] = self.ssh_client.port1_pci_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            dst_list = self.Scapy.set_modifier(first_value=data["inner_ipv4_header"]["dst"], value_type="ipv4",
                                               count=32)
            data["inner_ipv4_header"]["dst"] = dst_list
            inner_ipv4_head = self.Scapy.set_ip_header(data["inner_ipv4_header"])

            pkt_header = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                          inner_eth_head, inner_ipv4_head]
            self.Scapy.constrct_complete_packet(pkt_header, payload="/('1'*6000)")
            num_before = self.Nictool.ifconfig(self.ssh_client.port1_name)
            for i in range(2):
                if i == 0:
                    self.client_channel.testpmd_clear_states(0, "xstats")
                    self.info("S3.下发流规则ipv4 + vxlan / geneve + ipv4 到harpin队列，有预期结果E2")
                    ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                                      action=data["action"].format(
                                                                          random.randint(4, 7)))
                    self.info("E2.下发流规则成功")
                    self.assert_that(ret).contains("created")
                    self.info("S4.hinicadm3 table -t -16查询tcam，有预期结果E3")
                    tcam_result = self.Nictool_client.hinicadm3_table(dev=self.ssh_host.pf_hinic, inter="-t 16 -x 0")
                    self.assert_that(tcam_result).contains("key_mask:function_id=0x7fff")
                    self.info("E3.回显的tcam值为预期结果")
                    self.info("S5.对端scapy发送匹配流规则的报文，包长大于1500B，有预期结果E4")


                    self.Scapy.send_packets(iface=self.ssh_client.port_name)

                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.assert_that(pkt_num).is_equal_to(0)
                    num_after = self.Nictool.ifconfig(self.ssh_client.port1_name)
                    self.assert_that(num_after - num_before).is_equal_to(0)
                    num_before = num_after
                    self.info("E4.dpdk未统计到包，对端内核态的端口不能收到转发回来的包")

                    self.info("S6.配置RX端MTU，再次发包，有预期结果E5")
                    self.client_channel.testpmd_set_mtu(0, value=9600)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)

                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.assert_that(pkt_num).is_equal_to(0)
                    num_after = self.Nictool.ifconfig(self.ssh_client.port1_name)
                    self.assert_that(num_after - num_before).is_equal_to(0)
                    self.info("E5.dpdk未统计到包，对端内核态的端口不能收到转发回来的包")

                    self.info("S7.配置TX端MTU，再次发包，有预期结果E5")
                    self.client_channel.testpmd_set_mtu(1, value=9600)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.assert_that(pkt_num).is_equal_to(0)
                    num_after = self.Nictool.ifconfig(self.ssh_client.port1_name)
                    self.assert_that(num_after - num_before).is_equal_to(32)
                    self.info("E6.dpdk未统计到包，对端内核态的端口能收到转发回来的包")

                if i == 1:
                    self.info("S8.flow flush 0 清除流规则")
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    self.info("S9.对端scapy发送匹配流规则的报文，有预期结果E5")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)

                    self.info("E7.对端dpdk能收到包")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')

                    self.assert_that(pkt_num).is_equal_to(32)
            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf1_pci_num))
        self.server_channel2.dpdk_channel_close()
        self.server_channel1.dpdk_channel_close()
        self.server_channel.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "queue index {}",
        "message": "eth / ipv4 src mask 0xffffffff src spec 1.2.3.2 dst mask 0xffffffff dst spec 1.2.3.3 / udp / vxlan / eth / ipv4 src mask 0xffffffff src spec 0x1020304 dst mask 0xffffff00 dst spec 0x1020305",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "len": None, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'outer_udp_header': {'len': None, 'dport': 4789, 'chksum': 0},
        'vxlan_header': {},
        'inner_eth_header': {},
        'inner_ipv4_header': {"version": "4", "proto": 17, "len": None, "src": "1.2.3.4", "dst": "1.2.3.5"},
        'inner_udp_header': {"chksum": None, "sport": "21", "dport": "22"},
        'pcap_patch': "/home/dpdk_test/default.pcap"

    }
]
