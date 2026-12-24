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


class TestDpdkFdirEnhance0008(BaseTestCase):
    """
    description:多个dpdk进程共享整卡的规格
    test_case_name: 多个dpdk进程共享整卡的规格
    test_case_number: dpdk_fdir_enhance_0008
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.本端PF0创建9个VF，起两个dpdk进程，dpdk1和dpdk2，dpdk1纳管8个vf，dpdk2纳管1个vf，有预期结果E1
        S2.DPDK1依次给port0-port7下发32条流规则，保证rss types和rss queues组合不一致，达到整卡满规格rss队列分组，有预期结果E2
        S3.给dpdk2下发1条流规则，有预期结果E3
        S4.对端使用scapy分别发送命中上述规则的外层ip和端口跳变的vxlan报文100个，查看testpmd计数，有预期结果E4
        S5.dpdk进程2添加流规则
    results:
        E1.vf创建成功
        E2.流规则下发成功
        E3.流规则下发失败
        E4.testpmd有计数，报文匹配规则进行散列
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
        self.client_channel2 = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="on")
        self.bdf = self.client_channel.create_vf_get_pcie_num(self.ssh_host.pf_name, vf_num=9,
                                                                           pattern_pcie=r'[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F]')
        for bdf in self.bdf[:-1]:
            self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(bdf))
            out = self.client_channel.dpdk_recv_output()

    def test_dpdk_fdir_enhance_0008(self):
        for data in observations:
            rules = self.generate_rules()
            match = re.search(r'queues\s+([\d\s]+)', rules[1])
            if match:
                queue_subset_str = match.group(1).strip()
                queue_list = [int(q) for q in queue_subset_str.split()]
                self.info("队列列表: %s" % queue_list)  # [1, 2, 10, 11, 12, 15]
            else:
                raise ValueError("未找到 queues 信息")
            self.info("S1.启动dpdk进程1")
            self.client_channel.testpmd_run()
            time.sleep(3)
            self.client_channel.dpdk_send_cmd("port config all rss all")
            self.client_channel.dpdk_send_cmd("show fwd stats all")
            self.client_channel.dpdk_send_cmd("set fwd rxonly")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()

            out = self.client_channel.dpdk_recv_output()
            self.info("E1.vf创建成功")  # injected-by-migrator
            self.assert_that(out).does_not_contain("fail")


            self.info("S2.启动dpdk进程2")
            self.client_channel2.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.bdf[8]))
            self.client_channel2.testpmd_run(file_prefix="dpdk2", pci_No1=self.bdf[8])
            self.client_channel2.dpdk_send_cmd("port config all rss all")
            self.client_channel2.dpdk_send_cmd("show fwd stats all")
            self.client_channel2.dpdk_send_cmd("set fwd rxonly")
            self.client_channel2.testpmd_start()
            self.mac = self.client_channel2.testpmd_show_port(data["port_id"], pattern="MAC address")
            self.info("S3 dpdk进程1添加256条不同的rss group规则")
            self.client_channel.dpdk_send_cmd("load /home/dpdk_test/generated_rules.txt")
            time.sleep(60)
            self.info("S3.dpdk进程2添加流规则")
            queue_str = " ".join(map(str, queue_list))
            output, cmd = self.client_channel2.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                  action=data["action"], queue=data["queue"].format(queue_str))
            self.info("E2.流规则下发成功")  # injected-by-migrator
            self.assert_that(output).contains("fail")

            self.info("S4.删除进程1的一条规则，在进程2中添加")
            self.client_channel.flow_destory_rules(port_id=random.randint(0, 7), rule_id=random.randint(0, 31))
            self.info("S5.dpdk进程2添加流规则")
            queue_str = " ".join(map(str, queue_list))
            output, cmd = self.client_channel2.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                  action=data["action"], queue=data["queue"].format(queue_str))
            self.info("E3.流规则下发失败")  # injected-by-migrator
            self.assert_that(output).does_not_contain("fail")
            self.Scapy.run_scapy()

            self.generate_scapy_packet_by_rules(data, cmd)
            self.rss_judgment(data, rules[1])
        self.info("E4.testpmd有计数，报文匹配规则进行散列")  # injected-by-migrator

    def generate_rules(self):
        self.client_channel.dpdk_send_cmd("python3  /home/dpdk_test/generate_rules0007.py")
        out = self.client_channel.dpdk_recv_output()
        self.client_channel.dpdk_send_cmd(
            'cat /home/dpdk_test/generated_rules.txt | grep -E "dst spec 0x0036"'
        )
        out = self.client_channel.dpdk_recv_output()
        rules_lines = out.strip().split('\n')

        return rules_lines

    def generate_scapy_packet_by_rules(self, data, rule):
        self.info("P.规则 {}".format(rule))
        tcp_dst_port = re.search(r'dst spec (\w{6})', rule).group(1)
        queue_subset = re.search(r'queues ([\d ]+)', rule).group(1).split()

        data["eth_header"]["src"] = self.ssh_client.port_pci_mac
        data["eth_header"]["dst"] = self.mac
        eth_head = self.Scapy.set_eth_header(data["eth_header"])
        ipv4_head = self.Scapy.set_ip_header(data["ipv4_header"])
        dst_list = self.Scapy.set_modifier(first_value=data["fisrt_value_l4"], value_type="tcp", count=32)
        data["tcp_header"]["sport"] = dst_list
        data["tcp_header"]["dport"] = tcp_dst_port
        tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
        pkt_header1 = [eth_head, ipv4_head, tcp_head]
        self.Scapy.constrct_complete_packet(pkt_header1)
        self.client_channel2.testpmd_clear_states(data["port_id"], data["port_stats"])
        time.sleep(1)
        self.Scapy.send_packets(iface=self.ssh_client.port_name)
        time.sleep(3)

    def rss_judgment(self, data, rule):
        queue_subset = re.search(r'queues ([\d ]+)', rule).group(1).split()
        pkt_total = 0
        for queue in queue_subset:

            pkt_num = self.client_channel2.testpmd_show_port(data["port_id"], data["port_stats"],
                                                        'rx_q{}_packets'.format(queue))
            self.assert_that(pkt_num).is_not_equal_to(0)
            pkt_total = pkt_num + pkt_total

        # 2. 发送命令
        self.client_channel2.dpdk_send_cmd("show port xstats 0")
        ret = self.client_channel2.dpdk_recv_output()
        self.assert_that(pkt_total).is_equal_to(32)

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel2.testpmd_quit()
        self.client_channel.dpdk_send_cmd("echo 0 > /sys/class/net/{}/device/sriov_numvfs".format(self.ssh_host.pf_name))
        self.client_channel.tcam_extend(function=self.ssh_host.pf_hinic, option="off")
        self.server_channel.dpdk_channel_close()
        self.client_channel2.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "action": "queue index 15 ",
        "port_stats": "xstats",
        "queue": " queues {} end",
        "fisrt_value_l4": "22",
        "message": "eth / ipv4 src is 1.2.3.4 dst is  / tcp src mask 0xff00 src spec 0x0015 dst mask 0xffff dst spec 0x003e",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.4", "dst": "", "nh": "6"},
        'tcp_header': {"flags": "0x0010", "chksum": None, "sport": "21", "dport": "22"},
    }
]
