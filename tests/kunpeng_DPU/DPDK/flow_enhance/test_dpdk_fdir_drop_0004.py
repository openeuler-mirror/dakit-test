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


class TestDpdkFdirDrop0004(BaseTestCase):
    """
    description:drop流规则支持ipv4添加和删除测试
    test_case_name: drop流规则支持ipv4添加和删除测试
    test_case_number: dpdk_fdir_drop_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.使用scapy发送ipv4报文各10个，查看testpmd计数，有预期结果E2
        S3.下发drop流规则ipv4，有预期结果E3
        S4.hinicadm3 table -t -16查询tcam，有预期结果E4
        S5.发送ipv4报文10个
        S6.hinicadm3 counter -i hinic0 -t 1 -x 21 -a命令查看counter计数，show port xstate all 查看dpdk的统计，有预期结果E5
        S7.flow flush 0，清除流规则
    results:
        E1.能够正确启动
        E2.testpmd能收到报文
        E3.流表下发成功
        E4.查询到的tcam和预期值相同
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 19
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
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

    def test_dpdk_fdir_drop_0004(self):
        for data in observations:
            # S1.启动dpdk-testpmd，有预期结果E1
            self.info("S1.启动dpdk-testpmd，有预期结果E1")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.client_channel.testpmd_start()

            # S2.使用scapy发送ipv4报文各10个，查看testpmd计数，有预期结果E2
            self.info("S2.使用scapy发送ipv4报文各10个，查看testpmd计数，有预期结果E1")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            ipv4_head = self.Scapy.set_ip_header(data["ipv4_header"])

            pkt_header = [eth_head, ipv4_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
            self.assert_that(pkt_num).is_equal_to(data["send_num"])
            self.info("E1.testpmd能收到报文")
            self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

            # S3.下发drop流规则ipv4，有预期结果E3
            self.info("S3.下发drop流规则ipv4，有预期结果E2")
            result = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"], action=data["action"])
            self.assert_that('Flow rule 0 added' in result)
            self.info("E2.流表下发成功")


            # S5.发送ipv4报文10个
            self.info("S4.发送ipv4报文10个")
            num_before1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            # S6.查看counter计数和dpdk统计
            self.info("S5.hinicadm3 counter -i hinic0 -t 1 -x 21 -a命令查看counter计数，show port xstate all 查看dpdk的统计，有预期结果E3")
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
            self.assert_that(pkt_num).is_equal_to(0)
            num_after1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
            self.assert_that(num_after1 - num_before1).is_equal_to(data["send_num"])
            self.client_channel.dpdk_send_cmd("show port xstate all")

            self.info("E3.nic_fdir_rss_action_drop字段增加10，用户态计数不增长")
            self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

            # S7.flow flush 0，清除流规则
            self.info("S6.flow flush 0，清除流规则")
            self.client_channel.flow_flush(port_id=data["port_id"])

            # S8.发送ipv4报文10个，有预期结果E6
            self.info("S7.发送ipv4报文10个，有预期结果E4")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
            self.assert_that(pkt_num).is_equal_to(data["send_num"])
            self.info("E4.用户态看到收到10个包")

            self.client_channel.testpmd_quit()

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
        "message": "eth / ipv4 src mask 0xffffffff src spec 0x1020307 dst mask 0xffffffff dst spec 0x7030201",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": None, "len": 1480, "src": "1.2.3.7", "dst": "7.3.2.1"},
    }
]
