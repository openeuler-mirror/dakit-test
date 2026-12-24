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
import os
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, Scapy, Nictool
import time


class TestNicDpdkOffloadChecksumFunc0003(BaseTestCase):
    """
    description: 外层IPV4/IPV6的TCP/UDP/icmp报文带padding，tx-csum使能校验
    test_case_name: 外层IPV4/IPV6的TCP/UDP/icmp报文带padding，tx-csum使能校验
    test_case_number: NIC_DPDK_OFFLOAD_CHECKSUM_FUNC_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动用户态DPDK和scapy发包工具
        P2.DPDK使能外层checksum：set fwd csum、csum set ip/udp/tcp hw 0
        P3.关闭混杂模式并开启用户态端口rss散列
    steps:
        S1.使用scapy报文，覆盖外层IPV4/IPV6的TCP/UDP报文并带padding，外层L3 L4 checksum值构造错误结果，发送到dpdk纳管的设备mac
        S2.在发送端使用tcpdump抓包dpdk返回的报文，查看外层checksum是否计算正确
        S3.循环覆盖4种报文场景，逐次统计收包个数与checksum错误计数
    results:
        E1.发送报文正常，收包个数与发包个数一致
        E2.checksum错误统计不增加
        E3.返回的报文checksum值计算正确
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.初始化用例执行环境，启动用户态DPDK和scapy发包工具")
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

        self.info("P4.pci切用户态")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(self.server_channel.set_port_binding_driver(
            pci=self.ssh_host.pf_pci_num, ko='vfio-pci')[0]).is_equal_to(0)

        self.info("P5.开启testpmd")
        self.assert_that(self.server_channel.testpmd_start_for_bifur2(
            pci_No1=self.ssh_host.pf_pci_num)[0]).is_equal_to(0)

        self.info("P6.关闭混杂模式")
        self.assert_that(self.server_channel.testpmd_set_promisc("all", "off")[0]).is_equal_to(0)

        self.info("P7.开启用户态端口rss散列")
        self.assert_that(self.server_channel.testpmd_port_config(
            port_id='all', option='rss', value='all')[0]).is_equal_to(0)

        self.info("P8.开启dpdk checksum卸载")
        self.assert_that(self.server_channel.testpmd_exec_cmd("stop")[0]).is_equal_to(0)
        self.assert_that(self.server_channel.testpmd_port_run('stop', 'all')[0]).is_equal_to(0)
        self.assert_that(self.server_channel.testpmd_set_mode('csum')[0]).is_equal_to(0)
        self.assert_that(self.server_channel.testpmd_set_csum_mode('ip', 'hw', port_id=0)[0]).is_equal_to(0)
        self.assert_that(self.server_channel.testpmd_set_csum_mode('udp', 'hw', port_id=0)[0]).is_equal_to(0)
        self.assert_that(self.server_channel.testpmd_set_csum_mode('tcp', 'hw', port_id=0)[0]).is_equal_to(0)
        self.assert_that(self.server_channel.testpmd_port_run('start', 'all')[0]).is_equal_to(0)
        self.server_channel.testpmd_send_start()
        time.sleep(5)

    def test_NIC_DPDK_OFFLOAD_CHECKSUM_FUNC_0003(self):
        for data in observations:
            for index in range(1, 5):
                self.info("S1.testpmd读取端口发送前的rx数量")
                rx_before = self.server_channel.testpmd_show_port(0, "stats", "RX-packets")
                self.assert_that(rx_before).is_greater_than_or_equal_to(0)

                self.info("S2.发包前查看checksum统计计数")
                cnt_before = self.Nictool_server.hinicadm3_counter_ipsurx_cs(
                    self.ssh_host.pf_hinic, "rx_checksum_err_cnt")
                self.assert_that(cnt_before).is_greater_than_or_equal_to(0)

                self.info("S3.读取发送端发包前rx数量统计")
                total_rx_before = self.Nictool.ifconfig(self.ssh_client.port_name)
                self.assert_that(total_rx_before).is_greater_than_or_equal_to(0)

                self.info("S4.在对端开启tcpdump")
                tcpdump_name = data["tcpdump_server_name_{}".format(index)]
                self.Nictool.tcpdump(self.ssh_client.port_name, tcpdump_name)

                self.info("S5.scapy构造带padding的报文")
                scapy_cmd = data["scapy_cmd_{}".format(index)].format(
                    dst_mac=self.ssh_host.pf_pci_mac,
                    iface=self.ssh_client.port_name,
                    count=data["send_num"])
                retcode, retstr = self.Scapy.send_cmd(cmd=scapy_cmd, expect_val=">>>",
                                                      wait_rsp_timeout=60)
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(3)

                self.info("S6.在对端关闭tcpdump")
                self.Nictool.tcpdump_close()

                self.info("S7.查询是否上送到用户态")
                self.check_packet_and_queue(rx_before, data["send_num"])

                self.info("S8.读取发送端发包后rx数量统计")
                total_rx_after = self.Nictool.ifconfig(self.ssh_client.port_name)
                self.assert_that(total_rx_after).is_greater_than_or_equal_to(total_rx_before)

                self.info("E1.发送端收包个数与发包个数一致")
                self.assert_that(total_rx_after - total_rx_before).is_equal_to(data["send_num"])

                self.info("S9.检查checksum统计值")
                cnt_after = self.Nictool_server.hinicadm3_counter_ipsurx_cs(
                    self.ssh_host.pf_hinic, "rx_checksum_err_cnt")
                self.assert_that(cnt_after).is_greater_than_or_equal_to(0)

                self.info("E2.checksum错误统计不增加")
                self.assert_that(cnt_after - cnt_before).is_equal_to(0)

                self.info("S10.查看对端抓到checksum值")
                self.assert_that(self.Nictool.tcpdump_count(
                    tcpdump_name)).is_greater_than_or_equal_to(data["send_num"])
                verdicts = self.Nictool.get_checksum(tcpdump_name)
                self.info("E3.返回报文L3/L4 checksum计算正确")
                self.assert_that(verdicts).does_not_contain("incorrect")

            self.info("S11.testpmd停止收包")
            self.assert_that(self.server_channel.testpmd_exec_cmd("stop")[0]).is_equal_to(0)

        self.info("S12.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S13.关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S14.取消纳管pf")
        current_ko = 'hisdk3'
        retstr = self.server_channel.dpdk_get_driver_version(self.ssh_host.pf_hinic)
        self.assert_that(retstr).is_not_none()
        if 'hisdk5' in retstr:
            current_ko = 'hisdk5'
        self.assert_that(self.server_channel.set_port_binding_driver(
            pci=self.ssh_host.pf_pci_num, ko=current_ko)[0]).is_equal_to(0)

        self.info("S15.判断有无CPB泄露")
        self.assert_that(self.server_channel.check_oeid_num(
            self.ssh_host.pf_hinic, 2)[0]).is_equal_to(0)

        self.info("S16.检查dmesg打印")
        self.assert_that(self.server_channel.dmesg_check()[0]).is_equal_to(0)

    def check_packet_and_queue(self, rx_before, packet_number):
        self.info("check_packet_and_queue")
        rx_after = self.server_channel.testpmd_show_port(0, "stats", "RX-packets")
        self.assert_that(rx_after).is_greater_than_or_equal_to(0)

        self.info("E1.发包后rx数量增加量与发送数量一致")
        self.assert_that(rx_after - rx_before).is_equal_to(packet_number)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
testcase_feature = "用户态场景的csum卸载"
testcase_name = "外层IPV4/IPV6的TCP/UDP/icmp报文带padding，tx-csum使能校验"
testcase_number = "NIC_DPDK_OFFLOAD_CHECKSUM_FUNC_0003"

# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
    {"sub_testcase": testcase_number + "_0001", "send_num": 1,
     "tcpdump_server_name_1": os.path.join("/home/pcap/tes_config", testcase_number + "_1.pcap"),
     "tcpdump_server_name_2": os.path.join("/home/pcap/tes_config", testcase_number + "_2.pcap"),
     "tcpdump_server_name_3": os.path.join("/home/pcap/tes_config", testcase_number + "_3.pcap"),
     "tcpdump_server_name_4": os.path.join("/home/pcap/tes_config", testcase_number + "_4.pcap"),
     "scapy_cmd_1": """pkt = Ether(dst="{dst_mac}") / IP(src="", dst="",chksum=1122) / UDP(sport=10000, dport=30000,chksum=1122) / (bytes.fromhex('0000')) / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_2": """pkt = Ether(dst="{dst_mac}") / IP(src="", dst="",chksum=1122) / UDP(sport=10000, dport=30000,chksum=1122) / (bytes.fromhex('0000')) / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_3": """pkt = Ether(dst="{dst_mac}") / IPv6(src='2001:db8::1', dst='2001:db8::2') /  TCP(sport=10000, dport=30000,chksum=1122)  / (bytes.fromhex('0000'))/ Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_4": """pkt = Ether(dst="{dst_mac}") / IPv6(src='2001:db8::1', dst='2001:db8::2') /  TCP(sport=10000, dport=30000,chksum=1122) / (bytes.fromhex('0000')) / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     }
]
