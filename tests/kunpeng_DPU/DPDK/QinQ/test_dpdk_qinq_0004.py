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


class TestDpdkQinq0004(BaseTestCase):
    """
    description:VF 支持剥离QinQ报文SVLAN、CVLAN标签
    test_case_name: VF 支持剥离QinQ报文SVLAN、CVLAN标签
    test_case_number: dpdk_qinq_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕
    steps:
        S1.分配vf，并配置svlan
        S2.启动dpdk-testpmd，有预期结果E2
        S3.port stop 0
        S4.发送SVLAN和CVLAN匹配的QinQ报文，有预期结果E4
    results:
        E1.能够正确启动
        E2.能够正确启动
        E3.命令执行成功
        E4.从本端使用pdump抓包，观察到vlan报文被剥离
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 14
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env
        self.server_channel = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel2 = DpdkChannel(self.client)
        self.Scapy = Scapy(self.server_channel)
        self.Nictool_client = Nictool(self.client_channel2)

        self.client_channel.management_vf(self.ssh_host.pf_name, vf_num=0)
        self.client_channel.dpdk_send_cmd("lspci")
        ret_str1 = self.client_channel.dpdk_recv_output()
        self.client_channel.management_vf(self.ssh_host.pf_name, vf_num=1)
        self.client_channel.dpdk_send_cmd("lspci")
        ret_str2 = self.client_channel.dpdk_recv_output()
        bdfs_ret1 = set(line.split()[0] for line in ret_str1.split('\n') if line.strip())
        bdfs_ret2 = set(line.split()[0] for line in ret_str2.split('\n') if line.strip())
        self.bdf_list = sorted(bdfs_ret2 - bdfs_ret1)

    def test_dpdk_qinq_0004(self):
        for data in observations:
            self.info("S1.分配vf，并配置svlan ")
            self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b vfio-pci {}".format(self.bdf_list[0]))
            self.client_channel.dpdk_send_cmd("ip link set {} vf 0 vlan 5".format(self.ssh_host.pf_name))
            self.info("E1.能够正确启动")

            self.info("S2.启动dpdk-testpmd，有预期结果E2")
            self.client_channel.testpmd_run(pci_No1=self.bdf_list[0])
            mac = self.client_channel.testpmd_show_port(data["port_id"], pattern="MAC address")

            self.info("E2.能够正确启动")
            self.info("S3.下发配置命令")
            self.client_channel.dpdk_send_cmd("stop")
            self.client_channel.dpdk_send_cmd("port stop all")
            self.client_channel.dpdk_send_cmd("set fwd macswap")
            self.client_channel.dpdk_send_cmd("set promisc all off")
            self.client_channel.dpdk_send_cmd("vlan set filter on 0")
            self.client_channel.dpdk_send_cmd("vlan set strip on 0")
            self.client_channel.dpdk_send_cmd("rx_vlan add 10 0")
            self.client_channel.dpdk_send_cmd("port start all")
            self.client_channel.dpdk_send_cmd("start")
            self.info("E3.命令执行成功")


            self.info("S4.发送SVLAN和CVLAN匹配的QinQ报文，有预期结果E4")
            self.Nictool_client.pdump(dev=self.ssh_client.port_name, filename="/home/dpdk_test/default.pcap")
            self.Scapy.run_scapy()
            scapy_cmd = data["scapy_cmd_0"].format(mac=mac)
            self.Scapy.send_cmd(scapy_cmd)
            self.Scapy.send_packets(iface=self.ssh_client.port_name)
            self.Nictool_client.tcpdump_close()
            ret = self.Nictool_client.tshark(src=mac, parameter="ID")
            self.assert_that(ret).does_not_contain("ID: 20")
            self.assert_that(ret).does_not_contain("ID: 5")
            self.info("E4.从本端使用pdump抓包，观察到vlan报文被剥离")
        self.client_channel.dpdk_send_cmd("quit")

    def teardown_method(self):
        self.client_channel.dpdk_send_cmd("quit")
        self.client_channel.dpdk_send_cmd("dpdk-devbind.py -b hisdk3 {}".format(self.bdf_list[0]))
        self.server_channel.dpdk_channel_close()
        self.client_channel.dpdk_channel_close()
        self.client_channel2.dpdk_channel_close()


observations = [
    {
        "devname": "hinic0",
        "send_num": 10,
        "port_id": "0",
        "port_stats": "xstats",
        "action": "drop",
        "message": "eth / ipv4 src mask 0xffffffff src spec 1.2.3.2 dst mask 0xffffffff dst spec 1.2.3.3 / udp / vxlan / eth / ipv4 src mask 0xffffffff src spec 0x1020304 dst mask 0xffffffff dst spec 0x1020305",
        "scapy_cmd_0": """pkt = Ether(dst='{mac}')/Dot1Q(prio=0,id=0,vlan=5)/Dot1Q(prio=0,id=0,vlan=20)/IP(src='',dst='')/('1'*1462)""",
    }
]
