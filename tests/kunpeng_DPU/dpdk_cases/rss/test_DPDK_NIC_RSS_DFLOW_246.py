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
import re


class TestDpdkNicRssDflow246(BaseTestCase):
    """
    description: 能够对IPV4/IPV6 带vlan Tag  TCP/UDP报文分流映射
    test_case_name: 能够对IPV4/IPV6 带vlan Tag  TCP/UDP报文分流映射
    test_case_number: DPDK_NIC_RSS_DFLOW_246
    version: 1.0
    author: TestMate
    preconditions:
        P1.驱动固件已升级
        P2.纳管pf设备到用户态，启动testpmd
        P3.设置port config all rss all、set promisc all off并start
    steps:
        S1.设置hash-type的值为all
        S2.发送IPV4带vlan Tag 报文：修改外层sip dip：count=300的用例相关报文，检查 port xstats收到报文的情况
        S3.发送IPV6带vlan Tag 报文：修改外层dip dip：count=300的用例相关报文，检查 port xstats收到报文的情况
        S4.发送IPV4带vlan Tag TCP报文：修改外层spot dport：count=300的用例相关报文，检查 port xstats收到报文的情况
        S5.发送IPV6带vlan Tag UDP报文：修改外层sport dport：count=300的用例相关报文，检查 port xstats收到报文的情况
    results:
        E1.收到的报文散列
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.驱动固件已升级，纳管pf设备到用户态，启动testpmd")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.up对端网口")
        self.assert_that(self.client_channel.dev_up(self.ssh_client.port_name)).is_not_none()

        self.info("P3.对端开启scapy")
        self.Scapy.run_scapy()

    def test_DPDK_NIC_RSS_DFLOW_246(self):
        for data in observations:
            self.info("S1. pci切用户态")
            self.server_channel.dev_down(self.ssh_host.pf_name)
            self.assert_that(self.server_channel.set_port_binding_driver(
                pci=self.ssh_host.pf_pci_num, ko='vfio-pci')[0]).is_equal_to(0)

            self.info("S2. 开启testpmd")
            self.assert_that(self.server_channel.testpmd_start_for_bifur2(
                pci_No1=self.ssh_host.pf_pci_num)[0]).is_equal_to(0)

            self.info("S3. 关闭混杂模式")
            self.assert_that(self.server_channel.testpmd_set_promisc("all", "off")[0]).is_equal_to(0)

            self.info("S4. 开启用户态端口rss散列")
            self.assert_that(self.server_channel.testpmd_port_config(
                port_id='all', option='rss', value='all')[0]).is_equal_to(0)

            self.info("S5. testpmd读取端口发送前的rx数量")
            rx_before = self.server_channel.testpmd_show_port("all", "stats", pattern="RX-packets")
            self.assert_that(rx_before).is_not_none()
            self.assert_that(self.server_channel.testpmd_clear_port_xstats("all")[0]).is_equal_to(0)

            self.info("S6.scapy构造外层IPV4+内层IPV4报文内层ip跳变报文")
            retcode, retstr = self.Scapy.send_cmd(cmd=data["scapy_cmd_0"], expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)

            scapy_cmd = data["scapy_cmd_1"].format(dst_mac=self.ssh_host.pf_pci_mac,
                                                   iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("S7. 发包后查看队列包数,预期报文根据内层ip跳变散列到不同队列")
            self.check_packet_and_queue(rx_before, data["send_num"] * 240, 4, [0, 1, 2, 3])

            self.info("S8. testpmd读取端口发送前的rx数量")
            rx_before = self.server_channel.testpmd_show_port("all", "stats", pattern="RX-packets")
            self.assert_that(rx_before).is_not_none()
            self.assert_that(self.server_channel.testpmd_clear_port_xstats("all")[0]).is_equal_to(0)

            self.info("S9.scapy构造外层IPV4+内层IPV6报文内层ip跳变报文")
            scapy_cmd = data["scapy_cmd_2"].format(dst_mac=self.ssh_host.pf_pci_mac,
                                                   iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("S10. 发包后查看队列包数,预期报文根据内层ip跳变散列到不同队列")
            self.check_packet_and_queue(rx_before, data["send_num"] * 240, 4, [0, 1, 2, 3])

            self.info("S11. testpmd读取端口发送前的rx数量")
            rx_before = self.server_channel.testpmd_show_port("all", "stats", pattern="RX-packets")
            self.assert_that(rx_before).is_not_none()
            self.assert_that(self.server_channel.testpmd_clear_port_xstats("all")[0]).is_equal_to(0)

            self.info("S12.scapy构造外层IPV6+内层IPV4报文内层端口跳变报文")
            scapy_cmd = data["scapy_cmd_3"].format(dst_mac=self.ssh_host.pf_pci_mac,
                                                   iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("S13. 发包后查看队列包数,预期报文根据内层端口跳变散列到不同队列")
            self.check_packet_and_queue(rx_before, data["send_num"] * 240, 4, [0, 1, 2, 3])

            self.info("S14. testpmd读取端口发送前的rx数量")
            rx_before = self.server_channel.testpmd_show_port("all", "stats", pattern="RX-packets")
            self.assert_that(rx_before).is_not_none()
            self.assert_that(self.server_channel.testpmd_clear_port_xstats("all")[0]).is_equal_to(0)

            self.info("S15.scapy构造外层IPV6+内层IPV6报文内层端口跳变报文")
            scapy_cmd = data["scapy_cmd_4"].format(dst_mac=self.ssh_host.pf_pci_mac,
                                                   iface=self.ssh_client.port_name,
                                                   count=data["send_num"])
            retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>",
                                                  wait_rsp_timeout=60)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(5)

            self.info("S16. 发包后查看队列包数,预期报文根据内层端口跳变散列到不同队列")
            self.check_packet_and_queue(rx_before, data["send_num"] * 240, 4, [0, 1, 2, 3])

            self.info("S17. testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S18. 关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S19.关闭scapy")
            self.Scapy.exit_scapy()

            self.info("S20.取消纳管")
            current_ko = 'hisdk3'
            retstr_dic = self.server_channel.dpdk_get_driver_version(self.ssh_host.pf_hinic)
            self.assert_that(retstr_dic).is_not_none()
            if 'hisdk5' in retstr_dic:
                current_ko = 'hisdk5'
            self.assert_that(self.server_channel.set_port_binding_driver(
                pci=self.ssh_host.pf_pci_num, ko=current_ko)[0]).is_equal_to(0)

            self.info("S21.判断有无CPB泄露")
            self.assert_that(self.server_channel.check_oeid_num(
                self.ssh_host.pf_hinic, 2)[0]).is_equal_to(0)

            self.info("S22.检查dmesg打印")
            self.assert_that(self.server_channel.dmesg_check()[0]).is_equal_to(0)

    def check_packet_and_queue(self, rx_before, packet_number, queue_number, queue):
        self.info("check_packet_and_queue")
        rx_after = self.server_channel.testpmd_show_port("all", "stats", pattern="RX-packets")
        self.assert_that(rx_after).is_not_none()

        self.info("E1.发包后rx数量增加量与发送数量一致")
        self.assert_that(int(rx_after) - int(rx_before)).is_equal_to(packet_number)

        self.info("check_packet_and_queue")
        retstr = self.server_channel.dpdk_send_recv("show port xstats all")
        rx_queue_packets = re.findall(r"rx_q(\d+)_packets:\s+(\d+)", retstr)
        self.assert_that(len(rx_queue_packets)).is_greater_than(0)

        rx_queue = [int(index) for index, packets in rx_queue_packets if int(packets) > 0]
        self.assert_that(len(rx_queue)).is_equal_to(queue_number)
        self.assert_that(rx_queue).is_equal_to(queue)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
testcase_feature = "用户态内层四元组RSS散列 "
testcase_name = "能够对IPV4/IPV6 带vlan Tag  TCP/UDP报文分流映射"
testcase_number = "DPDK_NIC_RSS_DFLOW_246"
testcase_topology = 11

# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
    {"sub_testcase": testcase_number + "_0001", "send_num": 1,
     "scapy_cmd_0": """import ipaddress""",
     "scapy_cmd_1": """for sport in range(10000, 10240):
    src_ip_last_octet2 = sport % 256
    src_ip2 = f"10.0.0.{{src_ip_last_octet2}}"
    pkt = Ether(dst="{dst_mac}") / Dot1Q(vlan=100) / Dot1Q(vlan=200) /IP(src=src_ip2, dst="") / TCP(sport=10000, dport=30000) / Raw(load='1' * 1000)
    sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     "scapy_cmd_2": """for sport in range(10000, 10240):
    src_ip_last_octet2 = sport % 256
    src_ip2 = f"10.0.0.{{src_ip_last_octet2}}"
    pkt = Ether(dst="{dst_mac}") / Dot1Q(vlan=100) / Dot1Q(vlan=200) /IP(src="", dst=src_ip2) / UDP(sport=10000, dport=30000) /  Raw(load='1' * 1000)
    sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     "scapy_cmd_3": """for sport in range(10000, 10240):
    pkt = Ether(dst="{dst_mac}") / Dot1Q(vlan=100) / Dot1Q(vlan=200) /IPv6(src='2001:db8::1', dst='2001:db8::2') / UDP(sport=sport, dport=30000) /  Raw(load='1' * 1000)
    sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     "scapy_cmd_4": """for sport in range(10000, 10240):
    pkt=Ether(dst="{dst_mac}")/Dot1Q(vlan=100)/Dot1Q(vlan=200) /IPv6(src='2001:db8::1', dst='2001:db8::2')/TCP(sport=10000, dport=sport,)/Raw(load='1' * 1000)
    sendp(pkt, iface="{iface}",verbose=0,count ={count})
""",
     }
]
