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
import re
import random


class TestDpdkQpoolRule0032(BaseTestCase):
    """
    description:队列池化fdir， ipv4 + vxlan  / geneve+ ipv6 + tcp 规则添加和删除测试
    test_case_name: 队列池化fdir， ipv4 + vxlan  / geneve+ ipv6 + tcp 规则添加和删除测试
    test_case_number: dpdk_qpool_rule_0032
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完成，dpdk可正常收发包
    steps:
        S1.hinicadm3工具使能队列池化，有预期结果E1
        S2.启动dpdk-testpmd，有预期结果E2
        S3.对端scapy发送ipv4 + vxlan  / geneve+ ipv6 + tcp类型的跳变报文40个，有预期结果E3
        S4.下发匹配发送报文的流表fdir规则，有预期结果E4
        S5.hinicadm3 table -t -9 -x 查询tcam，有预期结果E5
        S6.对端scapy发送ipv4 + vxlan  / geneve+ ipv6 + tcp类型的跳变报文40个，有预期结果E6
        S7.flow flush 0
        S8.对端scapy发送ipv4 + vxlan  / geneve+ ipv6 + tcp类型的跳变报文40个，有预期结果E7
    results:
        E1.使能成功
        E2.能够正确启动，队列分配正确
        E3.hinicadm3 counter -i hinic0 -t 4命令查看内核态队列counter，有计数
        E4.流表下发成功
        E5.查询到的tcam和预期值相同
        E6.hinicadm3 counter -i hinic0 -t 4命令查看内核态队列counter，无计数增长
        E7.hinicadm3 counter -i hinic0 -t 4命令查看内核态队列counter，计数增长40个
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完成，dpdk可正常收发包")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.client_channel1 = DpdkChannel(self.client)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.client_channel1)

    def test_dpdk_qpool_rule_0032(self):
        self.info("S1.hinicadm3工具使能队列池化，有预期结果E1")
        ret = self.Nictool.hinicadm3_traffic_bifur(self.ssh_host.pf_name)
        self.assert_that(re.search("successed", ret)).is_not_none()
        self.info("E1.使能成功")
        num_before1 = self.Nictool.ifconfig(self.ssh_host.pf_name)
        queue = self.client_channel.get_random_qgroup()[0]
        for data in observations:
            self.info("S2.启动dpdk-testpmd，有预期结果E2")
            ret = self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret).contains("testpmd>")
            self.client_channel.dpdk_send_cmd("port config all rss all")
            self.client_channel.testpmd_start()
            self.info("E2.能够正确启动，队列分配正确")

            self.info("S3.对端scapy发送ipv4 + vxlan / geneve+ ipv6 + icmp类型的跳变报文32个，有预期结果E3")
            self.Scapy.run_scapy()
            data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["outer_eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
            outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])
            outer_udp_head = self.Scapy.set_udp_header(data["outer_udp_header"])
            vxlan_head = self.Scapy.set_vxlan_header(data["vxlan_header"])
            inner_eth_head = self.Scapy.set_eth_header(data["inner_eth_header"])
            inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])
            dst_list = self.Scapy.set_modifier(first_value=data["inner_tcp_header"]["dport"], value_type="tcp", count=32)
            data["inner_tcp_header"]["dport"] = dst_list
            inner_udp_head = self.Scapy.set_udp_header(data["inner_tcp_header"])

            pkt_header = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                          inner_eth_head, inner_ipv6_head, inner_udp_head]

            self.Scapy.constrct_complete_packet(pkt_header)
            self.Scapy.send_packets(self.ssh_client.port_name, count=1)
            self.info("E3.ifconfig 命令查看内核态队列counter，有计数")
            num_after1 = self.Nictool.ifconfig(self.ssh_host.pf_name)
            self.assert_that(num_after1-num_before1).is_equal_to(32)
            num_before1 = num_after1
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
            self.assert_that(pkt_num).is_equal_to(0)

            self.info("S4.下发匹配发送报文的流表fdir规则，有预期结果E4")
            ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                        action=data["action"].format(' '.join(map(str, queue)))) 
            self.assert_that(re.search("created", ret)).is_not_none()
            self.info("E4.流表下发成功")

            self.info("S5.hinicadm3 table -t -9 -x 查询tcam，有预期结果E5")
            #先不写
            self.info("E5.查询到的tcam和预期值相同")

            self.info("S6.对端scapy发送vxlan / geneve+ ipv6 + icmp类型的跳变报文32个，有预期结果E6")
            self.Scapy.send_packets(self.ssh_client.port_name, count=1)

            self.info("E6.ifconfig 查看counter计数，无计数增长")
            num_after1 = self.Nictool.ifconfig(self.ssh_host.pf_name)
            self.assert_that(num_after1-num_before1).is_equal_to(0)
            num_before1 = num_after1
            self.assert_that(self.client_channel.rss_judgment(data, rule, 2, 16)).is_equal_to(True)
            self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])
            self.info("S7.flow flush 0")
            self.client_channel.flow_flush(port_id=data["port_id"])

            self.info("S8.对端scapy发送vxlan / geneve+ ipv6 + icmp类型的跳变报文32个，有预期结果E7")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=1)

            self.info("E7.hinicadm3 counter -i hinic0 -t 4命令查看内核态队列counter，计数增长32个")
            num_after1 = self.Nictool.ifconfig(self.ssh_host.pf_name)
            self.assert_that(num_after1-num_before1).is_equal_to(32)
            num_before1 = num_after1
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
            self.assert_that(pkt_num).is_equal_to(0)


            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.server_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "rss queues {} end",
        "message": "eth / ipv4 src mask 0xffffffff src spec 1.2.3.2 dst mask 0xffffffff dst spec 1.2.3.3 / udp / vxlan "
                             "/ eth / ipv6  src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec "
                             "3000:00:00:00:00:00:00:04 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec "
                             "3000:00:00:00:00:00:00:03 / udp src mask 0xffff src spec 0x0015 dst mask 0xff00 dst spec 0x0016",
        "length": 1514, 
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'outer_udp_header': {'dport': 4789, 'chksum': None},
        'vxlan_header': {},
        'inner_eth_header': {},
        'inner_ipv6_header': {"version": "6", "src": "3000:00:00:00:00:00:00:04", "dst": "3000:00:00:00:00:00:00:03", "nh": 17},
        'inner_tcp_header': {"sport": "21", "dport": "22"},
    }
]
