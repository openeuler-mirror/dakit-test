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


class TestDpdkLltPfRssVxlan011(BaseTestCase):
    """
    description: 用户态vxlan报文类型上报验证
    test_case_name: 用户态vxlan报文类型上报验证
    test_case_number: DPDK_LLT_PF_RSS_VXLAN_011
    version: 1.0
    author: TestMate
    preconditions:
        P1.搭建端到端环境，网卡进行初始化
        P2.驱动成功加载，两端建立vxlan设备，网络通信正常
        P3.安装iperf或其他发包工具
    steps:
        S1.启动testpmd并获取pf mac地址
        S2.设置csum转发模式，设置testpmd mtu，对端设置mtu
        S3.开启scapy，对端发送标准vxlan报文（outer_IPv4带vlan，inner_IPv4带vlan带Option TCP/UDP报文）
        S4.设置set verbose 1，所有端口start
        S5.查看testpmd上报的报文类型
        S6.停止收包并关闭testpmd、scapy，恢复对端mtu
        S7.网卡切回内核态并检查dmesg
    results:
        E1.testpmd正常启动并读取到pf mac地址
        E2.hw ptype上报为TUNNEL_VXLAN
        E3.testpmd退出、网卡回切内核态、dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.搭建端到端环境，网卡进行初始化")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.网卡down并切换用户态驱动")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num,
                                                                bind_type="vfio-pci")
        self.assert_that(retcode).is_equal_to(0)

    def test_DPDK_LLT_PF_RSS_VXLAN_011(self):
        port_id = 0
        for data in observations:
            self.info("S1.开启testpmd")
            retstr = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(retstr).contains("testpmd>")

            self.info("S1.1 获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(port_id, pattern="MAC address")
            self.assert_that(pf_mac).is_not_none()
            self.info("E1.testpmd启动成功，pf mac地址为%s" % pf_mac)

            self.info("S1.2 设置对端MTU值为%d" % data["mtu"])
            mtu_output = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["mtu"]))
            self.assert_that(mtu_output).is_not_none()

            self.info("S2.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S2.1 所有端口stop")
            retcode, retstr = self.server_channel.testpmd_port_run(data["stop_action"], "all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.2 设置csum模式")
            retcode, retstr = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.3 设置mtu值为%d" % data["mtu"])
            retcode, retstr = self.server_channel.testpmd_set_mtu(port_id, value=data["mtu"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.开启scapy")
            self.Scapy.run_scapy()

            self.info("S3.1 对端发送标准vxlan报文")
            scapy_cmd = data["scapy_cmd"]
            retcode, retstr = self.Scapy.send_cmd(
                cmd=scapy_cmd.format(self.ssh_client.port_name),
                expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.开启verbose")
            retcode, retstr = self.server_channel.testpmd_set_verbose(1)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.1 所有端口start")
            retcode, retstr = self.server_channel.testpmd_port_run(data["start_action"], "all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.用户态vxlan报文类型上报验证")
            ret, res = self.server_channel.testpmd_exec_cmd(cmd="start",
                                                            expect_str="hw ptype: TUNNEL_VXLAN")
            self.assert_that(ret).is_equal_to(0)
            self.info("E2.检查testpmd上报的hw ptype为TUNNEL_VXLAN")
            self.assert_that(res).contains("TUNNEL_VXLAN")

            self.info("S6.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S6.1 关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S6.2 关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S6.3 恢复对端MTU值为%d" % data["default_mtu"])
            mtu_output = self.client_channel.dpdk_send_recv(
                "ifconfig {} mtu {}".format(self.ssh_client.port_name, data["default_mtu"]))
            self.assert_that(mtu_output).is_not_none()

        self.info("S7.网卡切内核态")
        retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S7.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E3.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_FEATURE = "DPDK_LLT"
TESTCASE_NAME = "用户态vxlan报文类型上报验证"
TESTCASE_NUMBER = ["DPDK_LLT_PF_RSS_VXLAN_011", ]
TESTCASE_TOPOLOGY = 5


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"test_sub_case": TESTCASE_NUMBER[0] + "_0001", "send_num": 1, "send_percentage": 0.12,
             "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "port_stats": "stats", "stop_action": "stop",
             "length": 9000, "mtu": 9600, "mss": 1460, "default_mtu": 1500,
             "pattern": "TX-errors", "rx_packets": "RX-packets",
             "start_action": "start", "offload_option": "outer-ip", "offload_mode": "hw", 'udp_chsum': '0000',
             "scapy_cmd": """
pkt=(Ether(dst='',src='')/
IP(src="", dst="")/UDP(dport=4789,chksum=0)/
VXLAN(flags=8,reserved0=0,NextProtocol=0,reserved1=0,gpflags=0,gpid=0,vni=0,reserved2=0)/
Ether(dst='')/IP(src="", dst="")/
TCP(sport=20,dport=21,seq=0,ack=0,dataofs=None,reserved=0,flags=0x002,window=8192,chksum=None,urgptr=0,options=b'')/
(str(random.randint(0, 7)) * 868))
sendp(pkt,iface="{}",count=1000)
"""
             },
        ]
