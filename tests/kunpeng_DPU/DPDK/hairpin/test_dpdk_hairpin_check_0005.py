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


class TestDpdkHairpinCheck0005(BaseTestCase):
    """
    description:不支持harpin功能的固件，启动失败，正确退出
    test_case_name: 不支持harpin功能的固件，启动失败，正确退出
    test_case_number: dpdk_hairpin_check_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.P1. 环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk，启动参数为--rxq=1 --txq=1 -i -$hairpin_mode --hairpinq=1，有预期结果E1
    results:
        E1.启动失败，warnning 并正确退出
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 23
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.P1. 环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.server_channel2 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool = Nictool(self.server_channel1)
        self.Nictool2 = Nictool(self.server_channel2)
        self.Nictool_client = Nictool(self.client_channel1)
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf_name))
        self.client_channel.dpdk_send_cmd("ifconfig {} 0".format(self.ssh_host.pf1_name))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf_pci_num))
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.ssh_host.pf1_pci_num))


    def test_dpdk_hairpin_check_0005(self):
        for data in observations:



            # 测试大于1500的包长能否ping通
            self.info("S1.启动dpdk，纳管两个口启动参数为--rxq=4 --txq=4 -i  --hairpin-mode=0x11（自转发模式） --hairpinq=4，有预期结果E1")
            ret = self.client_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num, rxq=4, txq=4, hairpin_mode=0x11,
                                                  hairpinq=4)
            self.info("E1.启动失败，warnning 并正确退出")
            self.assert_that(ret).contains("not support")


    def teardown_method(self):
        self.client_channel.testpmd_quit()

        self.server_channel.dpdk_channel_close()
        self.server_channel1.dpdk_channel_close()
        self.server_channel2.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()
        self.client_channel1.dpdk_channel_close()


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
