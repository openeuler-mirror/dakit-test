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
import random


class TestDpdkMissHintHairpinRule0001(BaseTestCase):
    """
    description:harpin模式下未匹配规则的报文正常rss散列
    test_case_name: harpin模式下未匹配规则的报文正常rss散列
    test_case_number: dpdk_miss_hint_hairpin_rule_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.固件支持harpin功能，环境已经搭建完毕，dpdk版本为24.11或更高
    steps:
        S1.启动dpdk，纳管两个口，启动参数为 --rxq=4 --txq=4 hairpin-mode=0x12 --hairpinq=4 --hairpin-map=0:4:0:5:1 ，有预期结果E1
        S2.下发两条流规则一条下发到index 4走自转发，
        S3.hinicadm3 table -t -16查询tcam，有预期结果E3
        S4.对端scapy发送不匹配流规则的报文，有预期结果E4
        S5.对端scapy发送不匹配流规则的报文，有预期结果E4
    results:
        E1.启动成功
        E2.下发成功
        E3.查询到的tcam和预期值相同
        E4.dpdk能查询到报文，报文正常散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 25
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.固件支持harpin功能，环境已经搭建完毕，dpdk版本为24.11或更高")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.server_channel2 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.server_channel1)

        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))

        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))

    def test_dpdk_miss_hint_hairpin_rule_0001(self):
        for data in observations:
            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk，纳管两个口启动参数为--rxq=4 --txq=4 -i  --hairpin-mode=0x00（自转发模式） --hairpinq=4，有预期结果E1")
            ret = self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, rxq=4, txq=4, hairpin_mode=0x00,
                                                  hairpinq=4)
            self.info("E1.启动成功")
            self.assert_that(ret).contains("testpmd>")
            self.client_channel.testpmd_start()

            self.info("S2.构造报文")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])

            data["ipv4_header"]["src"] = "1.2.3.8"
            ipv4_head = self.Scapy.set_ip_header(data["ipv4_header"])
            dst_list = self.Scapy.set_modifier(first_value=data["udp_header"]["dport"], value_type="udp", count=32)
            data["udp_header"]["dport"] = dst_list
            udp_head = self.Scapy.set_udp_header(data["udp_header"])

            pkt_header = [eth_head, ipv4_head, udp_head]

            self.Scapy.constrct_complete_packet(pkt_header)
            num_before = self.Nictool.ifconfig(self.ssh_client.port_name)
            for i in range(2):
                if i == 0:
                    self.client_channel.testpmd_config_rss()
                    self.client_channel.testpmd_clear_states(0, "xstats")
                    self.info("S3.下发两条流规则一条下发到index 4走自转发")
                    ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                                      action=data["action"].format(4))
                    self.info("E2.下发流规则成功")
                    self.assert_that(ret).contains("created")
                    self.info("S4.hinicadm3 table -t -16查询tcam，有预期结果E3")
                    tcam_result = self.Nictool_client.hinicadm3_table(dev=self.ssh_host.pf_hinic, inter="-t 16 -x 0")
                    self.assert_that(tcam_result).contains("key_mask:function_id=0x7fff")
                    self.info("E3.回显的tcam值为预期结果")
                    self.info("S5.对端scapy发送不匹配流规则的报文，有预期结果E4")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("E4.dpdk能查询到报文，报文正常散列")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"],
                                                                    'rx_good_packets')
                    self.assert_that(pkt_num).is_equal_to(32)
            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        time.sleep(2)
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.server_channel.dpdk_channel_close()
        self.server_channel1.dpdk_channel_close()
        self.server_channel2.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 100,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "queue index {}",
        "message": "eth / ipv4 src mask 0xffffffff src spec 0x1020307 dst mask 0xffffffff dst spec 0x7030201  / udp src mask 0xffff src spec 0x0015 dst mask 0xff00 dst spec 0x0016",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": 17, "src": "1.2.3.7", "dst": "7.3.2.1"},
        'udp_header': {"sport": 21, "dport": 22},
        'pcap_patch': "/home/dpdk_test/default.pcap"

    }
]
