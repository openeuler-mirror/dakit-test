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


class TestDpdkHairpinFwd0008(BaseTestCase):
    """
    description:自定义的hairpin ipv6 + udp流规则添加和删除测试
    test_case_name: 自定义的hairpin ipv6 + udp流规则添加和删除测试
    test_case_number: dpdk_hairpin_fwd_0008
    version: 1.0
    author: TestMate
    preconditions:
        P1.固件支持harpin功能，环境已经搭建完毕，dpdk版本为24.11或更高
    steps:
        S1.启动dpdk，启动参数为 --rxq=4 --txq=4 hairpin-mode=0x12 --hairpinq=4 --hairpin-map=0:4:0:5:1 --hairpin-map=0:6:1:4:1，有预期结果E1
        S2.下发两条ipv6 + udp流规则一条下发到index 4走自转发，一条走index 6走配对模式
        S3.hinicadm3 table -t -16查询tcam，有预期结果E3
        S4.对端scapy发送匹配流规则的报文，有预期结果E4
        S5.flow flush 0 清除流规则,对端scapy发送匹配流规则的报文，有预期结果E5
        S6.flow flush 0 清除流规则
        S7.对端scapy发送匹配流规则的报文，有预期结果E5
    results:
        E1.启动成功
        E2.下发成功
        E3.查询到的tcam和预期值相同
        E4.发送ipv4 udp 报文时， 对端0口收到回包；发送ipv6 udp 报文，对端1口收到回包，报文未被改写
        E5.对端dpdk能收到包
        E6.对端dpdk能收到包
        E7.对端dpdk能收到包
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 25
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

    def test_dpdk_hairpin_fwd_0008(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk，启动参数为 --rxq=4 --txq=4 hairpin-mode=0x12 --hairpinq=4 --hairpin-map=0:4:0:5:1 --hairpin-map=0:6:1:4:1，有预期结果E1")
            ret = self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num, rxq=4,
                                                  txq=4, hairpin_mode=0x12, hairpinq=4,
                                                  hairpin_map="0:4:0:5:1 --hairpin-map=0:6:1:4:1")
            self.info("E1.启动成功")
            self.assert_that(ret).contains("testpmd>")
            self.client_channel.testpmd_start()

            self.info("S2.构造报文")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            ipv6_head = self.Scapy.set_ipv6_header(data["ipv6_header"])
            dst_list = self.Scapy.set_modifier(first_value=data["udp_header"]["dport"], value_type="udp", count=32)
            data["udp_header"]["dport"] = dst_list
            data["udp_header"]["sport"] = 50
            udp_head1 = self.Scapy.set_udp_header(data["udp_header"])
            data["udp_header"]["sport"] = 51
            udp_head2 = self.Scapy.set_udp_header(data["udp_header"])

            pkt_header1 = [eth_head, ipv6_head, udp_head1]
            pkt_header2 = [eth_head, ipv6_head, udp_head2]
            num_before1 = self.Nictool.ifconfig(self.ssh_client.port_name)
            num_before2 = self.Nictool.ifconfig(self.ssh_client.port1_name)
            for i in range(2):
                if i == 0:
                    self.client_channel.testpmd_clear_states(0, "xstats")
                    self.info("S3.下发两条ipv6 + udp流规则一条下发到index 4走自转发，一条走index 6走配对模式")

                    ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"],
                                                                      message=data["message"].format(50),
                                                                      action=data["action"].format(4))
                    self.assert_that(ret).contains("created")
                    ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"],
                                                                      message=data["message"].format(51),
                                                                      action=data["action"].format(6))
                    self.info("E2.下发流规则成功")
                    self.assert_that(ret).contains("created")
                    self.info("S4.hinicadm3 table -t -16查询tcam，有预期结果E3")
                    tcam_result = self.Nictool_client.hinicadm3_table(dev=self.ssh_host.pf_hinic, inter="-t 16 -x 0")
                    self.assert_that(tcam_result).contains("key_mask:function_id=0x7fff")
                    self.info("E3.回显的tcam值为预期结果")
                    self.info("S5.对端scapy发送匹配流规则的报文，有预期结果E4")
                    self.info("开启tcpdump")
                    self.Nictool.tcpdump(dev=self.ssh_client.port_name, filename="/home/dpdk_test/default1.pcap")
                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.Nictool.tcpdump_close()
                    self.info("E4.dpdk未统计到包，对端内核态的端口能收到转发回来的包，数量正确,报文未被改写")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.assert_that(pkt_num).is_equal_to(0)
                    self.info("查看内核是否收到报文,并且为被改写")
                    num_after = self.Nictool.ifconfig(self.ssh_client.port_name)
                    self.assert_that(num_after - num_before1).is_equal_to(32)
                    num_before1 = num_after
                    self.assert_that(self.Nictool.verify_pkt_is_same(self.ssh_client.port_name)).is_true()

                    self.info("开启tcpdump")
                    self.Nictool.tcpdump(dev=self.ssh_client.port_name, filename="/home/dpdk_test/default1.pcap")
                    self.Nictool2.tcpdump(dev=self.ssh_client.port1_name, filename="/home/dpdk_test/default2.pcap")
                    self.Scapy.constrct_complete_packet(pkt_header2)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.Nictool.tcpdump_close()
                    self.Nictool2.tcpdump_close()
                    self.info("E5.dpdk未统计到包，对端内核态的端口能收到转发回来的包，数量正确,报文未被改写")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.assert_that(pkt_num).is_equal_to(0)
                    self.info("查看内核是否收到报文,并且为被改写")
                    num_after = self.Nictool.ifconfig(self.ssh_client.port1_name)
                    self.assert_that(num_after - num_before2).is_equal_to(32)
                    num_before2 = num_after
                    self.assert_that(self.Nictool.verify_pkt_is_same_two_port(self.ssh_client.port1_name)).is_true()

                if i == 1:
                    self.info("S6.flow flush 0 清除流规则")
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    self.info("S7.对端scapy发送匹配流规则的报文，有预期结果E5")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("E6.对端dpdk能收到包")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')

                    self.assert_that(pkt_num).is_equal_to(32)
                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("E7.对端dpdk能收到包")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')

                    self.assert_that(pkt_num).is_equal_to(64)

            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf1_pci_num))
        self.server_channel.dpdk_channel_close()
        self.server_channel1.dpdk_channel_close()
        self.server_channel2.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "queue index {}",
        "message": "eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec 10:00:00:00:00:00:00:16 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec 10:00:00:00:00:00:00:17 / udp src mask 0xffff src spec {} dst mask 0xff00 dst spec 0x16",

        'eth_header': {"src": "", "dst": ""},
        'ipv6_header': {"version": "6", "proto": 6, "src": "10:00:00:00:00:00:00:16", "dst": "10:00:00:00:00:00:00:17",
                        "nh": 17},
        "udp_header": {"chksum": None, "sport": 179, "dport": 179},
        'pcap_patch': "/home/dpdk_test/default.pcap"
    }
]
