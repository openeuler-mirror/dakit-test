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

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT_ID = 0


class TestDpdkLltDpOlFlag030(BaseTestCase):
    """
    description: 支持查询VLAN标志
    test_case_name: 支持查询VLAN标志
    test_case_number: DPDK_LLT_DP_OL_FLAG_030
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd
        S2.对端scapy发送一个报文
    results:
        E1.启动成功
        E2.查询到VLAN标志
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

        self.info("P2.关闭DUT PF网口，PCI切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retcode, _ = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_DP_OL_FLAG_030(self):
        for data in observations:
            self.info("S1.1开启testpmd")
            ret = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(ret).is_not_none()

            test_port_id = 0
            self.info("S1.2获取端口MAC地址")
            mac0 = self.server_channel.testpmd_show_port(test_port_id, "info", "MAC address")
            self.assert_that(mac0).contains(":")

            retcode, _ = self.server_channel.testpmd_exec_cmd("set verbose 1")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.3使能vlan过滤")
            retcode, _ = self.server_channel.testpmd_exec_cmd(
                "vlan set filter on {}".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.4开启vlan剥离")
            retcode, _ = self.server_channel.testpmd_exec_cmd(
                "vlan set strip on {}".format(PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.5设置vlan过滤规则")
            retcode, _ = self.server_channel.testpmd_exec_cmd(
                "rx_vlan add {} {}".format(data["vlan_header"]["vlan"], PORT_ID))
            self.assert_that(retcode).is_equal_to(0)

            time.sleep(2)
            self.info("S2.1testpmd停止收包，开启scapy")
            self.server_channel.testpmd_send_stop()
            self.Scapy.run_scapy()

            self.info("S2.2通过scapy发送一个报文")
            retcode, retstr = self.Scapy.send_cmd(
                cmd=data["scapy_cmd0"].format(mac0, self.ssh_client.port_name),
                expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            self.info("E1.启动testpmd并开始收包成功")
            retcode, retstr = self.server_channel.testpmd_exec_cmd(
                cmd="start", expect_str="RTE_MBUF_F_RX_VLAN")
            self.assert_that(retcode).is_equal_to(0)

            self.info("E2.查询到VLAN标志")
            self.assert_that(retstr).contains("RTE_MBUF_F_RX_VLAN")

        self.info("S3.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S4.关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S5.恢复对端MTU值")
        self.client_channel.dpdk_send_recv(
            "ifconfig {} mtu {}".format(self.ssh_client.port_name, observations[0]["default_mtu"]))

        self.info("S6.网卡切内核态")
        retcode, _ = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S7.检查dmesg打印")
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
    {"sub_testcase": "DPDK_LLT_DP_OL_FLAG_030_0001", "send_num": 10, "send_percentage": 50,
     "TX_PATTERN": "TX-packets",
     "rx_cksum": "--enable-rx-cksum",
     "eth_header": {"src": "", "dst": "", "type": '0x8100'},
     "ip_header": {"version": "4", "len": 1500, "proto": 253, "chksum": None},
     "vlan_header": {"vlan": 100, 'type': "0x0800"},
     "port_stats": "stats", "length": 4500, "mtu": [1500, 9600], "default_mtu": 1500, "max_mtu": 9600,
     "RX_PATTERN": "RX-packets",
     "scapy_cmd0": """
pkt=Ether(src='',dst='{}',type=0x8100)/Dot1Q(prio=0,id=0,vlan=100,type=0x0800)/IP(version=4,ihl=None,tos=0,len=1482,id=0, src='',dst='',flags=0,frag=0,ttl=64,chksum=None,proto=253,options=[])/('9'*1462)
sendp(pkt,iface="{}",count=1)
""",
     }
]
