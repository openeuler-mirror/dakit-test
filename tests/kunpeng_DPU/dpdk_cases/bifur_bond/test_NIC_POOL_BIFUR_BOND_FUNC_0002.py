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


class TestNicPoolBifurBondFunc0002(BaseTestCase):
    """
    description: 组bond场景，不同pf下发规则，RX流量命中规则验证
    test_case_name: 组bond场景，不同pf下发规则，RX流量命中规则验证
    test_case_number: NIC_POOL_BIFUR_BOND_FUNC_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.pf0和pf1组bond
        S2.基于pf0、pf1启动testpmd，占用8个队列
        S3.关闭混杂模式并开启用户态端口rss散列
        S4.用户态pf0下发fdir规则，用户态pf1下发rss规则
        S5.获取pf mac地址，开启scapy
        S6.对端给pf0打ipv6流量，报文带跳变
        S7.查询用户态pf0的流量是否命中队列3
        S8.对端给pf1打ipv4流量，报文带跳变
        S9.查询用户态pf1的流量是否散列到8个队列
        S10.关闭testpmd与scapy，解除bond并检查dmesg打印
    results:
        E1.pf0的流量命中fdir规则上送到队列3
        E2.pf1的流量散列到8个队列上
        E3.testpmd正常退出、bond解除、dmesg无异常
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
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.使能队列池化流量分叉功能")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf1_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf1_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf1_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf1_name)

        self.info("P3.设置预留队列，查询队列信息")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_BOND_FUNC_0002(self):
        self.info("S1.pf0和pf1组bond")
        self.server_channel.dpdk_send_recv("ip link delete bond0")
        ret = self.server_channel.dpdk_send_recv("ip link set dev {} down".format(self.ssh_host.pf_name))
        self.assert_that(ret).is_not_none()
        ret = self.server_channel.dpdk_send_recv("ip link set dev {} down".format(self.ssh_host.pf1_name))
        self.assert_that(ret).is_not_none()
        ret = self.server_channel.dpdk_send_recv("modprobe bonding")
        self.assert_that(ret).is_not_none()
        ret = self.server_channel.dpdk_send_recv("ip link add bond0 type bond mode 2 miimon 100")
        self.assert_that(ret).does_not_contain("Error")
        ret = self.server_channel.dpdk_send_recv("ip link set {} master bond0".format(self.ssh_host.pf_name))
        self.assert_that(ret).does_not_contain("Device not found")
        ret = self.server_channel.dpdk_send_recv("ip link set {} master bond0".format(self.ssh_host.pf1_name))
        self.assert_that(ret).does_not_contain("Device not found")
        ret = self.server_channel.dpdk_send_recv("ip link set dev bond0 up")
        self.assert_that(ret).is_not_none()

        for data in observations:
            self.info("S2.开启testpmd0，基于pf0、pf1占用8个队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num,
                rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S3.关闭混杂模式")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("set promisc all off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.1 开启用户态端口rss散列")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("port config all rss all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.testpmd向port0下发fdir规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv6 dst is {} / udp src is {} '.format(data["dst_ipv6"], data["UDP_header"]),
                flow_type='fdir', queue_num='3')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.1 testpmd向port1下发rss规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=1,
                num='ipv4 src is {}  dst is {} / udp src is {} '.format(
                    data["src_ipv4"], data["dst_ipv4"], data["UDP_header"]),
                flow_type='rss', queue_num='0 1 2 3 4 5 6 7')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S5.1 开启scapy")
            self.Scapy.run_scapy()

            self.info("S5.2 设置ipv6报文外层Eth层参数")
            data["eth_ipv6_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_ipv6_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_ipv6_head = self.Scapy.set_eth_header(data["eth_ipv6_header"])
            self.assert_that(eth_ipv6_head).contains("Ether")

            self.info("S5.3 设置IPv6层参数")
            ipv6_head = self.Scapy.set_ipv6_header(data["ip6_header"])
            self.assert_that(ipv6_head).contains("IPv6(")

            self.info("S5.4 设置UDP层参数")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP(")

            self.info("S5.5 设置data参数")
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data["data_value_len"])
            self.assert_that(data_head).contains("'")

            self.info("S6.构造完整ipv6报文流%s" % data["stream_name"])
            self.Scapy.constrct_complete_packet([eth_ipv6_head, ipv6_head, udp_head, data_head])

            self.info("S6.1 打流前记录用户态pf0口xstats基线")
            retcode, before0 = self.server_channel.testpmd_exec_cmd("show port xstats 0")
            self.assert_that(retcode).is_equal_to(0)
            before0_counts = {}
            for q, v in re.findall(r"rx_q(\d+)_packets:\s+(\d+)", before0):
                before0_counts[int(q)] = int(v)
            self.assert_that(len(before0_counts)).is_greater_than(0)

            self.info("S6.2 通过scapy向pf0发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])
            time.sleep(1)

            self.info("S7.查询用户态pf0口流量是否命中队列3")
            retcode, after0 = self.server_channel.testpmd_exec_cmd("show port xstats 0")
            self.assert_that(retcode).is_equal_to(0)
            after0_counts = {}
            for q, v in re.findall(r"rx_q(\d+)_packets:\s+(\d+)", after0):
                after0_counts[int(q)] = int(v)
            q3_diff = after0_counts.get(3, 0) - before0_counts.get(3, 0)
            total0_diff = sum(after0_counts.values()) - sum(before0_counts.values())
            self.info("E1.pf0口队列3收包差值为%d，总收包差值为%d" % (q3_diff, total0_diff))
            self.assert_that(total0_diff).is_greater_than(0)
            self.assert_that(q3_diff).is_equal_to(total0_diff)

            self.info("S7.1 设置ipv4报文外层Eth层参数")
            data["eth_header"]["src"] = self.ssh_client.port1_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S7.2 设置IPv4层参数")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP(")

            self.info("S7.3 设置data参数")
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data["data_value_len"])
            self.assert_that(data_head).contains("'")

            self.info("S8.构造完整ipv4报文流%s" % data["stream_name"])
            self.Scapy.constrct_complete_packet([eth_head, ip_head, udp_head, data_head])

            self.info("S8.1 打流前记录用户态pf1口xstats基线")
            retcode, before1 = self.server_channel.testpmd_exec_cmd("show port xstats 1")
            self.assert_that(retcode).is_equal_to(0)
            before1_counts = {}
            for q, v in re.findall(r"rx_q(\d+)_packets:\s*(\d+)", before1):
                before1_counts[int(q)] = int(v)
            self.assert_that(len(before1_counts)).is_greater_than(0)

            self.info("S8.2 通过scapy向pf1发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port1_name, count=data["send_num"])
            time.sleep(1)

            self.info("S9.查询用户态pf1口流量散列情况")
            retcode, after1 = self.server_channel.testpmd_exec_cmd("show port xstats 1")
            self.assert_that(retcode).is_equal_to(0)
            after1_counts = {}
            for q, v in re.findall(r"rx_q(\d+)_packets:\s*(\d+)", after1):
                after1_counts[int(q)] = int(v)
            total1_diff = sum(after1_counts.values()) - sum(before1_counts.values())
            busy1 = [q for q, v in after1_counts.items()
                     if v - before1_counts.get(q, 0) > 0]
            self.info("E2.pf1口收包差值为%d，命中队列数为%d" % (total1_diff, len(busy1)))
            self.assert_that(total1_diff).is_greater_than(0)
            self.assert_that(len(busy1)).is_equal_to(8)

            self.info("S10.关闭testpmd")
            self.server_channel.testpmd_quit()

        self.info("S10.1 关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S10.2 解除bond")
        ret = self.server_channel.dpdk_send_recv("ip link set dev bond0 down")
        self.assert_that(ret).is_not_none()
        ret = self.server_channel.dpdk_send_recv("ip link set {} nomaster".format(self.ssh_host.pf_name))
        self.assert_that(ret).does_not_contain("Device not found")
        ret = self.server_channel.dpdk_send_recv("ip link set {} nomaster".format(self.ssh_host.pf1_name))
        self.assert_that(ret).does_not_contain("Device not found")
        self.server_channel.dpdk_send_recv("ip link delete bond0")
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.server_channel.dev_up(self.ssh_host.pf1_name)

        self.info("S10.3 检查dmesg打印")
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
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_BOND_FUNC_0002"]


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "len": 1500, "stream_name": "sip_ipv4",
             "send_percentage": 50, "send_num": 100, "ipv4_flags": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "value_type": "ipv4", "first_value": "",
             'Header': ['ETHERNET2', 'IPv4', 'UDP'],
             "eth_header": {"src": "", "dst": "", "type": '0x0800'},
             "eth_ipv6_header": {"src": "", "dst": "", "type": '0x86DD'},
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
