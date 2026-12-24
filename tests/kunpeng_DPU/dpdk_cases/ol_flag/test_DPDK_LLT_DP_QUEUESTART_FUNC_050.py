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
import random
import time


class TestDpdkLltDpQueuestartFunc050(BaseTestCase):
    """
    description: 设置scatter标志位的场景下，能查询到scatter标志
    test_case_name: 设置scatter标志位的场景下，能查询到scatter标志
    test_case_number: DPDK_LLT_DP_QUEUESTART_FUNC_050
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd
        S2.start后show rxq info 0 0查询标志位
        S3.port config mtu 0 <> 配置大于mbuf size的mtu
        S4.对端scapy发送一个长度为9000B的报文
        S5.port stop all后，show rxq info 0 0查询标志位
        S6.配置端口scatter off后再次查询
    results:
        E1.启动成功
        E2.查询到为RX scattered packets: on
        E3.配置成功
        E4.观察到set verbose 1回显的信息中的nb_segs为5
        E5.查询到为RX scattered packets: off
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
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.关闭DUT两个PF网口，PCI切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.server_channel.dev_down(self.ssh_host.pf1_name)
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf1_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_DP_QUEUESTART_FUNC_050(self):
        for data in observations:
            self.info("S1.1开启testpmd")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num,
                                                  pci_No2=self.ssh_host.pf1_pci_num)
            self.assert_that(ret).is_not_none()

            test_port_id = 1
            self.info("S1.2获取端口MAC地址")
            mac0 = self.server_channel.testpmd_show_port(test_port_id, "info", "MAC address")
            self.assert_that(mac0).contains(":")

            self.info("S1.3设置testpmd工作模式为rxonly")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd rxonly")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.4设置对端mtu")
            self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port1_name, data["max_mtu"]))

            self.info("E3.配置成功，配置dpdk mtu")
            retcode, _ = self.server_channel.testpmd_exec_cmd("set verbose 1")
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_set_mtu(test_port_id, 9600)
            self.assert_that(retcode).is_equal_to(0)

            self.info("E2.查询rx offload SCATTER标志")
            for port_id in (0, 1):
                retcode, retstr = self.server_channel.testpmd_exec_cmd(
                    "show port {} rx_offload configuration".format(port_id))
                self.assert_that(retcode).is_equal_to(0)
                self.assert_that(retstr).contains("SCATTER")

            self.info("E2.1查询RX scattered packets为on")
            for port_id in (0, 1):
                retcode, retstr = self.server_channel.testpmd_exec_cmd(
                    "show rxq info {} {}".format(port_id, random.randint(0, 3)))
                self.assert_that(retcode).is_equal_to(0)
                self.assert_that(retstr).contains("RX scattered packets: on")

            self.info("S2.1testpmd停止收包，开启scapy")
            self.server_channel.testpmd_send_stop()
            self.Scapy.run_scapy()

            self.info("S2.2通过scapy发送9000B报文")
            retcode, retstr = self.Scapy.send_cmd(
                cmd=data["scapy_cmd0"].format(mac0, self.ssh_client.port1_name),
                expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            self.info("E4.观察到set verbose 1回显中的nb_segs为5")
            retcode, retstr = self.server_channel.testpmd_exec_cmd(
                cmd="start", expect_str="nb_segs=5")
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(retstr).contains("nb_segs=5")
            time.sleep(2)

            self.info("S3.1停止收包并端口stop")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_exec_cmd("port stop all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("E5.port stop后查询RX scattered packets为off")
            for port_id in (0, 1):
                retcode, retstr = self.server_channel.testpmd_exec_cmd(
                    "show rxq info {} {}".format(port_id, random.randint(0, 3)))
                self.assert_that(retcode).is_equal_to(0)
                self.assert_that(retstr).contains("RX scattered packets: off")

            self.info("S4.1配置端口scatter off")
            retcode, _ = self.server_channel.testpmd_exec_cmd(
                "port config 0 rx_offload scatter off")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_exec_cmd(
                "port config 1 rx_offload scatter off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.2端口start")
            retcode, _ = self.server_channel.testpmd_exec_cmd("port start all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("E6.配置scatter off后查询为RX scattered packets: off")
            for port_id in (0, 1):
                retcode, retstr = self.server_channel.testpmd_exec_cmd(
                    "show rxq info {} {}".format(port_id, random.randint(0, 3)))
                self.assert_that(retcode).is_equal_to(0)
                self.assert_that(retstr).contains("RX scattered packets: off")

        self.info("S5.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S6.关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S7.恢复对端MTU值")
        self.client_channel.dpdk_send_recv(
            "ifconfig {} mtu {}".format(self.ssh_client.port1_name, observations[0]["default_mtu"]))

        self.info("S8.网卡切内核态")
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf1_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S9.检查dmesg打印")
        retcode, _ = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_LLT_DP_QUEUESTART_FUNC_050_0001", "send_num": 10, "send_percentage": 50,
     "TX_PATTERN": "TX-packets",
     "eth_header": {"src": "", "dst": "", "type": '0x8100'},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, 'type': "0x0800"},
     "port_stats": "stats", "length": 4500, "mtu": [1500, 9600], "default_mtu": 1500, "max_mtu": 9600,
     "RX_PATTERN": "RX-packets",
     "scapy_cmd0": """
pkt=(Ether(dst='{}',src='')/
IP(src="", dst="")/UDP(dport=4789)/
VXLAN(flags=8,reserved0=0,NextProtocol=0,reserved1=0,gpflags=0,gpid=0,vni=0,reserved2=0)/
Ether(dst='')/IP(src="", dst="")/
(str(random.randint(0, 7)) * 9000))
sendp(pkt,iface="{}",count=1)
""",
     }
]
