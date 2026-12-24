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


class TestDpdkFdirEnhance0003(BaseTestCase):
    """
    description:删除流规则，不会影响到正在使用的group
    test_case_name: 删除流规则，不会影响到正在使用的group
    test_case_number: dpdk_fdir_enhance_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.本端PF0创建4个VF并通过DPDK接管，有预期结果E1
        S2.DPDK分别给port0、1、2下发流规则，规则的rss type和rss queues保持一致
        S3.使用hinicadm3 table -i hinic0 -t 2 -x 2048 |grep rss查看间接表索引，有预期结果E3
        S4.依次删除创建的规则，每次删除后重新查询间接表索引，有预期结果E4
        S5.3DPDK分别给port0下发流规则2，规则的rss_instance_id和rss_node_id、rss_temp_id和规则0保持一致
        S6.3DPDK分别给port1下发流规则0，规则的rss_instance_id和rss_node_id和规则0保持一致，rss_temp_id增长
        S7.4清除流规则2，rss template 未被清理
        S8.5清除流规则1，rss template 未被清理
        S9.6清除流规则0，rss template 被清理
    results:
        E1.vf创建成功
        E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号
        E3.查询的结果中，根据index比较action中的level type和queues和配置保持一致
        E4.删除前2条规则时，间接表索引内容不变，所有3条规则均删除后，间接表索引内容rss_temp_id、rss_instance_id、rss_node_id值分别为2048,0.0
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
        self.bdf = self.client_channel.create_vf_get_pcie_num(self.ssh_host.pf_name, vf_num=2,
                                                                           pattern_pcie=r'[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F]')
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.bdf[0]))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.bdf[1]))


    def test_dpdk_fdir_enhance_0003(self):
        for data in observations:
            self.info("S1.启动dpdk-testpmd，有预期结果E1")
            self.client_channel.testpmd_run(pci_No1=self.bdf[0], pci_No2=self.bdf[1])
            self.client_channel.testpmd_start()
            self.info("S2.DPDK分别给port0、1、2下发流规则，规则的rss type和rss queues保持一致")


            self.info("S3.1DPDK分别给port0下发流规则0，规则的rss_instance_id和rss_node_id、rss_temp_id保持一致")
            ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"],
                                                              action=data["action"])
            match = re.findall(r'rss_instance_id\s*:\s*(\d+)\s*.*?rss_node_id\s*:\s*(\d+)\s*.*?rss_temp_id\s*:\s*(\d+)',
                               ret)
            match1 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2048 |grep rss",
                                                  r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)')
            self.info("E1.vf创建成功")  # injected-by-migrator
            self.assert_that(match[0][0]).is_equal_to(match1[0][1])
            self.info("E2.流规则下发成功,回显显示rss_instance_id/rss_node_id/rss_temp_id的序号")  # injected-by-migrator
            self.assert_that(match[0][1]).is_equal_to(match1[0][2])
            self.info("E3.查询的结果中，根据index比较action中的level type和queues和配置保持一致")  # injected-by-migrator
            self.assert_that(match[0][2]).is_equal_to(match1[0][0])


            self.info("S4.2DPDK分别给port0下发流规则1，规则的rss_instance_id和rss_node_id、rss_temp_id和规则0保持一致")
            ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message1"],
                                                              action=data["action"])
            match = re.findall(r'rss_instance_id\s*:\s*(\d+)\s*.*?rss_node_id\s*:\s*(\d+)\s*.*?rss_temp_id\s*:\s*(\d+)',
                               ret)
            self.info("E4.删除前2条规则时，间接表索引内容不变，所有3条规则均删除后，间接表索引内容rss_temp_id、rss_instance_id、rss_node_id值分别为2048,0.0")  # injected-by-migrator
            self.assert_that(match[0][0]).is_equal_to(match1[0][1])
            self.assert_that(match[0][1]).is_equal_to(match1[0][2])
            self.assert_that(match[0][2]).is_equal_to(match1[0][0])

            self.info("S5.3DPDK分别给port0下发流规则2，规则的rss_instance_id和rss_node_id、rss_temp_id和规则0保持一致")
            ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message2"],
                                                              action=data["action"])
            match = re.findall(r'rss_instance_id\s*:\s*(\d+)\s*.*?rss_node_id\s*:\s*(\d+)\s*.*?rss_temp_id\s*:\s*(\d+)',
                               ret)
            self.assert_that(match[0][0]).is_equal_to(match1[0][1])
            self.assert_that(match[0][1]).is_equal_to(match1[0][2])
            self.assert_that(match[0][2]).is_equal_to(match1[0][0])

            self.info("S6.3DPDK分别给port1下发流规则0，规则的rss_instance_id和rss_node_id和规则0保持一致，rss_temp_id增长")
            ret, rule = self.client_channel.flow_create_rules(port_id=data["port_id1"], message=data["message"],
                                                              action=data["action"])
            match = re.findall(r'rss_instance_id\s*:\s*(\d+)\s*.*?rss_node_id\s*:\s*(\d+)\s*.*?rss_temp_id\s*:\s*(\d+)',
                               ret)
            match2 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2049 |grep rss",
                                                  r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)')
            self.assert_that(match[0][0]).is_equal_to(match1[0][1])
            self.assert_that(match[0][1]).is_equal_to(match1[0][2])
            self.assert_that(match[0][2]).is_not_equal_to(match1[0][0])

            self.assert_that(match2[0][2]).is_equal_to(match1[0][2])
            self.assert_that(match2[0][1]).is_equal_to(match1[0][1])
            self.assert_that(match2[0][0]).is_not_equal_to(match1[0][0])

            self.info("S7.4清除流规则2，rss template 未被清理")
            self.client_channel.flow_destory_rules(port_id=data["port_id"], rule_id=2)

            match2 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2048 |grep rss",
                                                  r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)')
            self.assert_that(match2[0][0]).is_equal_to(match1[0][0])
            self.assert_that(match2[0][1]).is_equal_to(match1[0][1])
            self.assert_that(match2[0][2]).is_equal_to(match1[0][2])

            self.info("S8.5清除流规则1，rss template 未被清理")
            self.client_channel.flow_destory_rules(port_id=data["port_id"], rule_id=1)

            match2 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2048 |grep rss",
                                                  r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)')
            self.assert_that(match2[0][0]).is_equal_to(match1[0][0])
            self.assert_that(match2[0][1]).is_equal_to(match1[0][1])
            self.assert_that(match2[0][2]).is_equal_to(match1[0][2])

            self.info("S9.6清除流规则0，rss template 被清理")
            self.client_channel.flow_destory_rules(port_id=data["port_id"], rule_id=1)

            match2 = self.Nictool.hinicadm3_table(self.ssh_host.pf_hinic, "-t 2 -x 2048 |grep rss",
                                                  r'rss_temp_id\s*=\s*(\d+)\s*.*?rss_instance_id\s*=\s*(\d+)\s*.*?rss_node_id\s*=\s*(\d+)')
            self.assert_that(match2[0][0]).is_not_equal_to(match[0][0])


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
        "port_id1": "1",
        "port_stats": "xstats",
        "action": "rss types ipv6-udp end",
        "message": "eth / ipv4 src is 1.2.3.4 / udp / vxlan / eth / ipv4 ",
        "message1": "eth / ipv4 src is 1.2.3.5 / udp / vxlan / eth / ipv4 ",
        "message2": "eth / ipv4 src is 1.2.3.6 / udp / vxlan / eth / ipv4 ",
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff"},
        'ipv4_header': {"version": "4", "proto": 6, "src": "1.2.3.7", "dst": "7.3.2.1"},
        "tcp_header": {"flags": "0x0010", "chksum": None, "sport": 179, "dport": 179},
    }
]
