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


class TestDpdkFdirEnhance0012(BaseTestCase):
    """
    description:多function场景下，每个function支持2048条规则
    test_case_name: 多function场景下，每个function支持2048条规则
    test_case_number: dpdk_fdir_enhance_0012
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
        P2.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，纳管两个口，有预期结果E1
        S2.DPDK每个function下发增强型流规则各2048条，共使用32个gruop的流规则，有预期结果E2
        S3.对端使用scapy分别发送命中上述规则0 、 1 、 2048条流规则的报文，有预期结果E3
        S4.下发流规则
    results:
        E1.能够正确启动
        E2.流规则下发成功
        E3.testpmd有计数，报文匹配规则进行散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 22
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
        self.info("P2.环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.client_channel1 = DpdkChannel(self.client)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="on")
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf1_name))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf1_pci_num))

    def test_dpdk_fdir_enhance_0012(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.生成规则")
            rules = self.generate_rules()
            self.info("S2.启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num, use24=True)
            self.client_channel.dpdk_send_cmd("port config all rss all")
            self.client_channel.dpdk_send_cmd("show fwd stats all")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()
            self.info("S3.下发流规则")
            self.Scapy.run_scapy()
            self.info("S4.下发流规则")
            self.client_channel.dpdk_send_cmd("load /home/dpdk_test/generated_rules.txt")

            time.sleep(10)
            out = self.client_channel.dpdk_recv_output()
            time.sleep(10)
            out = self.client_channel.dpdk_recv_output()
            time.sleep(10)
            out = self.client_channel.dpdk_recv_output()
            time.sleep(10)
            out = self.client_channel.dpdk_recv_output()
            time.sleep(10)
            out = self.client_channel.dpdk_recv_output()
            time.sleep(10)
            out = self.client_channel.dpdk_recv_output()


            self.generate_scapy_packet_by_rules(data, rules[1], port=0)
            self.generate_scapy_packet_by_rules(data, rules[2], port=1)
            self.generate_scapy_packet_by_rules(data, rules[3], port=0)
            self.generate_scapy_packet_by_rules(data, rules[4], port=1)
            self.generate_scapy_packet_by_rules(data, rules[5], port=0)
            self.generate_scapy_packet_by_rules(data, rules[6], port=1)
            self.generate_scapy_packet_by_rules(data, rules[7], port=0)
            self.generate_scapy_packet_by_rules(data, rules[8], port=1)
            self.client_channel.testpmd_quit()
        self.info("E1.能够正确启动")  # injected-by-migrator
        self.info("E2.流规则下发成功")  # injected-by-migrator
        self.info("E3.testpmd有计数，报文匹配规则进行散列")  # injected-by-migrator

    def generate_rules(self):
        self.client_channel.dpdk_send_cmd("python3 /home/dpdk_test/generate_rules_2.py")
        out = self.client_channel.dpdk_recv_output()
        self.client_channel.dpdk_send_cmd(
            'cat /home/dpdk_test/generated_rules.txt | grep -E "dst spec 0x0016|dst spec 0x0017|dst spec 0x0416|dst spec 0x0815|dst spec 0x0816|dst spec 0x0817|dst spec 0x0c16|dst spec 0x1015|dst spec 0x1015"'
        )
        out = self.client_channel.dpdk_recv_output()
        rules_lines = out.strip().split('\n')

        return rules_lines

    def parse_action(self, rule):
        """
        解析流规则中的 actions 部分，返回目标队列信息
        支持：
            - rss queues 0 1 2 5 11 14 15
            - queue index 7
        返回：list of queue indices (如果为 index，则返回 [index])
        """
        # 匹配 rss queues
        rss_match = re.search(r'rss\s+queues\s+([\d\s]+)', rule, re.IGNORECASE)
        if rss_match:
            queues = [int(q.strip()) for q in rss_match.group(1).split() if q.strip().isdigit()]
            return queues

        # 匹配 queue index
        index_match = re.search(r'queue\s+index\s+(\d+)', rule, re.IGNORECASE)
        if index_match:
            queue = int(index_match.group(1))
            return [queue]

        # 如果都没有匹配到，返回空列表
        self.warning(f"无法解析规则中的 action: {rule}")
        return []

    def generate_scapy_packet_by_rules(self, data, rule, port):
        """
        根据规则生成并发送报文，支持 rss queues 和 queue index
        """
        # 解析动作部分
        queue_subset = re.search(r'queues ([\d ]+)', rule).group(1).split()


        # 提取 TCP 目的端口（用于构造报文）
        tcp_dst_port = re.search(r'dst spec (\w{6})', rule).group(1)
        queue_subset = queue_subset  # 用解析后的队列替代原逻辑

        # 构造报文头
        data["outer_eth_header"]["src"] = self.ssh_client.port_pci_mac
        data["outer_eth_header"]["dst"] = self.ssh_host.pf_pci_mac
        outer_eth_head = self.Scapy.set_eth_header(data["outer_eth_header"])
        outer_ipv4_head = self.Scapy.set_ip_header(data["outer_ipv4_header"])
        # 设置 TCP 源/目的端口
        dst_list = self.Scapy.set_modifier(first_value=data["fisrt_value_l4"], value_type="tcp", count=99)
        data["tcp_header"]["sport"] = dst_list
        data["tcp_header"]["dport"] = tcp_dst_port
        tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])

        # 组装报文
        pkt_header1 = [
            outer_eth_head,
            outer_ipv4_head,
            tcp_head
        ]
        self.Scapy.constrct_complete_packet(pkt_header1)
        self.client_channel.testpmd_clear_states(port, data["port_stats"])
        if port == 0:
            iface_name = self.ssh_client.port_name
        else:
            iface_name = self.ssh_client.port1_name            
        self.Scapy.send_packets(iface=iface_name)

        # 验证：根据动作类型判断如何检查计数
        self.rss_judgment(data, rule, queue_subset, port)

    def rss_judgment(self, data, rule, target_queues, port):
        """
        验证报文是否被正确投递到目标队列
        - 如果是 rss queues: 检查所有队列是否有包计数
        - 如果是 queue index: 检查指定队列是否有包计数
        """
        # 获取目标队列列表
        queues = target_queues
        pkt_total = 0
        # 无论哪种情况，都要检查这些队列的 rx 计数
        for queue in queues:
            pkt_num = self.client_channel.testpmd_show_port(
                port,
                data["port_stats"],
                f'rx_q{queue}_packets'
            )
            self.assert_that(pkt_num).is_not_equal_to(0)
            pkt_total = pkt_num + pkt_total
        self.assert_that(pkt_total).is_equal_to(99)

        self.info(f"规则验证通过：报文正确投递到队列 {queues}")

    def teardown_method(self):
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf1_pci_num))
        self.server_channel.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "action": "queue index 15 ",
        "port_stats": "xstats",
        "fisrt_value_l4": "1",
        "message": "eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec 3000:00:00:00:00:00:00:03 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec 3000:00:00:00:00:00:00:02" 
                   " / udp / vxlan / eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec fec0:0000:0000:0101:0200:0000:c054:0102 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec fec0:0000:0000:0101:0200:0000:c055:0102"
                   " / tcp src mask 0xffff src spec 0x0015 dst mask 0xff00 dst spec 0x0016",
        'outer_eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'outer_ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.4", "dst": "", "nh": "6"},
        'tcp_header': {"flags": "0x0010", "chksum": None, "sport": "21", "dport": "22"},
    }
]
