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


class TestDpdkHairpinCheck0006(BaseTestCase):
    """
    description:hairpin功能成功创建队列，并显示
    test_case_name: hairpin功能成功创建队列，并显示
    test_case_number: dpdk_hairpin_check_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.固件支持harpin功能，环境已经搭建完毕，dpdk版本为24.11或更高
    steps:
        S1.启动dpdk，启动参数为 --rxq=4 --txq=4 hairpin-mode=0x12 --hairpinq=4 --hairpin-map=0:4:0:5:1 ，有预期结果E1
    results:
        E1.启动成功，显示hairpin 队列 4 转发到 队列5
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 23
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
        self.Nictool2 = Nictool(self.server_channel2)

        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf1_name))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf1_pci_num))

    def test_dpdk_hairpin_check_0006(self):
        for data in observations:
        # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk，启动参数为 --rxq=4 --txq=4 hairpin-mode=0x12 --hairpinq=4 --hairpin-map=0:4:0:5:1 ，有预期结果E1")
            ret = self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num, rxq=4, txq=4, hairpin_mode=0x12, hairpinq=4, hairpin_map="0:4:0:5:1 --hairpin-map=0:6:1:4:1")
            self.info("E1.启动成功，显示hairpin 队列 4 转发到 队列5")
            self.assert_that(ret).contains("Port 0 rxq 4 -> Port 0 txq 5")

            self.client_channel.testpmd_quit()

    def teardown_method(self):
        self.client_channel.testpmd_quit()
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.ssh_host.pf1_pci_num))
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
             "message": "eth / ipv6 src mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff src spec 10:00:00:00:00:00:00:16 dst mask ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff dst spec 10:00:00:00:00:00:00:17 / tcp src mask 0xffff src spec {} dst mask 0xff00 dst spec 0x16",

             'eth_header': {"src": "", "dst": ""},
             'ipv6_header': {"version": "6", "proto": 6, "src": "10:00:00:00:00:00:00:16", "dst": "10:00:00:00:00:00:00:17", "nh": 6},
             "tcp_header": {"flags": "0x0010", "chksum": None, "sport": 179, "dport": 179},
             'pcap_patch': "/home/dpdk_test/default.pcap"
             }
        ]
