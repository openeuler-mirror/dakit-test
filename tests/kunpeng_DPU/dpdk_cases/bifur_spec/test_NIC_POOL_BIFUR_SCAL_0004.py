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
import random
import re


class TestNicPoolBifurScal0004(BaseTestCase):
    """
    description: 满规格testpmd数验证
    test_case_name: 满规格testpmd数验证
    test_case_number: NIC_POOL_BIFUR_SCAL_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.基于pf0启动3个testpmd实例，各占用8个队列
        S2.关闭混杂模式并开启用户态端口rss散列
        S3.第3个testpmd向port0下发rss规则
        S4.获取pf mac地址，开启scapy并按observations构造报文
        S5.对端打流，校验流量散列到8个队列
        S6.终止所有testpmd
        S7.关闭scapy并检查dmesg打印
    results:
        E1.3个testpmd实例均正常启动
        E2.打流正常，流量散列到8个队列
        E3.dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.启动固件已升级")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.server_channel2 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.使能队列池化流量分叉功能，pf0/pf1各设置16个combined队列与48个预留队列")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 16)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf1_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf1_name, 16)
        self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 48)
        self.server_channel.dev_up(self.ssh_host.pf1_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_SCAL_0004(self):
        for data in observations:
            self.info("S1.pf0开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.1 pf0开启testpmd1")
            retcode, retstr = self.server_channel1.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
                file_prefix='dpdk2', start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.2 pf0开启testpmd2")
            retcode, retstr = self.server_channel2.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
                file_prefix='dpdk3', start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)
            self.info("E1.3个testpmd实例均启动成功")

            self.info("S2.关闭混杂模式")
            retcode, retstr = self.server_channel2.testpmd_exec_cmd("set promisc all off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.1 开启用户态端口rss散列")
            retcode, retstr = self.server_channel2.testpmd_exec_cmd("port config all rss all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.testpmd2向port0下发rss规则")
            retcode, retstr = self.server_channel2.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv4 src is {}  dst is {} / udp src is {} '.format(
                    data["src_ipv4"], data["dst_ipv4"], data["UDP_header"]),
                flow_type='rss', queue_num='0 1 2 3 4 5 6 7')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S4.1 开启scapy")
            self.Scapy.run_scapy()

            self.info("S4.2 设置报文外层Eth层参数")
            data["eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S4.3 设置IPv4层参数")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP(")

            self.info("S4.4 设置data参数")
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data["data_value_len"])
            self.assert_that(data_head).contains("'")

            self.info("S4.5 设置UDP层参数")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP(")

            self.info("S4.6 构造完整报文流%s" % data["stream_name"])
            self.Scapy.constrct_complete_packet([eth_head, ip_head, udp_head, data_head])

            self.info("S5.打流前记录testpmd2的port0口xstats基线")
            retcode, before_stats = self.server_channel2.testpmd_exec_cmd("show port xstats 0")
            self.assert_that(retcode).is_equal_to(0)
            before_counts = {}
            for q, v in re.findall(r"rx_q(\d+)_packets:\s*(\d+)", before_stats):
                before_counts[int(q)] = int(v)
            self.assert_that(len(before_counts)).is_greater_than(0)

            self.info("S5.1 通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(1)

            self.info("S5.2 查询testpmd2的port0口接收与散列情况")
            retcode, after_stats = self.server_channel2.testpmd_exec_cmd("show port xstats 0")
            self.assert_that(retcode).is_equal_to(0)
            after_counts = {}
            for q, v in re.findall(r"rx_q(\d+)_packets:\s*(\d+)", after_stats):
                after_counts[int(q)] = int(v)
            rx_diff = sum(after_counts.values()) - sum(before_counts.values())
            busy_queues = [q for q, v in after_counts.items()
                           if v - before_counts.get(q, 0) > 0]
            self.info("E2.打流前后port0收包差值为%d，命中队列数为%d" % (rx_diff, len(busy_queues)))
            self.assert_that(rx_diff).is_greater_than(0)
            self.assert_that(len(busy_queues)).is_equal_to(8)

            self.info("S6.终止所有testpmd")
            self.Nictool_server.pkill("dpdk-testpmd")
            time.sleep(1)

        self.info("S7.关闭testpmd")
        self.server_channel.testpmd_quit()
        self.server_channel1.testpmd_quit()
        self.server_channel2.testpmd_quit()

        self.info("S7.1 关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S7.2 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E3.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1, self.server_channel2,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "满规格testpmd数验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_SCAL_0004"]
TESTCASE_TOPOLOGY = 11


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "len": 1500, "stream_name": "sip_ipv4",
             "send_percentage": 50, "send_num": 100, "ipv4_flags": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "value_type": "ipv4", "first_value": "",
             'Header': ['ETHERNET2', 'IPv4', 'UDP'],
             "eth_header": {"src": "{}", "dst": "{}", "type": '0x0800'},
             "eth_ipv6_header": {"src": "{}", "dst": "{}", "type": '0x86DD'},
             "ip6_header": {"src": "fe80::d87e:6f49:51f:cdf1", "dst": "fe80::d87e:6f49:51f:cdf7", "proto": 17, "plen": "None", "nh": 17},
             "ip_header": {"src": "", "dst": "", "proto": 17},
             "udp_header": {"sport": 179, "dport": "RandShort()"},
             "data_value_len": 1000,
             "port_stats": "stats",
             "RX_PATTERN": "RX-packets",
             "src_ipv4": "",
             "dst_ipv4": "",
             "dst_ipv6": "fe80::d87e:6f49:51f:cdf7",
             "UDP_header": "179",
             },
        ]
