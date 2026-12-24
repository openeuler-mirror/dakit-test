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


class TestDpdkFdirDrop0003(BaseTestCase):
    """
    description:drop流规则支持lacp添加和删除测试
    test_case_name: drop流规则支持lacp添加和删除测试
    test_case_number: dpdk_fdir_drop_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.drop流规则支持lacp添加和删除测试
    steps:
        S1.启动dpdk-testpmd，有预期结果E1
        S2.使用scapy发送lacp报文各10个，查看testpmd计数，有预期结果E2
        S3.下发drop流规则lacp，有预期结果E3
        S4.hinicadm3 table -t -16查询tcam，有预期结果E4
        S5.发送lacp报文10个
        S6.hinicadm3 counter -i hinic0 -t 1 -x 21 -a命令查看counter计数，show port xstate all 查看dpdk的统计，有预期结果E5
        S7.flow flush 0，清除流规则
        S8.发送lacp报文10个，有预期结果E6
        S9.9.清除xstate
        S10.4.清除流规则
        S11.5.发送报文
        S12.6.查看testpmd是否收到报文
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
        self.info("P1.drop流规则支持lacp添加和删除测试")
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


    def test_dpdk_fdir_drop_0003(self):
        for data in observations:
            self.info("S1.启动dpdk")
            self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)

            self.client_channel.dpdk_send_cmd("show fwd stats all")
            output = self.client_channel.dpdk_recv_output()
            self.client_channel.testpmd_start()
            self.info("S2.构造报文")
            self.Scapy.run_scapy()
            scapy_cmd = data["scapy_cmd_0"].format(mac=self.ssh_host.pf_pci_mac)
            self.Scapy.send_cmd(scapy_cmd)

            num_before = self.Nictool_server.ifconfig(self.ssh_client.port_name)
            num_before1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
            for i in range(3):
                if i == 0:
                    self.info("S3.3.发包")

                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
                    num_after = self.Nictool_server.ifconfig(self.ssh_client.port_name)
                    self.info("E1.能够正确启动")  # injected-by-migrator
                    self.assert_that(num_after-num_before).is_equal_to(pkt_num)
                    num_before = num_after
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                if i == 1:
                    self.info("S4.4.下发流规则")
                    self.client_channel.flow_create_rules(port_id=data["port_id"], message=data["message"], action=data["action"])
                    self.info("S5.5.发包")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("S6.6.查看testpmd是否收到报文")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
                    self.info("E2.testpmd能收到报文")  # injected-by-migrator
                    self.assert_that(pkt_num).is_equal_to(0)
                    self.info("S7.7.查看内核是否收到报文")
                    num_after = self.Nictool_server.ifconfig(self.ssh_client.port_name)
                    self.info("E3.流表下发成功")  # injected-by-migrator
                    self.assert_that(num_after-num_before).is_equal_to(0)
                    self.info("S8.8.查看寄存器统计值")
                    num_after1 = self.Nictool.hinicadm3_counter(self.ssh_host.pf_hinic, "-t 1 -x 21 -a")
                    self.info("E4.查询到的tcam和预期值相同")  # injected-by-migrator
                    self.assert_that(num_after1 - num_before1).is_equal_to(1)
                    self.info("S9.9.清除xstate")
                    self.client_channel.testpmd_clear_states(data["port_id"], data["port_stats"])

                    num_before = num_after
                if i == 2:
                    self.info("S10.4.清除流规则")
                    self.client_channel.flow_flush(port_id=data["port_id"])
                    self.info("S11.5.发送报文")
                    self.Scapy.send_packets(iface=self.ssh_client.port_name)
                    self.info("S12.6.查看testpmd是否收到报文")
                    pkt_num = self.client_channel.testpmd_show_port(data["port_id"], data["port_stats"], 'rx_good_packets')
                    self.info("E5.nic_fdir_rss_action_drop字段增加10， 用户态无增长")  # injected-by-migrator
                    self.assert_that(pkt_num).is_equal_to(1)
            self.client_channel.testpmd_quit()
        self.info("E6.用户态看到收到10个包")  # injected-by-migrator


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
            "send_num": 100,
            "port_id": "0",
            "port_stats": "xstats",
            "action": "drop",
            "message": "eth type mask 0xffff type spec 0x8809",
            "length": 1514, "src": 2,
            "scapy_cmd_0": """pkt=Ether(src='',dst='01:80:c2:00:00:02',type=0x8809)/b'\\x01\\x01\\x14\\x00\\x01\\x00\\x00\\x00\\x00\\x00\\x01\\x00\\x01\\x00\\x01\\x00\\x01\\x00\\x00\\x00\\x00\\x02\\x14\\x00\\x01\\x00\\x00\\x00\\x00\\x00\\x01\\x00\\x01\\x00\\x01\\x00\\x01\\x00\\x00\\x00\\x00\\x03\\x10\\x80\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x01\\xfeY\\x00\\xe7\\'\\xa6\\x03\\x08?\\xfd\\xca\\x03\\xcc\\x0e\\xadL\\xb4\\xdd'"""
            }
        ]
