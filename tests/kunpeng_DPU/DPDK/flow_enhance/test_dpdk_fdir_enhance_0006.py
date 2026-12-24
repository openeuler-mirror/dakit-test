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


class TestDpdkFdirEnhance0006(BaseTestCase):
    """
    description:流规则下发的rss type不改变function的rss type
    test_case_name: 流规则下发的rss type不改变function的rss type
    test_case_number: dpdk_fdir_enhance_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.port config all rss ip，有预期结果E2
        S3.对端scapy分别发送为ip跳变的和udp跳变的ipv4 udp 报文，有预期结果E3
        S4.DPDK下发隧道报文报文流规则，分别为隧道外层ipv4-udp散列和隧道内层pv4-udp散列。有预期结果E4
        S5.对端scapy分别发送为ip跳变的和udp跳变的ipv4 udp 报文，有预期结果E5
        S6.2.清除xstate
        S7.1.发送内层udp跳变报文
        S8.2.查看testpmd是否收到报文
        S9.2.清除xstate
    results:
        E1.能够正确启动
        E2.配置成功
        E3.ip'跳变的报文散列，udp跳变的报文不散列
        E4.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号
        E5.ip'跳变的报文散列，udp跳变的报文不散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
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

    def test_dpdk_fdir_enhance_0006(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.1启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)

            self.client_channel.dpdk_send_cmd("port config all rss ip")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()

            self.info("S2.2构造报文")
            self.Scapy.run_scapy()
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            ipv4_head = self.Scapy.set_ip_header(data["ipv4_header"])
            udp_head = self.Scapy.set_udp_header(data["udp_header"])

            #内层IP跳变
            dst_list = self.Scapy.set_modifier(first_value=data["first_value_ip"], value_type="ipv4", count=32)
            data["ipv4_header"]["dst"] = dst_list
            ipv4_head_modify = self.Scapy.set_ip_header(data["ipv4_header"])
            #内层udp跳变
            dst_list = self.Scapy.set_modifier(first_value=data["fisrt_value_l4"], value_type="udp", count=32)
            data["udp_header"]["dport"] = dst_list
            udp_head_modify = self.Scapy.set_udp_header(data["udp_header"])

            pkt_header1 = [eth_head, ipv4_head_modify, udp_head]
            pkt_header2 = [eth_head, ipv4_head, udp_head_modify]


            for i in range(2):
                if i == 1:
                    self.info("S3.2.DPDK下发隧道报文报文流规则，分别为隧道外层ipv4-udp散列和隧道内层pv4-udp散列。有预期结果E4")
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message1"],
                                                          action=data["action"], queue=data["queue"], level=0)
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message2"],
                                                          action=data["action"], queue=data["queue"], level=1)
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message3"],
                                                          action=data["action"], queue=data["queue"], level=0)
                self.info("S4.1.发送内层ip跳变报文")
                self.Scapy.constrct_complete_packet(pkt_header1)
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                self.info("S5.2.查看testpmd是否收到报文")
                count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                self.info("E1.能够正确启动")  # injected-by-migrator
                self.assert_that(count).is_equal_to(16)
                self.info("S6.2.清除xstate")
                self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                self.info("S7.1.发送内层udp跳变报文")
                self.Scapy.constrct_complete_packet(pkt_header2)
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
                self.info("S8.2.查看testpmd是否收到报文")
                count = self.client_channel.rss_hash_type_judgment(data["port_id"])
                self.info("E2.配置成功")  # injected-by-migrator
                self.assert_that(count).is_equal_to(1)
                self.info("S9.2.清除xstate")
                self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

            self.client_channel.testpmd_quit()
        self.info("E3.ip'跳变的报文散列，udp跳变的报文不散列")  # injected-by-migrator
        self.info("E4.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号")  # injected-by-migrator
        self.info("E5.ip'跳变的报文散列，udp跳变的报文不散列")  # injected-by-migrator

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
        "send_num": 1,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "rss types ipv4-udp end",
        "level": 0,
        "queue": " queues 0 1 3 end",
        "first_value_ip": "1.2.4.0",
        "first_value_ipv6": 'fec0:0000:0000:0101:0200:0000:c055:0102',
        "fisrt_value_l4": 0,
        "message1": "eth / ipv4 src is  / udp / vxlan",
        "message2": "eth / ipv4 src is  / udp / vxlan",
        "message3": "eth / ipv4 src is  / udp",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.2", "dst": "1.2.3.3"},
        'udp_header': {'dport': 4789, 'chksum': 0},
    }
]
