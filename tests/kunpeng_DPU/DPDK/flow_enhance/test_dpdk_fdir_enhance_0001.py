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


class TestDpdkFdirEnhance0001(BaseTestCase):
    """
    description:增强型规则下发多个rss type能同时使能
    test_case_name: 增强型规则下发多个rss type能同时使能
    test_case_number: dpdk_fdir_enhance_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.DPDK给port0下发rss流规则，其中rss types包含多个type，覆盖支持的和不支持的type
        S3.1.内层ip跳变报文
        S4.2.内层ip-udp, udp跳变报文
        S5.3.内层ip-tcp, tcp跳变报文
        S6.4.内层ipv6跳变报文
        S7.5.内层ipv6-udp, udp跳变报文
        S8.6.内层ip-tcp, tcp跳变报文
    results:
        E1.能够正确启动
        E2.流规则下发成功
        E3.testpmd有计数，ipv4报文均能散列， ipv6报文中 ipv6跳变和tcp跳变的能散列， udp跳变的不散列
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
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.server_channel1)
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="on")
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))

        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))


    def test_dpdk_fdir_enhance_0001(self):
        for data in observations:
            self.info("S1.1启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, use24=True)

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
            inner_ipv4_head = self.Scapy.set_ip_header(data["inner_ipv4_header"])
            inner_ipv6_head = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])

            # 内层ip跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ip"], value_type="ipv4", count=32)
            data["inner_ipv4_header"]["dst"] = dst_list
            inner_ipv4_head_modify = self.Scapy.set_ip_header(data["inner_ipv4_header"])

            #内层udp跳变
            dst_list = self.Scapy.set_modifier(first_value=data["fisrt_value_l4"], value_type="udp", count=32)
            data["udp_header"]["dport"] = dst_list
            udp_head_modify = self.Scapy.set_udp_header(data["udp_header"])
            # 内层tcp跳变报文
            data["tcp_header"]["dport"] = dst_list
            tcp_head_modify = self.Scapy.set_tcp_header(data["tcp_header"])
            # 内层ipv6跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ipv6"], value_type="ipv6", count=32)
            data["inner_ipv6_header"]["dst"] = dst_list
            inner_ipv6_head_modify = self.Scapy.set_ipv6_header(data["inner_ipv6_header"])

            # 内层ip跳变报文
            pkt_header1 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head_modify]
            # 内层ip-udp, udp跳变报文
            pkt_header2 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head, udp_head_modify]

            # 内层ip-tcp, tcp跳变报文
            pkt_header3 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head, tcp_head_modify]

             # 内层ipv6跳变报文
            pkt_header4 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv6_head_modify]
            # 内层ipv6-udp, udp跳变报文
            pkt_header5 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv6_head, udp_head_modify]

            # 内层ipv6-tcp, tcp跳变报文
            pkt_header6 = [outer_eth_head, outer_ipv4_head, outer_udp_head, vxlan_head,
                           inner_eth_head, inner_ipv4_head, tcp_head_modify]


            self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                    action=data["action"], queue=data["queue"],
                                                    level=data["level"], )
            self.info("S3.1.内层ip跳变报文")
            self.run_rss_hash_test(pkt_header1, data, 1)
            self.info("S4.2.内层ip-udp, udp跳变报文")
            self.run_rss_hash_test(pkt_header2, data, 2)
            self.info("S5.3.内层ip-tcp, tcp跳变报文")
            self.run_rss_hash_test(pkt_header3, data, 2)

            self.info("S6.4.内层ipv6跳变报文")
            self.run_rss_hash_test(pkt_header4, data, 2)
            self.info("S7.5.内层ipv6-udp, udp跳变报文")
            self.run_rss_hash_test(pkt_header5, data, 1)
            self.info("S8.6.内层ip-tcp, tcp跳变报文")
            self.run_rss_hash_test(pkt_header6, data, 2)

            self.client_channel.testpmd_quit()
        self.info("E1.能够正确启动")  # injected-by-migrator
        self.info("E2.流规则下发成功")  # injected-by-migrator
        self.info("E3.testpmd有计数，ipv4报文均能散列， ipv6报文中 ipv6跳变和tcp跳变的能散列， udp跳变的不散列")  # injected-by-migrator


    def run_rss_hash_test(self, pkt_header, data=None, expect_qnum=1):
        """
        执行单个 RSS Hash 测试流程，包含发送、判断、清除状态
        :param pkt_header: 报文头配置
        :param step_desc: 步骤描述（如“内层IP跳变报文”）
        """
        # 构造并发送报文
        self.Scapy.constrct_complete_packet(pkt_header)
        self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

        # 验证 testpmd 收到报文
        count = self.client_channel.rss_hash_type_judgment(data["port_id"])
        self.assert_that(count).is_equal_to(expect_qnum)

        # 清除 xstat
        self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])


    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.server_channel.dpdk_channel_close()
        self.server_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "rss types ipv4-udp ipv6 tcp end",
        "level": 0,
        "queue": " queues 1 3 end",
        "fisrt_value_l4": 0,
        "first_value_ip": "1.2.4.0",
        "first_value_ipv6": 'fec0:0000:0000:0101:0200:0000:c055:0102',
        "message": "eth / ipv4 / udp / vxlan",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'outer_udp_header': {'dport': 4789, 'chksum': 0},
        'vxlan_header': {"vni": 1},
        'inner_eth_header': {},
        'inner_ipv4_header': {"version": "4", "src": "1.2.3.4", "dst": "1.2.3.5"},
        'inner_ipv6_header': {"version": "6", "src": "3000:00:00:00:00:00:00:04", "dst": "3000:00:00:00:00:00:00:03"},
        "udp_header": {"chksum": None, "sport": 179, "dport": 179},
        "tcp_header": {"chksum": None, "sport": 179, "dport": 179},
        
    }
]
