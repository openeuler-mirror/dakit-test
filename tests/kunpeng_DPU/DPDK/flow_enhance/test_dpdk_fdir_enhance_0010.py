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
import itertools
import random
import re


class TestDpdkFdirEnhance0010(BaseTestCase):
    """
    description:队列分组单func达到32个后继续下发已有分组能够下发
    test_case_name: 队列分组单func达到32个后继续下发已有分组能够下发
    test_case_number: dpdk_fdir_enhance_0010
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.DPDK给port0下发32条ipv4流规则，保证rss types和rss queues组合不一致，
    results:
        E1.能够正确启动
        E2.下发成功
        E3.下发成功
        E4.testpmd有计数，报文正常散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.client_channel1 = DpdkChannel(self.client)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="on")
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))

        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))

    def test_dpdk_fdir_enhance_0010(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.client_channel.dpdk_send_cmd("port config all rss all")
            self.client_channel.dpdk_send_cmd("show fwd stats all")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()
            self.info("S2.下发流规则")

            self.Scapy.run_scapy()
            rules = self.generate_rules()
            self.generate_scapy_packet_by_rules(data, rules[0])
            self.rss_judgment(data, rules[0])
            self.generate_scapy_packet_by_rules(data, rules[1])
            self.rss_judgment(data, rules[31])
            self.generate_scapy_packet_by_rules(data, rules[32])
            self.rss_judgment(data, rules[32])
            self.generate_scapy_packet_by_rules(data, rules[63])
            self.rss_judgment(data, rules[63])
            self.client_channel.testpmd_quit()
        self.info("E1.能够正确启动")  # injected-by-migrator
        self.info("E2.下发成功")  # injected-by-migrator
        self.info("E3.下发成功")  # injected-by-migrator
        self.info("E4.testpmd有计数，报文正常散列")  # injected-by-migrator

    def generate_rules(self):
        tcp_dst_ports = list(range(0x0016, 0x0016 + 64))
        queues = list(range(16))
        # 生成所有可能的队列子集
        queue_subsets = []
        for r in range(len(queues) + 1):
            for subset in itertools.combinations(queues, r):
                queue_subsets.append(subset)
        # 随机选择32个队列子集
        random_queue_subsets = random.sample(queue_subsets, 32)
        # 生成2048条流规则
        rules = []
        i = 0
       
        for subset in random_queue_subsets:
            rule = (
                "flow create 0 ingress pattern eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec 3000:00:00:00:00:00:00:03 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec 3000:00:00:00:00:00:00:02 / udp / vxlan / eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec fec0:0000:0000:0101:0200:0000:c054:0102 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec fec0:0000:0000:0101:0200:0000:c055:0102 / tcp src mask 0xff00 src spec 0x0015 dst mask 0xffff dst spec 0x{:04x} / end actions rss queues {} end / end"
            ).format(tcp_dst_ports[i], ' '.join(map(str, subset)))
            rules.append(rule)
            i = i + 1
        # 在已下发的group基础上继续下发
        for subset in random_queue_subsets:
            rule = (
                "flow create 0 ingress pattern eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec 3000:00:00:00:00:00:00:03 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec 3000:00:00:00:00:00:00:02 / udp / vxlan / eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec fec0:0000:0000:0101:0200:0000:c054:0102 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec fec0:0000:0000:0101:0200:0000:c055:0102 / tcp src mask 0xff00 src spec 0x0015 dst mask 0xffff dst spec 0x{:04x} / end actions rss queues {} end / end"
            ).format(tcp_dst_ports[i], ' '.join(map(str, subset)))
            rules.append(rule)
            i = i + 1

        for i, rule in enumerate(rules, 1):
            self.client_channel.dpdk_send_cmd(rule)
        return rules

    def generate_scapy_packet_by_rules(self, data, rule):
        tcp_dst_port = re.search(r'dst spec (\w{6})', rule).group(1)
        queue_subset = re.search(r'queues ([\d ]+)', rule).group(1).split()

        data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
        data["outer_eth_header"]["dst"] = self.ssh_host.pf_pci_mac
        outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
        outer_ipv6_head = self.Scapy.set_ipv6_header(data["outer_ipv6_header"])
        outer_ipv6_head1 = self.Scapy.set_ipv6_header(data["outer_ipv6_header"])
        outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
        vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
        inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
        inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])
        data["inner_ipv6_header"]["src"] = "fec0:0000:0000:0101:0200:0000:c054:0104"
        data["inner_ipv6_header"]["dst"] = "fec0:0000:0000:0101:0200:0000:c054:0103"
        dst_list = self.Scapy.set_modifier(first_value=data["fisrt_value_l4"], value_type="tcp", count=32)
        data["tcp_header"]["sport"] = dst_list
        data["tcp_header"]["dport"] = tcp_dst_port
        tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
        pkt_header1 = [outer_eth_head, outer_ipv6_head, outer_udp_head, vxlan_head,
                       inner_eth_head, inner_ipv6_head, tcp_head]
        self.Scapy.constrct_complete_packet(pkt_header1)
        self.Scapy.send_packets(iface=self.ssh_client.port_name)

    def rss_judgment(self, data, rule):
        queue_subset = re.search(r'queues ([\d ]+)', rule).group(1).split()
        for queue in queue_subset:
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                        'rx_q{}_packets'.format(queue))
            self.assert_that(pkt_num).is_not_equal_to(0)

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.server_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "action": "queue index 15 ",
        "port_stats": "xstats",
        "fisrt_value_l4": "22",
        "message": "eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec 3000:00:00:00:00:00:00:03 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec 3000:00:00:00:00:00:00:02" 
                   " / udp / vxlan / eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec fec0:0000:0000:0101:0200:0000:c054:0102 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec fec0:0000:0000:0101:0200:0000:c055:0102"
                   " / tcp src mask 0xffff src spec 0x0015 dst mask 0xff00 dst spec 0x0016",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv6_header': {"version": "6", "proto": 17, "src": "3000:00:00:00:00:00:00:03", "dst": "3000:00:00:00:00:00:00:02", "nh": "17"},
        'outer_udp_header': {'dport': 4789, 'chksum': 0},
        'vxlan_header': {},
        'inner_eth_header': {},
        'inner_ipv6_header': {"version": "6", "src": "fec0:0000:0000:0101:0200:0000:c054:0102", "dst": "fec0:0000:0000:0101:0200:0000:c055:0102", "nh": 6},
        'tcp_header': {"flags": "0x0010", "chksum": None, "sport": "21", "dport": "22"},
    }
]
