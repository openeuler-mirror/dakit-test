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


class TestDpdkFdirLevelRss0009(BaseTestCase):
    """
    description:增强流规则level为0（默认），组合ipv6-tcp添加和删除测试
    test_case_name: 增强流规则level为0（默认），组合ipv6-tcp添加和删除测试
    test_case_number: dpdk_fdir_level_rss_0009
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.flow create 0 ingress pattern eth / ipv4 / udp / vxlan end actions  rss types ipv6-tcp end level 0（默认）  queues 0 1 3 end / end，有预期结果E2
        S3.用hinicadm3 table -i hinic0 -t 16 -x 命令查询规则是否成功下发，有预期结果E3
        S4.对端使用scapy分别发送命中上述规则的外层和内层ipv6-tcp跳变的vxlan报文1000个，查看testpmd计数，有预期结果E4
        S5.本端使用hinicadm3 counter -i hinic0 -t 1 -x 21 -a命令查看counter计数，有预期结果E5
        S6.flow flush 0 清除流规则
        S7.对端使用scapy分别发送命中上述规则的外层和内层ipv6-tcp跳变的vxlan报文1000个，查看testpmd计数，有预期结果E6
        S8.2.清除xstate
        S9.1.发送外层ip跳变报文
        S10.2.查看testpmd是否收到报文
        S11.2.清除xstate
        S12.1.发送内层ip跳变报文
        S13.2.查看testpmd是否收到报文
        S14.2.清除xstate
        S15.1.发送内层tcp跳变报文
        S16.2.查看testpmd是否收到报文
        S17.2.清除xstate
        S18.1.发送外层ip跳变报文
        S19.2.查看testpmd是否收到报文
        S20.2.清除xstate
    results:
        E1.能够正确启动
        E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号
        E3.查询的结果中，根据index比较action中的level type和queues和配置保持一致
        E4.发送符合level的报文散列到0 1 3队列上；不符合level的报文散列某个队列；
        E5.回显中nic_fdir_hit_num字段增加1000
        E6.报文均匀散列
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
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))

        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))

    def test_dpdk_fdir_level_rss_0009(self):
        for data in observations:
            self.info("S1.1启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)

            self.client_channel.dpdk_send_cmd("port config all rss all")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()

            self.info("S2.2构造报文")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["outer_eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            outer_ipv6_head = self.Scapy.set_ipv6_header(data["outer_ipv6_header"])
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
            # 内层IPv6跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ipv6"], value_type="ipv6", count=32)
            data["inner_ipv6_header"]["dst"] = dst_list
            inner_ipv6_head_modify = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])
            # 内层tcp跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_l4"], value_type="tcp", count=32)
            data["tcp_header"]["dport"] = dst_list
            tcp_head_modify = self.Scapy.set_tcp_header(data["tcp_header"])
            # 外层跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ipv6"], value_type="ipv6", count=32)
            data["outer_ipv6_header"]["dst"] = dst_list
            outer_ipv6_head_modify = self.Scapy.set_ipv6_header(data["outer_ipv6_header"])

            pkt_header1 = [outer_eth_head, outer_ipv6_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv6_head_modify, tcp_head]
            pkt_header2 = [outer_eth_head, outer_ipv6_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv6_head, tcp_head_modify]
            pkt_header3 = [outer_eth_head, outer_ipv6_head_modify, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv6_head, tcp_head]

            for i in range(2):
                if i == 0:
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                          action=data["action"], queue=data["queue"],
                                                          level=data["level"], )
                    num_before = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                                pattern="ID-000a:nic_fdir_hit_num:")
                    time.sleep(5)
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.info("S3.1.发送内层ip跳变报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S4.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.info("E1.能够正确启动")  # injected-by-migrator
                    self.assert_that(count).is_equal_to(3)
                    self.info("S5.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                    num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                    self.info("E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号")  # injected-by-migrator
                    self.assert_that(num_after - num_before).is_equal_to(data["send_num"] * 32)

                    num_before = num_after
                    self.Scapy.constrct_complete_packet(pkt_header2)
                    self.info("S6.1.发送内层tcp跳变报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S7.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.info("E3.查询的结果中，根据index比较action中的level type和queues和配置保持一致")  # injected-by-migrator
                    self.assert_that(count).is_equal_to(3)
                    self.info("S8.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                    num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                    self.info("E4.发送符合level的报文散列到0 1 3队列上；不符合level的报文散列某个队列；")  # injected-by-migrator
                    self.assert_that(num_after - num_before).is_equal_to(data["send_num"] * 32)

                    num_before = num_after
                    self.Scapy.constrct_complete_packet(pkt_header3)
                    self.info("S9.1.发送外层ip跳变报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S10.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.info("E5.回显中nic_fdir_hit_num字段增加1000")  # injected-by-migrator
                    self.assert_that(count).is_equal_to(1)
                    self.info("S11.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                    num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                    self.info("E6.报文均匀散列")  # injected-by-migrator
                    self.assert_that(num_after - num_before).is_equal_to(data["send_num"] * 32)

                if i == 1:
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    num_before = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                                pattern="ID-000a:nic_fdir_hit_num:")
                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.info("S12.1.发送内层ip跳变报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S13.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.assert_that(count).is_equal_to(16)
                    self.info("S14.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                    num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                    self.assert_that(num_after - num_before).is_equal_to(0)

                    num_before = num_after
                    self.Scapy.constrct_complete_packet(pkt_header2)

                    self.info("S15.1.发送内层tcp跳变报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S16.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.client_channel.testpmd_config_rss()
                    self.assert_that(count).is_equal_to(16)
                    self.info("S17.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                    num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                    self.assert_that(num_after - num_before).is_equal_to(0)

                    num_before = num_after
                    self.Scapy.constrct_complete_packet(pkt_header3)
                    self.info("S18.1.发送外层ip跳变报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S19.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.assert_that(count).is_equal_to(1)
                    self.info("S20.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
                    num_after = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                               pattern="ID-000a:nic_fdir_hit_num:")
                    self.assert_that(num_after - num_before).is_equal_to(0)
            self.client_channel.testpmd_quit()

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
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "rss types ipv6-tcp end",
        "level": 0,
        "queue": " queues 0 1 3 end",
        "first_value_ip": "1.2.4.0",
        "first_value_ipv6": 'fec0:0000:0000:0101:0200:0000:c055:0102',
        "first_value_l4": 0,
        "message": "eth / ipv6 / udp / vxlan / eth / ipv6 / tcp ",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff", "type": "0x86DD"},
        'outer_ipv6_header': {"version": "6", "proto": 17, "src": "3000:00:00:00:00:00:00:03", "dst": "3000:00:00:00:00:00:00:02", "nh": "17"},
        'outer_udp_header': {'dport': 4789},
        'vxlan_header': {"vni": 1},
        'inner_eth_header': {"type": "0x86DD"},
        'inner_ipv6_header': {"version": "6", "src": "fec0:0000:0000:0101:0200:0000:c054:0102", "dst": "fec0:0000:0000:0101:0200:0000:c055:0102", "nh": 6},
        "tcp_header": {"chksum": None, "sport": 179, "dport": 179},
    }
]
