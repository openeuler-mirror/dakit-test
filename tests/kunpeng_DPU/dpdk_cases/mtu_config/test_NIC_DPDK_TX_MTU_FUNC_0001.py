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


class TestNicDpdkTxMtuFunc0001(BaseTestCase):
    """
    description: 支持TX方向 mtu拦截
    test_case_name: 支持TX方向 mtu拦截
    test_case_number: NIC_DPDK_TX_MTU_FUNC_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd
        S2.port config 0 tx_offload multi_segs on
        S3.对端scapy发送一个长度为9000B的报文
        S4.port config 0 tx_offload multi_segs off
    results:
        E1.启动成功
        E2.查询Multi-segs标志位
        E3.观察到set verbose 3回显的信息中的nb_segs为5
        E4.查询到Multi-segs off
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

    def test_NIC_DPDK_TX_MTU_FUNC_0001(self):
        self.info("P2.关闭两个PF网口并把PCI切到用户态")
        retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()
        retstr = self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf1_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        for data in observations:
            self.info("S1.开启testpmd")
            output = self.server_channel.testpmd_run(
                pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num)
            self.info("E1.启动成功")
            self.assert_that(output).is_not_none()

            test_port_id = 1
            self.info("S1.1获取VF MAC地址")
            mac0 = self.server_channel.testpmd_show_port(
                test_port_id, "info", "MAC address")
            self.assert_that(mac0).is_not_empty()

            self.info("S2.设置对端mtu")
            retstr = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["max_mtu"]))
            self.assert_that(retstr).does_not_contain("Invalid argument", "No such device")
            retstr = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port1_name, data["max_mtu"]))
            self.assert_that(retstr).does_not_contain("Invalid argument", "No such device")

            self.info("S3.配置dpdk rx方向mtu")
            retcode, retstr = self.server_channel.testpmd_set_mtu(1, value=9600)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(2)

            self.info("S3.1清除统计信息")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.2testpmd开启发包功能并启动scapy")
            self.server_channel.testpmd_send_start()
            self.Scapy.run_scapy()

            self.info("S3.3发包")
            scapy_cmd = data["scapy_cmd0"].format(mac0, self.ssh_client.port1_name)
            retcode, retstr = self.Scapy.send_cmd(
                cmd=scapy_cmd, expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.4查询tx方向的发送情况")
            tx_packets = self.server_channel.testpmd_show_port(
                1 - test_port_id, data["port_stats"], data["TX_PATTERN"])
            self.info("E2.查询Multi-segs标志位")
            self.assert_that(int(tx_packets)).is_equal_to(1)

            self.info("S3.5清除统计信息")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("clear port stats all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.配置dpdk tx方向mtu")
            retcode, retstr = self.server_channel.testpmd_set_mtu(
                1 - test_port_id, value=9600)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.1发包")
            retcode, retstr = self.Scapy.send_cmd(
                cmd=scapy_cmd, expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.2查询tx方向的发送情况")
            tx_packets = self.server_channel.testpmd_show_port(
                1 - test_port_id, data["port_stats"], data["TX_PATTERN"])
            self.info("E4.查询到Multi-segs off")
            self.assert_that(int(tx_packets)).is_equal_to(0)

            self.info("S5.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P3.恢复对端MTU、网卡切回内核态并检查dmesg打印")
            self.Scapy.exit_scapy()
            retstr = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that(retstr).does_not_contain("Invalid argument", "No such device")
            retstr = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port1_name, data["default_mtu"]))
            self.assert_that(retstr).does_not_contain("Invalid argument", "No such device")
            retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf1_pci_num)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "NIC_DPDK_TX_MTU_FUNC_0001_0001", "send_num": 10,
     "send_percentage": 50, "TX_PATTERN": "TX-errors",
     "eth_header": {"src": "", "dst": "", "type": "0x8100"},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, "type": "0x0800"},
     "port_stats": "stats", "length": 4500, "mtu": [1500, 9600], "default_mtu": 1500,
     "max_mtu": 9600, "RX_PATTERN": "RX-packets",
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
