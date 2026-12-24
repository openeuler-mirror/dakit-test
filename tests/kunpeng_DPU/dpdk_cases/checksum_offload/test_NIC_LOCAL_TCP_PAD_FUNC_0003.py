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


class TestNicLocalTcpPadFunc0003(BaseTestCase):
    """
    description: 外层IPV4/IPV6的TCP/UDP/sctp/icmp报文tx-csum使能校验
    test_case_name: 外层IPV4/IPV6的TCP/UDP/sctp/icmp报文tx-csum使能校验
    test_case_number: NIC_LOCAL_TCP_PAD_FUNC_0003
    version: 1.0
    author: TestMate
    preconditions:
        P1.驱动固件已升级
        P2.使用同一个pf生成两个vf，一个纳管到用户态，一个在内核态
        P3.设置vlan id：
            ip link set enp129s0f0 vf 0 vlan 3802
            ip link set enp129s0f0 vf 1 vlan 3802
        P4.DPDK使能内外层checksum：
            set fwd csum / csum set ip|udp|tcp|outer-ip|outer-udp hw 0 / csum parse-tunnel on 0
    steps:
        S1.生成两个VF，VF0切用户态由testpmd纳管，VF1保持内核态
        S2.开启tx-csum卸载，设置csum转发模式并启动testpmd收发
        S3.VF1使用scapy分别构造外层IPv4的ICMP/UDP报文与外层IPv6的TCP报文，将checksum构造为错误值后发送到DPDK纳管的VF0 mac
        S4.使用tcpdump抓取DPDK返回的报文，检查checksum是否被重新计算正确
        S5.统计testpmd收包数、发送端收包数与设备checksum错误计数
    results:
        E1.发送报文正常，testpmd收包数与发送数一致
        E2.发送端收到的报文数与发送数一致
        E3.设备checksum错误计数前后差值为0
        E4.返回报文的checksum值计算正确（无incorrect）
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.驱动固件已升级，网卡初始化，网络通信正常")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)
        # 内交换场景：VF1 与 testpmd 纳管的 VF0 在同一 PF 上，scapy 需在 DUT 侧单独会话执行
        self.server_channel2 = DpdkChannel(self.server)

        self.Scapy = Scapy(self.client_channel)
        self.Scapy_server = Scapy(self.server_channel2)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.确认网口与驱动信息可用")
        self.assert_that(self.ssh_host.pf_name).is_not_none()
        self.assert_that(self.ssh_host.pf_hinic).is_not_none()

    def test_NIC_LOCAL_TCP_PAD_FUNC_0003(self):
        for data in observations:
            vf1_name = "{}v1".format(self.ssh_host.pf_name)

            self.info("S1.生成两个VF，识别新增VF的BDF号")
            self.server_channel.management_vf(self.ssh_host.pf_name, 0)
            ret_str1 = self.server_channel.dpdk_send_recv("lspci")
            self.server_channel.management_vf(self.ssh_host.pf_name, 2)
            ret_str2 = self.server_channel.dpdk_send_recv("lspci")
            self.assert_that(ret_str2).is_not_none()
            bdfs_ret1 = set(line.split()[0] for line in ret_str1.split("\n") if line.strip())
            bdfs_ret2 = set(line.split()[0] for line in ret_str2.split("\n") if line.strip())
            bdf_list = sorted(bdfs_ret2 - bdfs_ret1)
            self.assert_that(len(bdf_list)).is_greater_than_or_equal_to(2)
            pcie_vf0 = bdf_list[0]

            self.info("S1.1获取VF1的mac地址")
            vf1_mac = self.server_channel.get_mac(vf1_name)
            self.assert_that(vf1_mac).contains(":")

            self.info("S1.2VFO的PCI切用户态")
            ret = self.server_channel.change_pci_to_igb(pcie_vf0)
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S1.3启动testpmd纳管VF0")
            retcode, _ = self.server_channel.testpmd_start_for_bifur2(
                pci_No1=pcie_vf0, start=False)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.关闭混杂模式，开启用户态端口rss散列")
            ret = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_port_config("rss", "all")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S2.1停止收包并开启dpdk checksum卸载")
            self.server_channel.testpmd_send_stop()
            ret = self.server_channel.testpmd_port_run("stop", "all")
            self.assert_that(ret[0]).is_equal_to(0)
            ret = self.server_channel.testpmd_set_mode("csum")
            self.assert_that(ret[0]).is_equal_to(0)
            for csum_type in data["csum_type_list"]:
                ret = self.server_channel.testpmd_set_csum_mode(csum_type, "hw", 0)
                self.assert_that(ret[0]).is_equal_to(0)

            self.info("S2.2启动端口与收发")
            ret = self.server_channel.testpmd_port_run("start", "all")
            self.assert_that(ret[0]).is_equal_to(0)
            self.server_channel.testpmd_send_start()
            time.sleep(5)

            self.info("S2.3获取VF0的mac地址")
            vf0_mac = self.server_channel.testpmd_show_port(0, "info", "MAC address")
            self.assert_that(vf0_mac).contains(":")

            self.info("S3.本端开启scapy")
            retcode, _ = self.Scapy_server.run_scapy()
            self.assert_that(retcode).is_equal_to(0)

            for i in range(1, data["loop_num"] + 1):
                self.info("S3.%d testpmd读取发送前的rx数量" % i)
                rx_before = self.server_channel.testpmd_show_port(0, "stats", "RX-packets")
                self.assert_that(rx_before).is_greater_than_or_equal_to(0)

                self.info("S3.%d.1 发包前查看checksum统计计数" % i)
                cs_before = self.Nictool_server.hinicadm3_counter_ipsurx_cs(
                    self.ssh_host.pf_hinic, "rx_checksum_err_cnt")
                self.assert_that(cs_before).is_greater_than_or_equal_to(0)

                self.info("S3.%d.2 读取发送端发包前的rx数量统计" % i)
                total_rx_before = self.Nictool_server.ifconfig(self.ssh_host.pf_name)
                self.assert_that(total_rx_before).is_greater_than_or_equal_to(0)

                self.info("S3.%d.3 在本端开启tcpdump" % i)
                pcap_name = data["tcpdump_server_name_{}".format(i)]
                self.Nictool_server.tcpdump(self.ssh_host.pf_name, pcap_name)
                time.sleep(1)

                self.info("S3.%d.4 scapy构造报文并发送" % i)
                scapy_cmd = data["scapy_cmd_{}".format(i)].format(
                    dst_mac=vf0_mac, iface=vf1_name, count=data["send_num"])
                retcode, _ = self.Scapy_server.send_cmd(cmd=scapy_cmd, wait_rsp_timeout=60)
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(3)

                self.info("S4.%d 关闭tcpdump，查询报文是否上送到用户态" % i)
                self.Nictool_server.tcpdump_close()
                time.sleep(1)
                rx_after = self.server_channel.testpmd_show_port(0, "stats", "RX-packets")
                self.info("E1.发送报文正常，testpmd收包数与发送数一致")
                self.assert_that(rx_after - rx_before).is_equal_to(data["send_num"])

                self.info("S5.%d 读取发送端发包后的rx数量统计" % i)
                total_rx_after = self.Nictool_server.ifconfig(self.ssh_host.pf_name)
                self.info("E2.发送端收到的报文数与发送数一致")
                self.assert_that(total_rx_after - total_rx_before).is_equal_to(
                    data["send_num"] * data["rx_scaling"])

                self.info("S5.%d.1 检查checksum统计值" % i)
                cs_after = self.Nictool_server.hinicadm3_counter_ipsurx_cs(
                    self.ssh_host.pf_hinic, "rx_checksum_err_cnt")
                self.info("E3.设备checksum错误计数前后差值为0")
                self.assert_that(cs_after - cs_before).is_equal_to(0)

                self.info("S5.%d.2 查看抓包报文的checksum值" % i)
                self.assert_that(self.Nictool_server.tcpdump_count(
                    pcap_name)).is_greater_than_or_equal_to(data["send_num"])
                verdicts = self.Nictool_server.get_checksum(pcap_name)
                self.info("E4.返回报文checksum计算正确")
                self.assert_that(len(verdicts)).is_greater_than(0)
                self.assert_that(
                    "incorrect" in [str(item).lower() for item in verdicts]).is_false()

            self.info("S6.testpmd停止收包")
            self.server_channel.testpmd_send_stop()

            self.info("S7.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S8.关闭scapy")
            self.Scapy_server.exit_scapy()

            self.info("S9.取消纳管VF0")
            self.assert_that(self.server_channel.set_port_binding_driver(
                pci=pcie_vf0, ko='hisdk3')[0]).is_equal_to(0)

            self.info("S10.判断有无CPB泄露")
            ret = self.server_channel.check_oeid_num(self.ssh_host.pf_hinic, 2, "")
            self.assert_that(ret[0]).is_equal_to(0)

            self.info("S11.检查dmesg打印")
            ret = self.server_channel.dmesg_check()
            self.assert_that(ret[0]).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1, self.server_channel2,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "NIC_LOCAL_TCP_PAD_FUNC_0003_0001", "send_num": 1,
     "loop_num": 4, "rx_scaling": 1,
     "csum_type_list": ["ip", "udp", "tcp"],
     "tcpdump_server_name_1": r"/home/pcap/tes_config/NIC_LOCAL_TCP_PAD_FUNC_0003_1.pcap",
     "tcpdump_server_name_2": r"/home/pcap/tes_config/NIC_LOCAL_TCP_PAD_FUNC_0003_2.pcap",
     "tcpdump_server_name_3": r"/home/pcap/tes_config/NIC_LOCAL_TCP_PAD_FUNC_0003_3.pcap",
     "tcpdump_server_name_4": r"/home/pcap/tes_config/NIC_LOCAL_TCP_PAD_FUNC_0003_4.pcap",
     "scapy_cmd_1": """pkt = Ether(dst="{dst_mac}") / IP(src="", dst="",chksum=0) / ICMP() / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_2": """pkt = Ether(dst="{dst_mac}") / IP(src="", dst="",chksum=0) / UDP(sport=10000, dport=30000,chksum=0)  / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_3": """pkt = Ether(dst="{dst_mac}") / IPv6(src='2001:db8::1', dst='2001:db8::2') /  TCP(sport=10000, dport=30000,chksum=0)  / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     "scapy_cmd_4": """pkt = Ether(dst="{dst_mac}") / IPv6(src='2001:db8::1', dst='2001:db8::2') /  TCP(sport=10000, dport=30000,chksum=0)  / Raw(load='1' * 1000)
sendp(pkt, iface='{iface}', count={count})
""",
     }
]
