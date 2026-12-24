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
import re
import time

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT_ID = 0


class TestNicPoolBifurRxFunc0014(BaseTestCase):
    """
    description: 多进程场景，两个testpmd下发不同规则流量隔离验证
    test_case_name: 多进程场景，两个testpmd下发不同规则流量隔离验证
    test_case_number: NIC_POOL_BIFUR_RX_FUNC_0014
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.基于pf0启动两个testpmd，占用8个队列
        S2.testpmd0和testpmd1下发不同规则
        S3.对端给pf0打流均能命中两种规则，报文带跳变
        S4.查看两个testpmd的流量，有预期结果
    results:
        E1.内核态查询规则与配置的一致
        E2.testpmd0和testpmd1有流量上送，散列正常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.启动固件已升级，获取对端服务器与DUT MAC地址")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        # 旧用例 testpmd1 与 testpmd 位于同一台DUT的同一pf0，用独立通道区分
        self.server_channel2 = DpdkChannel(self.server)

        self.port0_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port0_mac).contains(":")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port1_name)
        self.assert_that(self.port1_mac).contains(":")
        self.pf0_pf_mac = self.server_channel.get_mac(self.ssh_host.pf_name)
        self.assert_that(self.pf0_pf_mac).contains(":")
        self.pf1_pf_mac = self.server_channel.get_mac(self.ssh_host.pf1_name)
        self.assert_that(self.pf1_pf_mac).contains(":")

        self.info("P2.使能队列池化流量分叉功能")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(self.ssh_host.pf_name)
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 16)
        self.assert_that(retcode).is_equal_to(0)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_RX_FUNC_0014(self):
        for data in observations:
            self.info("S1.开启testpmd0，占用8个队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.1关闭混杂模式并开启用户态端口rss散列")
            retcode, retstr = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_port_config(
                option="rss", value="all", port_id="all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.2开启testpmd1，占用8个队列")
            retcode, retstr = self.server_channel2.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
                start=False, file_prefix='dpdk2')
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.3关闭混杂模式并开启用户态端口rss散列")
            retcode, retstr = self.server_channel2.testpmd_set_promisc("all", "off")
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel2.testpmd_port_config(
                option="rss", value="all", port_id="all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.1.testpmd0下发rss规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv4 src is {} dst is {} / udp src is {} '.format(
                    data["src_ipv4"], data["dst_ipv4"], data["UDP_header"]),
                flow_type="rss", queue_num="0 1 2 3 4 5 6 7")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.2.testpmd1下发fdir规则")
            retcode, retstr = self.server_channel2.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv6 dst is {} / udp src is {} '.format(
                    data["dst_ipv6"], data["UDP_header"]),
                flow_type="fdir", queue_num="3")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.1获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, "info", "MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S3.2开启scapy并设置ipv4报文外层Eth层参数")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.port0_mac
            data["eth_header"]["dst"] = self.pf0_pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S3.3设置IPv4层参数")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")

            self.info("S3.4设置UDP层参数")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP")

            self.info("S3.5设置data参数")
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), 1000)
            self.assert_that(data_head).is_not_none()

            self.info("S3.6构造完整ipv4报文流")
            pkt_header = [eth_head, ip_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S3.7.testpmd0开启start")
            self.server_channel.testpmd_send_start()

            self.info("S3.8.testpmd1开启start")
            self.server_channel2.testpmd_send_start()
            time.sleep(3)

            self.info("S3.9通过scapy发送ipv4报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S4.1设置ipv6报文外层Eth层参数")
            data["eth_ipv6_header"]["src"] = self.port0_mac
            data["eth_ipv6_header"]["dst"] = self.pf0_pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_ipv6_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S4.2设置IPv6层参数")
            ipv6_head = self.Scapy.set_ipv6_header(data["ip6_header"])
            self.assert_that(ipv6_head).contains("IPv6")

            self.info("S4.3构造完整ipv6报文流")
            pkt_header = [eth_head, ipv6_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S4.4通过scapy发送ipv6报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(1)

            self.info("S4.5查询testpmd0用户态是否有报文接收,散列")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show fwd stats all")
            self.assert_that(retcode).is_equal_to(0)
            matched = re.findall(data["RX_PATTERN"], retstr)
            self.assert_that(len(matched)).is_equal_to(10)

            self.info("S4.6查询testpmd1用户态是否有报文接收,散列")
            retcode, retstr = self.server_channel2.testpmd_exec_cmd("show fwd stats all")
            self.assert_that(retcode).is_equal_to(0)
            matched = re.findall(data["RX_PATTERN"], retstr)
            self.assert_that(len(matched)).is_equal_to(3)
            self.info("E2.testpmd0和testpmd1有流量上送，散列正常")

        self.info("S5.退出scapy")
        self.Scapy.exit_scapy()

        self.info("S6.关闭两个testpmd")
        self.server_channel.testpmd_quit()
        self.server_channel2.testpmd_quit()

        self.info("S7.检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.server_channel2,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "多进程场景，两个testpmd下发不同规则流量隔离验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RX_FUNC_0014"]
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
             "ip_header": {"src": "", "dst": "", "proto": 17},
             "ip6_header": {"src": "fe80::d87e:6f49:51f:cdf1", "dst": "fe80::d87e:6f49:51f:cdf7", "proto": 17, "plen": "None", "nh": 17},
             "udp_header": {"sport": 179, "dport": "RandShort()"},
             "data_value_len": 1500 - 14 - 20 - 8,
             "port_stats": "stats",
             "RX_PATTERN": "RX-packets",
             "src_ipv4": "",
             "dst_ipv4": "",
             "dst_ipv6": "fe80::d87e:6f49:51f:cdf7",
             "UDP_header": "179",
             },
        ]
