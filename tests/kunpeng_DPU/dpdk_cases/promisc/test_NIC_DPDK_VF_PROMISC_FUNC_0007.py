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

# 旧用例 TEST_PORT_ID 常量：testpmd 纳管的 VF 端口号
PORT0 = 0
PORT1 = 1
PORT2 = 2
PORT3 = 3

MCAST_MAC = "01:00:5e:00:00:02"
UNMATCH_MCAST_MAC = "01:00:5e:00:00:08"


class TestNicDpdkVfPromiscFunc0007(BaseTestCase):
    """
    description: 报文未配置vlan，目的mac为组播报文，则上送该端口内所有开启单播混杂的VF
    test_case_name: 未配置vlan的未知组播，上送该端口内所有开启单播混杂的VF
    test_case_number: NIC_DPDK_VF_PROMISC_FUNC_0007
    version: 1.0
    author: TestMate
    preconditions:
        P1.升级待验证的驱动和固件
    steps:
        S1.创建VF，先置0个再置4个，用lspci差值识别新增VF的BDF号
        S2.取前4个VF的BDF号，并查询PF所在numa信息
        S3.打开vf0、vf1、vf2、vf3的trust开关
        S4.VF的PCI切用户态，启动testpmd纳管4个VF
        S5.开启全部VF混杂模式并设置转发模式为rxonly
        S6.vf3开启混杂模式，vf0、vf1加入组播mac 01:00:5e:00:00:02
        S7.发送不带vlan、目的mac不匹配组播mac的报文，比较四个端口收包差值
        S8.vf0、vf1关闭混杂模式
        S9.再次发送目的mac不匹配组播mac的报文，比较四个端口收包差值
        S10.关闭testpmd并删除VF
    results:
        E1.创建VF、配置trust、切用户态、启动testpmd均无报错
        E2.vf0~vf3全部开启混杂时，四个端口收包数差值均为1
        E3.vf0、vf1关闭混杂后，vf2、vf3收包数差值为1，vf0、vf1收包数差值为0
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.升级待验证的驱动和固件")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

    def test_NIC_DPDK_VF_PROMISC_FUNC_0007(self):
        for data in observations:
            self.info("S1.创建VF，先置0个再置4个，用lspci差值识别新增VF的BDF号")
            self.server_channel.management_vf(self.ssh_host.pf_name, 0)
            ret_str1 = self.server_channel.dpdk_send_recv("lspci")
            self.server_channel.management_vf(self.ssh_host.pf_name, 4)
            ret_str2 = self.server_channel.dpdk_send_recv("lspci")
            self.assert_that(ret_str2).is_not_none()

            self.info("S2.取前4个VF的BDF号，并查询PF所在numa信息")
            bdfs_ret1 = set(line.split()[0] for line in ret_str1.split("\n") if line.strip())
            bdfs_ret2 = set(line.split()[0] for line in ret_str2.split("\n") if line.strip())
            bdf_list = sorted(bdfs_ret2 - bdfs_ret1)
            self.assert_that(len(bdf_list)).is_greater_than_or_equal_to(4)
            bdflist = [bdf_list[i] for i in (0, 1, 2, 3)]
            numa_info = self.server_channel.get_numa_info(self.ssh_host.pf_name)
            self.assert_that(numa_info).is_not_none()

            self.info("S3.打开vf0、vf1、vf2、vf3的trust开关")
            for vf_id in (0, 1, 2, 3):
                retcode = self.Nictool_server.set_trust(
                    "{} vf {}".format(self.ssh_host.pf_name, vf_id), "on")
                self.assert_that(retcode).is_equal_to(0)

            self.info("S4.VF的PCI切用户态，启动testpmd纳管4个VF")
            for bdf in bdflist:
                retcode, _ = self.server_channel.change_pci_to_igb(bdf)
                self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_start_for_bifur2(
                bdflist[0], bdflist[1], bdflist[2], bdflist[3], start=False)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.开启全部VF混杂模式并设置转发模式为rxonly")
            self.server_channel.testpmd_send_stop()
            retcode, _ = self.server_channel.testpmd_set_promisc("all", "on")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_mode("rxonly")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_promisc(str(PORT3), "on")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S6.vf0、vf1加入组播mac %s" % MCAST_MAC)
            retcode, _ = self.server_channel.testpmd_add_mcast(PORT0, MCAST_MAC)
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_add_mcast(PORT1, MCAST_MAC)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S7.发送不带vlan、目的mac不匹配组播mac的报文，比较四个端口收包差值")
            port0_rx_before = self.server_channel.testpmd_show_port(
                PORT0, "stats", "RX-packets")
            self.assert_that(port0_rx_before).is_greater_than_or_equal_to(0)
            port1_rx_before = self.server_channel.testpmd_show_port(
                PORT1, "stats", "RX-packets")
            self.assert_that(port1_rx_before).is_greater_than_or_equal_to(0)
            port2_rx_before = self.server_channel.testpmd_show_port(
                PORT2, "stats", "RX-packets")
            self.assert_that(port2_rx_before).is_greater_than_or_equal_to(0)
            port3_rx_before = self.server_channel.testpmd_show_port(
                PORT3, "stats", "RX-packets")
            self.assert_that(port3_rx_before).is_greater_than_or_equal_to(0)

            self.server_channel.testpmd_send_start()
            self.Scapy.run_scapy()
            retcode, _ = self.Scapy.send_cmd(
                cmd=data["scapy_cmd0"].format(UNMATCH_MCAST_MAC, self.ssh_client.port_name),
                expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            port0_rx_after = self.server_channel.testpmd_show_port(
                PORT0, "stats", "RX-packets")
            port1_rx_after = self.server_channel.testpmd_show_port(
                PORT1, "stats", "RX-packets")
            port2_rx_after = self.server_channel.testpmd_show_port(
                PORT2, "stats", "RX-packets")
            port3_rx_after = self.server_channel.testpmd_show_port(
                PORT3, "stats", "RX-packets")
            self.info("E2.vf0~vf3全部开启混杂时，四个端口均收到1个报文")
            self.assert_that(port3_rx_after - port3_rx_before).is_equal_to(1)
            self.assert_that(port2_rx_after - port2_rx_before).is_equal_to(1)
            self.assert_that(port1_rx_after - port1_rx_before).is_equal_to(1)
            self.assert_that(port0_rx_after - port0_rx_before).is_equal_to(1)

            self.info("S8.vf0、vf1关闭混杂模式")
            retcode, _ = self.server_channel.testpmd_set_promisc(str(PORT0), "off")
            self.assert_that(retcode).is_equal_to(0)
            retcode, _ = self.server_channel.testpmd_set_promisc(str(PORT1), "off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S9.再次发送目的mac不匹配组播mac的报文，比较四个端口收包差值")
            port0_rx_before = self.server_channel.testpmd_show_port(
                PORT0, "stats", "RX-packets")
            self.assert_that(port0_rx_before).is_greater_than_or_equal_to(0)
            port1_rx_before = self.server_channel.testpmd_show_port(
                PORT1, "stats", "RX-packets")
            self.assert_that(port1_rx_before).is_greater_than_or_equal_to(0)
            port2_rx_before = self.server_channel.testpmd_show_port(
                PORT2, "stats", "RX-packets")
            self.assert_that(port2_rx_before).is_greater_than_or_equal_to(0)
            port3_rx_before = self.server_channel.testpmd_show_port(
                PORT3, "stats", "RX-packets")
            self.assert_that(port3_rx_before).is_greater_than_or_equal_to(0)

            self.server_channel.testpmd_send_start()
            retcode, _ = self.Scapy.send_cmd(
                cmd=data["scapy_cmd0"].format(UNMATCH_MCAST_MAC, self.ssh_client.port_name),
                expect_val="...............", wait_rsp_timeout=5)
            self.assert_that(retcode).is_equal_to(0)

            port0_rx_after = self.server_channel.testpmd_show_port(
                PORT0, "stats", "RX-packets")
            port1_rx_after = self.server_channel.testpmd_show_port(
                PORT1, "stats", "RX-packets")
            port2_rx_after = self.server_channel.testpmd_show_port(
                PORT2, "stats", "RX-packets")
            port3_rx_after = self.server_channel.testpmd_show_port(
                PORT3, "stats", "RX-packets")
            self.info("E3.vf2、vf3收到报文，vf0、vf1未收到报文")
            self.assert_that(port3_rx_after - port3_rx_before).is_equal_to(1)
            self.assert_that(port2_rx_after - port2_rx_before).is_equal_to(1)
            self.assert_that(port1_rx_after - port1_rx_before).is_equal_to(0)
            self.assert_that(port0_rx_after - port0_rx_before).is_equal_to(0)

            self.info("S10.关闭testpmd并删除VF")
            self.server_channel.testpmd_quit()
            self.server_channel.management_vf(self.ssh_host.pf_name, 0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "NIC_DPDK_VF_PROMISC_FUNC_0007",
     "filed_rule_header": ['ETHERNET2', 'IPv4'],
     "filed_rule": {'SetFieldValueKey': ['EthernetII.dstMac', 'IPv4.destAddr'],
                    'SetFieldValueValue': ['', '']},
     "floating_rate": 0.1,
     'mac': '',
     'vlan': 10,
     'num': 1,
     "scapy_cmd0": """
pkt=(Ether(dst='{}',src='')/Dot1Q(vlan=10)/
IP(src="", dst="")/UDP()/
(str(random.randint(0, 7)) * 868))
sendp(pkt,iface="{}",count=1)
""",
     }
]
