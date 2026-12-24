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


class TestDpdkFdirEnhance0002(BaseTestCase):
    """
    description:报文同时满足rss和drop规则时，匹配后下发的规则
    test_case_name: 报文同时满足rss和drop规则时，匹配后下发的规则
    test_case_number: dpdk_fdir_enhance_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.DPDK先后给port0下发key不同的drop流规则和rss流规则，，有预期结果E2
        S3.对端使用scapy分别发送命中上述规则报文1000个，查看testpmd计数，有预期结果E3
        S4.1.发包
        S5.2.查看testpmd是否收到报文
        S6.1.查看寄存器统计值
        S7.2.清除xstate
        S8.1.清除流规则
        S9.1.发送报文
        S10.2.查看testpmd是否收到报文
    results:
        E1.能够正确启动
        E2.流规则下发成功
        E3.testpmd有计数，报文匹配第二条规则进行散列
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

    def test_dpdk_fdir_enhance_0002(self):
        for data in observations:

            self.info("S1.启动dpdk-testpmd，有预期结果E1")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.client_channel.testpmd_start()
            self.info("S2.2构造报文")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            ipv4_head = self.Scapy.set_ip_header(data["ipv4_header"])
            tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])

            pkt_header = [eth_head, ipv4_head, tcp_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            num_before1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
            self.info("S.2.1.发包")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            self.info("S.2.2.查看testpmd是否收到报文")
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                            'rx_good_packets')
            self.info("S.2.3.清除xstate")
            self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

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
            self.info("E2.流规则下发成功")  # injected-by-migrator
            self.assert_that(num_after1 - num_before1).is_equal_to(data["send_num"])

            self.info("S7.2.清除xstate")
            self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

            self.info("S8.1.清除流规则")
            self.client_channel.flow_flush(port_id=data["port_id"])
            self.info("S9.1.发送报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            self.info("S10.2.查看testpmd是否收到报文")
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                            'rx_good_packets')
            self.info("E3.testpmd有计数，报文匹配第二条规则进行散列")  # injected-by-migrator
            self.assert_that(pkt_num).is_equal_to(data["send_num"])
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
        "action": "rss queues 0  end  / drop ",
        "message": "eth / ipv4 src mask 0xffffffff src spec 0x1020307 dst mask 0xffffffff dst spec 0x7030201 / tcp dst mask 0xffff dst spec 179",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": 6, "src": "1.2.3.7", "dst": "7.3.2.1"},
        "tcp_header": {"flags": "0x0010", "chksum": None, "sport": 179, "dport": 179},
    }
]
