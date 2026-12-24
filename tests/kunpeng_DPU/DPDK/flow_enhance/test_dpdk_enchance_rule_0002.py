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


class TestDpdkEnchanceRule0002(BaseTestCase):
    """
    description:增强流规则eth（外层）添加和删除测试
    test_case_name: 增强流规则eth（外层）添加和删除测试
    test_case_number: dpdk_enchance_rule_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.DPDK下发隧道eth（外层）报文流规则，，有预期结果E2
        S3.对端使用scapy分别发送命中上述规则报文1000个，查看testpmd计数，有预期结果E3
        S4.删除流规则，有预期结果E4
        S5.对端使用scapy分别发送命中上述规则报文1000个，查看testpmd计数，有预期结果E5
        S6.7.查看寄存器统计值
        S7.8.清除xstate
        S8.9.发送mac和流规不同的包
        S9.10.清除xstate
        S10.4.下发第二条流的流规则
        S11.5.发送mac和流规相同的包
        S12.6.查看是否命中流规则
        S13.7.查看寄存器统计值
        S14.4.清除流规则
        S15.5.发送报文
        S16.6.查看testpmd是否收到报文
    results:
        E1.能够正确启动
        E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号
        E3.testpmd有计数，报文匹配规则进行散列
        E4.删除成功
        E5.testpmd有计数，报文正常散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 23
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

    def test_dpdk_enchance_rule_0002(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.client_channel.dpdk_send_cmd("port config all rss all")
            self.client_channel.dpdk_send_cmd("show fwd stats all")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()
            self.info("S2.构造报文")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["outer_eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            outer_eth_head1 = self.Scapy.set_eth_header(data["outer_eth_header"])
            data["outer_eth_header"]["src"] = ""
            data["outer_eth_header"]["dst"] = ""
            outer_eth_head2 = self.Scapy.set_eth_header(data["outer_eth_header"])
            outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])

            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            inner_ipv4_head = self.Scapy.set_ip_header(data["inner_ipv4_header"])
            dst_list = self.Scapy.set_modifier(first_value=data["fisrt_value_l4"], value_type="udp", count=32)
            data["udp_header"]["dport"] = dst_list
            udp_head_modify = self.Scapy.set_udp_header(data["udp_header"])

            pkt_header1 = [outer_eth_head1, outer_ipv4_head, outer_udp_head, vxlan_head,
                          inner_eth_head, inner_ipv4_head, udp_head_modify]
            pkt_header2 = [outer_eth_head2, outer_ipv4_head, outer_udp_head, vxlan_head,
                          inner_eth_head, inner_ipv4_head, udp_head_modify]

            num_before1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a", "ID-000a:nic_fdir_hit_num:")
            for i in range(2):
                if i == 0:
                    self.info("S.1.1.发包")
                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("S.1.2.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.info("E1.能够正确启动")  # injected-by-migrator
                    self.assert_that(count).is_equal_to(16)
                    self.info("S.1.3.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                if i == 1:
                    self.info("S3.4.下发流规则")
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"].format(src_mac=self.ssh_client.port_pci_mac, dst_mac=self.ssh_host.pf_pci_mac),
                                                          action=data["action"])
                    self.info("S4.5.发送mac和流规相同的包")
                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("S5.6.查看是否命中流规则")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_q15_packets')
                    self.info("E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号")  # injected-by-migrator
                    self.assert_that(pkt_num).is_equal_to(32)

                    self.info("S6.7.查看寄存器统计值")
                    num_after1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a", "ID-000a:nic_fdir_hit_num:")
                    self.info("E3.testpmd有计数，报文匹配规则进行散列")  # injected-by-migrator
                    self.assert_that(num_after1 - num_before1).is_equal_to(32)
                    num_before1 = num_after1
                    self.info("S7.8.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                    self.info("S8.9.发送mac和流规不同的包")
                    self.Scapy.constrct_complete_packet(pkt_header2)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.info("E4.删除成功")  # injected-by-migrator
                    self.assert_that(count).is_equal_to(16)
                    self.info("S9.10.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                    self.info("S10.4.下发第二条流的流规则")
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"].format(src_mac="", dst_mac=""),
                                                          action=data["action"])
                    self.info("S11.5.发送mac和流规相同的包")
                    self.Scapy.constrct_complete_packet(pkt_header2)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("S12.6.查看是否命中流规则")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_q15_packets')
                    self.info("E5.testpmd有计数，报文正常散列")  # injected-by-migrator
                    self.assert_that(pkt_num).is_equal_to(32)

                    self.info("S13.7.查看寄存器统计值")
                    num_after1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a",
                                                                "ID-000a:nic_fdir_hit_num:")
                    self.assert_that(num_after1 - num_before1).is_equal_to(32)

                if i == 2:
                    self.info("S14.4.清除流规则")
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    self.info("S15.5.发送报文")
                    self.Scapy.constrct_complete_packet(pkt_header1)
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("S16.6.查看testpmd是否收到报文")
                    count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                    self.assert_that(count).is_equal_to(16)
            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.server_channel.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "action": "queue index 15 ",
        "port_stats": "xstats",
        "fisrt_value_l4": "22",
        "message": "eth src is {src_mac} dst is {dst_mac} / ipv4 src mask 0xffffffff src spec 1.2.3.2 dst mask 0xffffffff dst spec 1.2.3.3 / udp / vxlan / eth / ipv4 src mask 0xffffffff src spec 0x1020304 dst mask 0xffffffff dst spec 0x1020305 / udp src mask 0xffff src spec 0x0015 dst mask 0xff00 dst spec 0x0016",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'outer_udp_header': {'dport': 4789, 'chksum': 0},
        'vxlan_header': {},
        'inner_eth_header': {},
        'inner_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.4", "dst": "1.2.3.5"},
        'udp_header': {"flags": "0x0010", "chksum": None, "sport": "21", "dport": "22"},
    }
]
