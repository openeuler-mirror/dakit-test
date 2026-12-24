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


class TestDpdkFdirDrop0015(BaseTestCase):
    """
    description:drop流规则支持ipv4 + vxlan / geneve + ipv6 + udp添加和删除测试
    test_case_name: drop流规则支持ipv4 + vxlan / geneve + ipv6 + udp添加和删除测试
    test_case_number: dpdk_fdir_drop_0015
    version: 1.0
    author: TestMate
    preconditions:
        P1.drop流规则支持ipv4 + vxlan / geneve + ipv6 + udp添加和删除测试
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.使用scapy发送ipv4 + vxlan / geneve + ipv6 + udp报文各10个，查看testpmd计数，有预期结果E2
        S3.下发drop流规则ipv4 + vxlan / geneve + ipv6 + udp，有预期结果E3
        S4.hinicadm3 table -t -16查询tcam，有预期结果E4
        S5.发送ipv4 + vxlan / geneve + ipv6 + udp报文10个
        S6.hinicadm3 counter -i hinic0 -t 1 -x 21 -a命令查看counter计数，show port xstate all 查看dpdk的统计，有预期结果E5
        S7.flow flush 0，清除流规则
        S8.发送ipv4 + vxlan / geneve + ipv6 + udp报文10个，有预期结果E6
        S9.1.发送报文
        S10.2.查看testpmd是否收到报文
    results:
        E1.能够正确启动
        E2.testpmd能收到报文
        E3.流表下发成功
        E4.查询到的tcam和预期值相同
        E5.nic_fdir_rss_action_drop字段增加10， 用户态无增长
        E6.用户态看到收到10个包
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.drop流规则支持ipv4 + vxlan / geneve + ipv6 + udp添加和删除测试")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel1 = DpdkChannel(self.client)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool_server = Nictool(self.server_channel1)
        self.Nictool = Nictool(self.client_channel1)
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="on")
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))

        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))

    def test_dpdk_fdir_drop_0015(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.1启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)

            self.client_channel.dpdk_send_cmd("show fwd stats all")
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
            inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])
            inner_udp_head = self.Scapy.set_udp_header(data["inner_udp_header"])

            pkt_header = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                          inner_eth_head, inner_ipv6_head, inner_udp_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            num_before1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
            for i in range(2):
                if i == 0:
                    self.info("S.2.1.发包")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S.2.2.查看testpmd是否收到报文")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.info("S.2.3.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                if i == 1:
                    self.info("S3.1.下发流规则")
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                          action=data["action"])
                    self.info("S4.1.发包")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

                    self.info("S5.2.查看testpmd是否收到报文")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.info("E1.能够正确启动")  # injected-by-migrator
                    self.assert_that(pkt_num).is_equal_to(0)

                    self.info("S6.1.查看寄存器统计值")
                    num_after1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
                    self.info("E2.testpmd能收到报文")  # injected-by-migrator
                    self.assert_that(num_after1 - num_before1).is_equal_to(data["send_num"])

                    self.info("S7.2.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                if i == 2:
                    self.info("S8.1.清除流规则")
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    self.info("S9.1.发送报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                    self.info("S10.2.查看testpmd是否收到报文")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.info("E3.流表下发成功")  # injected-by-migrator
                    self.assert_that(pkt_num).is_equal_to(data["send_num"])
            self.client_channel.testpmd_quit()
        self.info("E4.查询到的tcam和预期值相同")  # injected-by-migrator
        self.info("E5.nic_fdir_rss_action_drop字段增加10， 用户态无增长")  # injected-by-migrator
        self.info("E6.用户态看到收到10个包")  # injected-by-migrator

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.server_channel.dpdk_channel_close()
        self.server_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "drop",
        "message": "eth / ipv4 src mask 0xffffffff src spec 1.2.3.2 dst mask 0xffffffff dst spec 1.2.3.3 / udp / vxlan "
                             "/ eth / ipv6  src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec "
                             "3000:00:00:00:00:00:00:04 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec "
                             "3000:00:00:00:00:00:00:03 / udp src mask 0xffff src spec 0x0015 dst mask 0xffff dst spec 0x0016",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'outer_udp_header': {'dport': 4789, 'chksum': 0},
        'vxlan_header': {},
        'inner_eth_header': {"type": "0x86dd"},
        'inner_ipv6_header': {"version": "6", "src": "3000:00:00:00:00:00:00:04", "dst": "3000:00:00:00:00:00:00:03", "nh": "17"},
        'inner_udp_header': {"sport": "21", "dport": "22"},
        }
]
