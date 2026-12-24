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


class TestNicPoolBifurRxFunc0005(BaseTestCase):
    """
    description: 非bond场景下，同一个testpmd，pf0和pf1下发相同规则未使能流量隔离验证
    test_case_name: 非bond场景下，同一个testpmd，pf0和pf1下发相同规则未使能流量隔离验证
    test_case_number: NIC_POOL_BIFUR_RX_FUNC_0005
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.基于pf0、pf1启动一个testpmd，占用8个队列
        S2.testpmd向port0下发规则
        S3.testpmd向port1下发规则
        S4.对端分别给pf0和pf1打流，报文带跳变，不命中mac
        S5.查看用户态pf0的流量，有预期结果
        S6.对端给pf1打流
        S7.查看用户态pf1的流量，有预期结果
        S8.删除pf0下发的规则
        S9.重启testpmd转发
        S10.通过scapy再次发送报文
        S11.查看用户态pf0的流量，有预期结果
    results:
        E1.pf0和pf1的流量分别上送到各自的队列上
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

        self.port0_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port0_mac).contains(":")
        self.port1_mac = self.client_channel.get_mac(self.ssh_client.port1_name)
        self.assert_that(self.port1_mac).contains(":")
        self.pf0_pf_mac = self.server_channel.get_mac(self.ssh_host.pf_name)
        self.assert_that(self.pf0_pf_mac).contains(":")
        self.pf1_pf_mac = self.server_channel.get_mac(self.ssh_host.pf1_name)
        self.assert_that(self.pf1_pf_mac).contains(":")

        self.info("P2.使能pf0队列池化流量分叉功能")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 16)
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.assert_that(retstr).is_not_none()

        self.info("P3.使能pf1队列池化流量分叉功能并设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 0)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf1_name, 16)
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 48)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_RX_FUNC_0005(self):
        for data in observations:
            self.info("S1.基于pf0、pf1启动testpmd，占用8个队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num,
                rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.1关闭混杂模式")
            retcode, retstr = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.2开启用户态端口rss散列")
            retcode, retstr = self.server_channel.testpmd_port_config(
                option="rss", value="all", port_id="all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.testpmd向port0下发规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv4 src is {} dst is {} / udp src is {} '.format(
                    data["src_ipv4"], data["dst_ipv4"], data["UDP_header"]),
                flow_type="rss", queue_num="0 2 4 6")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.testpmd向port1下发规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=1,
                num='ipv4 src is {} dst is {} / udp src is {} '.format(
                    data["src_ipv4"], data["dst_ipv4"], data["UDP_header"]),
                flow_type="rss", queue_num="1 3 5 7")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.1获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(PORT_ID, "info", "MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S4.2开启scapy并设置报文外层Eth层参数")
            self.Scapy.run_scapy()
            data["eth_header"]["src"] = self.port0_mac
            data["eth_header"]["dst"] = self.pf0_pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S4.3设置IPv4层参数")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")

            self.info("S4.4设置UDP层参数")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP")

            self.info("S4.5设置data参数")
            data_len = data["data_value_len"]
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
            self.assert_that(data_head).is_not_none()

            self.info("S4.6构造完整报文流")
            pkt_header = [eth_head, ip_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S4.7通过scapy向pf0发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(1)

            self.info("S5.查询用户态testpmd的port0是否有对应报文接收")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show fwd stats all")
            self.assert_that(retcode).is_equal_to(0)
            matched = re.findall(data["RX_PATTERN"], retstr)
            self.assert_that(len(matched)).is_equal_to(11)

            self.info("S6.1设置发往pf1的报文外层Eth层参数")
            data["eth_header"]["src"] = self.port1_mac
            data["eth_header"]["dst"] = self.pf1_pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S6.2构造完整报文流")
            pkt_header = [eth_head, ip_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S6.3通过scapy向pf1发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port1_name, count=data["send_num"])

            self.info("S7.查询用户态testpmd的port1是否有对应报文接收,并散列")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show fwd stats all")
            self.assert_that(retcode).is_equal_to(0)
            matched = re.findall(data["RX_PATTERN"], retstr)
            self.assert_that(len(matched)).is_equal_to(19)

            self.info("S8.删除port0下发的规则")
            retcode, retstr = self.server_channel.testpmd_flow_flush(port_id=0)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S9.重启testpmd转发")
            self.server_channel.testpmd_send_stop()
            self.server_channel.testpmd_send_start()
            time.sleep(3)

            self.info("S10.通过scapy再次发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            self.Scapy.send_packets(iface=self.ssh_client.port1_name, count=data["send_num"])
            time.sleep(1)

            self.info("S11.查询用户态testpmd的port0是否有对应报文接收并散列")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("show fwd stats all")
            self.assert_that(retcode).is_equal_to(0)
            matched = re.findall(data["RX_PATTERN"], retstr)
            self.assert_that(len(matched)).is_equal_to(11)
            self.info("E1.pf0和pf1的流量分别上送到各自的队列上")

        self.info("S12.退出scapy")
        self.Scapy.exit_scapy()

        self.info("S13.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S14.检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "非bond场景下，同一个testpmd，pf0和pf1下发相同规则未使能流量隔离验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RX_FUNC_0005"]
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
