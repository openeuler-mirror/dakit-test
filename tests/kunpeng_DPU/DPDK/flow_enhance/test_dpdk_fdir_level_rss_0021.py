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


class TestDpdkFdirLevelRss0021(BaseTestCase):
    """
    description:RSS开启的条件下，不指定RSS-type使用设置的function的RSS
    test_case_name: RSS开启的条件下，不指定RSS-type使用设置的function的RSS
    test_case_number: dpdk_fdir_level_rss_0021
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.flow create 0 ingress pattern eth / ipv4 / udp / vxlan end actions  rss  queues 0 1 3 end / end，有预期结果E2
        S3.用hinicadm3 table -i hinic0 -t 16 -x <fun_id>命令查询规则是否成功下发，有预期结果E3
        S4.对端使用scapy分别发送命中上述规则的外层和内层IP跳变和内层udp跳变的vxlan报文1000个，查看testpmd计数，有预期结果E4
        S5.本端使用hinicadm3 counter -i hinic0 -t 1 -x 21 -a命令查看counter计数，有预期结果E5
        S6.flow flush 0 清除流规则
        S7.配制RSS为ipv4-udp，有预期结果E6
        S8.flow create 0 ingress pattern eth / ipv4 / udp / vxlan end actions  rss  queues 0 1 3 end / end，有预期结果E7
        S9.用hinicadm3 table -i hinic0 -t 16 -x <fun_id>命令查询规则是否成功下发，有预期结果E8
        S10.对端使用scapy分别发送命中上述规则的外层和内层IP跳变和内层udp跳变的vxlan报文1000个，查看testpmd计数，有预期结果E9
        S11.flow flush 0 清除流规则
    results:
        E1.能够正确启动
        E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号
        E3.查询的结果中，rss散列和function rss 一致
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 24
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
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))

    def test_dpdk_fdir_level_rss_0021(self):
        for data in observations:
            self.info("S1.1启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, use24=True)

            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()
            self.info("S2.2构造报文")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["outer_eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            inner_ipv4_head = self.Scapy.set_ip_header(data["inner_ipv4_header"])
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            # 内层IP跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ip"], value_type="ipv4", count=32)
            data["inner_ipv4_header"]["dst"] = dst_list
            inner_ipv4_head_modify = self.Scapy.set_ip_header(data["inner_ipv4_header"])
            # 内层udp跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_l4"], value_type="udp", count=32)
            data["udp_header"]["dport"] = dst_list
            udp_head_modify = self.Scapy.set_udp_header(data["udp_header"])
            # 外层跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ip"], value_type="ipv4", count=32)
            data["outer_ipv4_header"]["dst"] = dst_list
            outer_ipv4_head_modify = self.Scapy.set_ip_header(data["outer_ipv4_header"])

            pkt_header1 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head_modify, udp_head]
            pkt_header2 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head, udp_head_modify]
            pkt_header3 = [outer_eth_head, outer_ipv4_head_modify, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head, udp_head]

            for i in range(3):
                if i == 0:
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                          action=data["action"], queue=data["queue"],
                                                          level=data["level"], )
                    pkt_headers = [pkt_header1, pkt_header2, pkt_header3]
                    expected_counts = [3, 1, 1]
                    for pkt, exp_count in zip(pkt_headers, expected_counts):
                        num_before = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                                 pattern="ID-000a:nic_fdir_hit_num:")
                        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                        self.info("S3.1.发送内层ip跳变报文")
                        self.Scapy.constrct_complete_packet(pkt)
                        self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                        self.info("S4.2.查看testpmd是否收到报文")
                        count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                        self.assert_that(count).is_equal_to(exp_count)
                        self.info("S5.2.清除xstate")
                        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                        self.info("E1.回显中nic_fdir_hit_num字段增加")
                        num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                        self.assert_that(num_after - num_before).is_equal_to(data["send_num"] * 32)
                        num_before = num_after

                if i == 1:
                    self.client_channel.testpmd_config_rss(action="ipv4-udp")
                    self.client_channel.flow_flush(port_id=data["port_id"])

                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                          action=data["action"], queue=data["queue"],
                                                          level=data["level"], )

                    pkt_headers = [pkt_header1, pkt_header2, pkt_header3]
                    expected_counts = [3, 3, 1]
                    for pkt, exp_count in zip(pkt_headers, expected_counts):
                        num_before = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                                 pattern="ID-000a:nic_fdir_hit_num:")
                        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                        self.info("S6.1.发送内层ip跳变报文")
                        self.Scapy.constrct_complete_packet(pkt)
                        self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                        self.info("S7.2.查看testpmd是否收到报文")
                        count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                        self.assert_that(count).is_equal_to(exp_count)
                        self.info("S8.2.清除xstate")
                        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                        self.info("E2.回显中nic_fdir_hit_num字段增加")
                        num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                        self.assert_that(num_after - num_before).is_equal_to(data["send_num"] * 32)
                        num_before = num_after

                if i == 2:
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    pkt_headers = [pkt_header1, pkt_header2, pkt_header3]
                    expected_counts = [16, 16, 1]
                    for pkt, exp_count in zip(pkt_headers, expected_counts):
                        num_before = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                                 pattern="ID-000a:nic_fdir_hit_num:")
                        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                        self.info("S9.1.发送内层ip跳变报文")
                        self.Scapy.constrct_complete_packet(pkt)
                        self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                        self.info("S10.2.查看testpmd是否收到报文")
                        count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                        self.assert_that(count).is_equal_to(exp_count)
                        self.info("S11.2.清除xstate")
                        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                        self.info("E3.回显中nic_fdir_hit_num字段增加")
                        num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                        self.assert_that(num_after - num_before).is_equal_to(0)
                        num_before = num_after

            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.server_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "rss",
        "level": 0,
        "queue": " queues 0 1 3 end",
        "first_value_ip": "1.2.4.0",
        "first_value_ipv6": 'fec0:0000:0000:0101:0200:0000:c055:0102',
        "first_value_l4": 0,
        "message": "eth / ipv4 / udp / vxlan",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'outer_udp_header': {'dport': 4789, 'chksum': 0},
        'vxlan_header': {"vni": 1},
        'inner_eth_header': {},
        'inner_ipv4_header': {"version": "4", "src": "1.2.3.4", "dst": "1.2.3.5", "proto": 17},
        "udp_header": {"chksum": None, "sport": 179, "dport": 179},
    }
]
