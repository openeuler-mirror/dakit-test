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


class TestDpdkLltPfRssVxlan102(BaseTestCase):
    """
    description: 用户态outer_IPv4带vlan,inner_IPv4 带vlan带Option TCP/UDP报文散列处理
    test_case_name: 用户态outer_IPv4带vlan,inner_IPv4 带vlan带Option TCP/UDP报文散列处理
    test_case_number: DPDK_LLT_PF_RSS_VXLAN_102
    version: 1.0
    author: TestMate
    preconditions:
        P1.驱动固件已升级
        P2.搭建端到端环境，对端网口up并开启scapy
    steps:
        S1.pci切用户态
        S2.开启testpmd
        S3.关闭混杂模式
        S4.开启用户态端口rss散列
        S5.testpmd读取端口发送前的rx数量
        S6.scapy构造vxlan报文，outer_IPv4带vlan、inner_IPv4带vlan带Option TCP报文（内层sip跳变）
        S7.查询报文是否按内层四元组跳变散列到全部队列
        S8.testpmd停止收包
        S9.关闭testpmd与scapy，取消纳管恢复内核态驱动，检查CPB泄露与dmesg
    results:
        E1.发送协议报文正确
        E2.报文根据内层四元组跳变散列到4个队列
        E3.testpmd退出、驱动回切内核态、无CPB泄露、dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.驱动固件已升级，搭建端到端环境")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.up对端网口")
        self.client_channel.dev_up(self.ssh_client.port_name)

        self.info("P3.对端开启scapy")
        self.Scapy.run_scapy()

    def _check_packet_and_queue(self, packet_number, queue_number, queue):
        self.info("S7.1 检查收包总数")
        rx_after = self.server_channel.testpmd_show_port("all", "stats", "RX-packets")
        self.assert_that(rx_after - self.rx_before).is_equal_to(packet_number)

        self.info("S7.2 检查散列队列")
        rx_queue_packets = self.server_channel.testpmd_show_port("all", "xstats", r"rx_q\d+_packets")
        self.assert_that(rx_queue_packets).is_not_none()
        rx_queue = [index for index, value in enumerate(rx_queue_packets) if int(value) > 0]
        self.assert_that(len(rx_queue)).is_equal_to(queue_number)
        self.assert_that(rx_queue).is_equal_to(queue)

    def test_DPDK_LLT_PF_RSS_VXLAN_102(self):
        for data in observations:
            self.info("S1.pci切用户态")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            retcode, retstr = self.server_channel.set_port_binding_driver(pci=self.ssh_host.pf_pci_num,
                                                                         ko='vfio-pci')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur2(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.关闭混杂模式")
            retcode, retstr = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.开启用户态端口rss散列")
            retcode, retstr = self.server_channel.testpmd_port_config("rss", "all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.testpmd读取端口发送前的rx数量")
            self.rx_before = self.server_channel.testpmd_show_port("all", "stats", "RX-packets")
            self.assert_that(self.rx_before).is_not_none()

            self.info("S6.scapy构造vxlan报文，outer_IPv4带vlan，inner_IPv4带vlan带Option TCP报文（内层sip跳变）")
            retcode, retstr = self.Scapy.send_cmd(cmd=data["scapy_cmd_0"], expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)

            scapy_cmd = data["scapy_cmd_1"].format(dst_mac=self.ssh_host.pf_pci_mac,
                                                   iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>", wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("S7.查询是否按照内层跳变散列到所有队列")
            self._check_packet_and_queue(packet_number=data["send_num"] * 240, queue_number=4, queue=[0, 1, 2, 3])
            self.info("E2.报文根据内层四元组跳变散列到队列0-3")

            self.info("S8.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

        self.info("S9.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S10.关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S11.取消纳管，恢复内核态驱动")
        current_ko = 'hisdk3'
        retstr_dic = self.server_channel.dpdk_get_driver_version(self.ssh_host.pf_hinic)
        if 'hisdk5' in retstr_dic:
            current_ko = 'hisdk5'
        retcode, retstr = self.server_channel.set_port_binding_driver(pci=self.ssh_host.pf_pci_num,
                                                                      ko=current_ko)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S12.判断有无CPB泄露")
        retcode, retstr = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S13.检查dmesg打印")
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
testcase_feature = "标准vxlan报文内层RSS散列"
testcase_name = "用户态outer_IPv4带vlan,inner_IPv4 带vlan带Option TCP/UDP报文散列处理"
testcase_number = "DPDK_LLT_PF_RSS_VXLAN_102"
testcase_topology = 11

# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
    {"sub_testcase": testcase_number + "_0001", "send_num": 1,
     "scapy_cmd_0": """import ipaddress""",
     "scapy_cmd_1": """for port in range(10000, 10240):
    src_ip_last_octet2 = port % 256  
    src_ip2 = f"10.10.1.{{src_ip_last_octet2}}"
    pkt = Ether(dst="{dst_mac}") / Dot1Q(vlan=100) / IP(src="", dst="",options=IPOption_Timestamp()) / UDP(sport=6666, dport=4789) / VXLAN(flags=0x8) / Ether(dst="", src="") / IP(src=src_ip2, dst="",options=IPOption_Timestamp()) / TCP(sport=6666, dport=10000) / Raw(load='1' * 1000)
    sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     }
]
