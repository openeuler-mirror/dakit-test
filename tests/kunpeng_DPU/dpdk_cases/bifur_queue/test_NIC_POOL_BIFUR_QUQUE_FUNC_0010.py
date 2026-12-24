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


class TestNicPoolBifurQuqueFunc0010(BaseTestCase):
    """
    description: 用户态队列启停验证
    test_case_name: 用户态队列启停验证
    test_case_number: NIC_POOL_BIFUR_QUQUE_FUNC_0010
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.启动testpmd，关闭混杂模式并开启RSS散列
        S2.添加规则，可RSS散列到队列0-7
        S3.设置队列0的状态为stop，并查询队列状态
        S4.对端打流后查询队列0收包情况
        S5.设置队列0的状态为start，并查询队列状态
        S6.对端再次打流后查询队列0收包情况
        S7.关闭testpmd和scapy并检查dmesg
    results:
        E1.队列启停成功，队列0状态为stopped
        E2.队列0收不到报文，报文被散列到其它队列，端口总收包数增加
        E3.队列启停成功，队列0状态为started
        E4.队列0可以接收报文
        E5.dmesg无异常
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

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

        self.port0_mac = self.client_channel.get_mac(self.ssh_client.port_name)
        self.assert_that(self.port0_mac).contains(":")

    def test_NIC_POOL_BIFUR_QUQUE_FUNC_0010(self):
        for data in observations:
            self.info("S1.pf0开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S1.1 关闭混杂模式")
            retcode, retstr = self.server_channel.testpmd_set_promisc("all", "off")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.2 开启用户态端口rss散列")
            retcode, retstr = self.server_channel.testpmd_port_config(
                "rss", "all", port_id="all")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.3 查询收包前队列0与端口的收包统计")
            retcode, rxq0_list = self.server_channel.testpmd_show_fwd(
                "all", data["port_stats"], data["rx_q0"])
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(len(rxq0_list)).is_greater_than(0)
            rxq0_before = int(rxq0_list[0])
            rx_total_before = self.server_channel.testpmd_show_port(
                0, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_total_before).is_greater_than_or_equal_to(0)

            self.info("S2.testpmd停止收包")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("stop")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.关闭0队列并查询队列状态")
            retcode, retstr = self.server_channel.testpmd_queue_port(
                "0", "rxq", "0", "stop")
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_queue_info(
                "rxq", 0, 0, "Rx queue state: stopped")
            self.info("E1.队列0启停设置成功，状态为stopped")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S3.1 testpmd向port0下发RSS散列规则")
            retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                port_id=0,
                num='ipv4 src is {}  dst is {} / udp src is {} '.format(
                    data["src_ipv4"], data["dst_ipv4"], data["UDP_header"]),
                flow_type='rss', queue_num='0 1 2 3 4 5 6 7')
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.获取pf mac地址并开启scapy")
            pf_mac = self.server_channel.testpmd_show_port(0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")
            self.Scapy.run_scapy()

            self.info("S4.1 设置报文外层Eth层参数")
            data["eth_header"]["src"] = self.port0_mac
            data["eth_header"]["dst"] = pf_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S4.2 设置IPv4层参数")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP")

            self.info("S4.3 设置data参数")
            data_head = self.Scapy.set_data_value(
                str(random.randint(0, 9)), data["data_value_len"])
            self.assert_that(data_head).contains("*")

            self.info("S4.4 设置UDP层参数")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP")

            self.info("S4.5 构造完整报文流%s" % data["stream_name"])
            pkt_header = [eth_head, ip_head, udp_head, data_head]
            self.assert_that(len(pkt_header)).is_equal_to(4)
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S4.6 通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])
            time.sleep(1)

            self.info("S5.查询队列0在stop状态下的收包统计")
            retcode, rxq0_stopped_list = self.server_channel.testpmd_show_fwd(
                "all", data["port_stats"], data["rx_q0"])
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(len(rxq0_stopped_list)).is_greater_than(0)
            rxq0_stopped = int(rxq0_stopped_list[0])
            self.info("E2.队列0停止前后收包数差值为%d" % (rxq0_stopped - rxq0_before))
            self.assert_that(rxq0_stopped - rxq0_before).is_equal_to(0)

            self.info("S6.testpmd停止收包")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("stop")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S7.开启0队列并查询队列状态")
            retcode, retstr = self.server_channel.testpmd_queue_port(
                "0", "rxq", "0", "start")
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_queue_info(
                "rxq", 0, 0, "Rx queue state: started")
            self.info("E3.队列0启停设置成功，状态为started")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S8.testpmd开始收包")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("start")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S9.通过scapy再次发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name,
                                    count=data["send_num"])
            time.sleep(1)

            self.info("S10.查询队列0与端口的收包统计")
            retcode, rxq0_started_list = self.server_channel.testpmd_show_fwd(
                "all", data["port_stats"], data["rx_q0"])
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(len(rxq0_started_list)).is_greater_than(0)
            rxq0_started = int(rxq0_started_list[0])
            rx_total_after = self.server_channel.testpmd_show_port(
                0, data["port_stats"], data["RX_PATTERN"])
            self.info("E4.队列0恢复前后收包数差值为%d，端口总收包数差值为%d"
                      % (rxq0_started - rxq0_stopped, rx_total_after - rx_total_before))
            self.assert_that(rxq0_started - rxq0_stopped).is_greater_than(0)
            self.assert_that(rx_total_after - rx_total_before).is_greater_than(0)

            self.info("S11.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S12.关闭scapy")
            self.Scapy.exit_scapy()

        self.info("S12.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E5.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "用户态队列启停验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_QUQUE_FUNC_0010"]
TESTCASE_TOPOLOGY = 0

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
