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

# 旧用例 llt_port1/常量：testpmd 被测端口号
PORT_ID = 0
# 旧用例 test_config 中的头部长度常量
ETH_HEADERLEN = 14
IPV6_HEADERLEN = 40
TCP_HEADERLEN = 20


class TestDpdkLltPfMultiProcess001(BaseTestCase):
    """
    description: 普通报文支持eth + ipv6 + tcp规则(BGP报文)添加和删除测试（dip + sip + BGP）
    test_case_name: 普通报文支持eth + ipv6 + tcp规则(BGP报文)添加和删除测试（dip + sip + BGP）
    test_case_number: DPDK_LLT_PF_MULTI_PROCESS001
    version: 1.0
    author: TestMate
    preconditions:
        P1. 环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk-testpmd主进程管理队列0-1，两个从进程分别管理队列2-3，4-5，有预期结果E1
        S2.下发流规则到队列2、队列4，有预期结果E2
        S3.发包，有预期结果E3
    results:
        E1.启动成功
        E2.下发成功
        E3.从进程查询到收到报文
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1. 环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.server_channel2 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.check_num = "rx_q10_*packets"
        # 先清一遍dmesg
        self.server_channel.dmesg_check()
        # 服务端加载驱动,绑定网卡到dpdk
        self.server_channel.dev_down(self.server_channel.int_info.logic)
        retcode, _ = self.server_channel.change_pci_to_igb(self.server_channel.int_info.pci)
        self.assert_that(retcode).is_equal_to(0)
        # 开启scapy
        self.Scapy.run_scapy()


    def test_DPDK_LLT_PF_MULTI_PROCESS001(self):

        for data in observations:
            self.info(f"当前data: {data}")
            self.info("S1.启动dpdk-testpmd主进程管理队列0-1，两个从进程分别管理队列2-3，4-5，有预期结果E1")
            retcode, _ = self.server_channel.testpmd_start_multi(
                pci_No1=self.server_channel.int_info.pci, core="0-1", rxq=6, txq=6,
                num_procs=3, proc_id=0)
            self.assert_that(retcode).is_equal_to(0)

            retcode, _ = self.server_channel1.testpmd_start_multi(
                pci_No1=self.server_channel.int_info.pci, core="2-4", rxq=6, txq=6,
                num_procs=3, proc_id=1)
            self.assert_that(retcode).is_equal_to(0)

            retcode, _ = self.server_channel2.testpmd_start_multi(
                pci_No1=self.server_channel.int_info.pci, core="5-7", rxq=6, txq=6,
                num_procs=3, proc_id=2)
            self.assert_that(retcode).is_equal_to(0)

            retcode, _ = self.server_channel.testpmd_exec_cmd("set fwd {}".format(data["option2"]))

            self.info("E1.设置成功")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.下发流规则到队列2、队列4，有预期结果E2")
            self.assert_that(len(data["hinicadm_table_check_info"])).is_greater_than(0)
            retcode, rule = self.server_channel.flow_create_message_type_rules(
                num="xx", sip='xx',
                dip='xx', message_type=data["message_type"], queue_num=2,
                ip_type="ipv6", src=data["src"])
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(rule).is_not_none()

            retcode, rule = self.server_channel.flow_create_message_type_rules(
                num="xx", sip='xx',
                dip='xx', message_type=data["message_type"], queue_num=4,
                ip_type="ipv6", src=data["src"])
            
            self.info("E2.下发成功")
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(rule).is_not_none()

            self.info("S3.发包，有预期结果E3")
            self.scapy_build_packect()

            # 发送报文
            self.Scapy.send_packets(iface=self.client_channel.int_info.logic, count=data["send_num"])
            time.sleep(2)

            self.info("E3.从进程查询到收到报文")
            # 查询队列2是否接收到报文
            retcode, ret_str = self.server_channel1.testpmd_exec_cmd(
                "show fwd {} {}".format(data["port_stats"], data["PORT_ID"]))
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(ret_str).contains("RX-packets: {}".format(data["send_num"]))

            # 查询队列4是否接收到报文
            retcode, ret_str = self.server_channel2.testpmd_exec_cmd("show fwd {} {}".format(data["port_stats"], data["PORT_ID"]))
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(ret_str).contains("RX-packets: {}".format(data["send_num"]))

            # 关闭testpmd
            self.server_channel2.testpmd_quit()
            time.sleep(2)
            self.server_channel1.testpmd_quit()
            time.sleep(2)
            self.server_channel.testpmd_quit()

            # 检查dmesg打印
            retcode, _ = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to


    def scapy_build_packect(self, data):
        # 设置以太头
        data["eth_header"]["src"] = self.client_channel.int_info.mac
        data["eth_header"]["dst"] = self.server_channel.int_info.mac
        eth_head = self.Scapy.set_eth_header(data["eth_header"])
        self.assert_that(eth_head).contains("Ether")

        # 设置跳变
        dst_list = self.Scapy.set_modifier(first_value=data["first_value"], value_type="ipv6", count=2)
        self.assert_that(len(dst_list)).is_equal_to(2)

        # 设置IPv6层参数
        data["ipv6_header"]["src"] = data["IPv6_srcAddr"]
        data["ipv6_header"]["dst"] = dst_list
        ipv6_head = self.Scapy.set_ipv6_header(data["ipv6_header"])
        self.assert_that(ipv6_head).contains("IPv6")

        # 设置tcp层参数
        data["tcp_header"]["flags"] = "0x0010"
        data["tcp_header"]["sport"] = data["Tcp_sourcePort"]
        data["tcp_header"]["dport"] = data["Tcp_destPort"]
        tcp_head = self.Scapy.set_tcp_header(data["tcp_header"])
        self.assert_that(tcp_head).contains("TCP")

        # 设置data参数
        data_len = data["length"] - ETH_HEADERLEN - IPV6_HEADERLEN - TCP_HEADERLEN
        data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
        self.assert_that(data_head).contains("*")

        # 构造完整报文
        pkt_header1 = [eth_head, ipv6_head, tcp_head, data_head]
        self.assert_that(len(pkt_header1)).is_equal_to(4)
        self.Scapy.constrct_complete_packet(pkt_header1)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1, self.server_channel2,
                        self.client_channel, self.client_channel1):
            channel.testpmd_quit()
        # 网卡切内核态
        self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)(0)
        for channel in (self.server_channel, self.server_channel1, self.server_channel2,
                        self.client_channel, self.client_channel1):
            channel.dpdk_channel_close()

observations = [
    {
        "sub_testcase": "DPDK_LLT_PF_MULTI_PROCESS001_0001", "path": "/home/workspace/tools/",
        "driver1": "uio", "driver2": "igb_uio.ko", "pci": "0000:05:00.0",
        "IPv6_destAddr": "xx", "IPv6_srcAddr": "xx",
        "length": 1514, "first_value": '10:00:00:00:00:00:00:17',
        "extpci": "0000:06:00.0", "option2": "rxonly", "devname": "hinic0",
        "stream_name": "DPDK_NIC_LLT_FDIR_DIP_BGP_01", "Tcp_sourcePort": "179", "Tcp_destPort": "179",
        "send_num": 100, "speed_rate": 20, "time_sleep": 5, "PORT_ID": "all", "port_stats": "stats",
        "eth": "eth2", "num": "8", "Tcp_ControlBits_ackBit": "1", "src": 2,
        "message_type": "tcp dst mask 0xffff dst spec 179", 'queue_num': '15',
        'hinicadm_table_check': ['key_info:dst_port=0xb3', 'key_info:dipv6_key0=0x10',
                                 'key_info:dipv6_key7=0x17', 'dpi action=0xf'],
        'hinicadm_table_check_info': ['key_info:dst_port=0xb3', 'key_info:src_ipv6_key0=0x10',
                                      'key_info:ipv6_flag=0x1', 'key_info:src_ipv6_key7=0x16',
                                      'key_info:dst_ipv6_key0=0x10',
                                      'key_info:dst_ipv6_key7=0x17',
                                      'fdir q_id=0xf'],
        'eth_header': {"src": "", "dst": "ff:ff:ff:ff:ff:ff", "type": "0x86dd"},
        'ipv6_header': {"version": "6", "nh": 6, "plen": 1460},
        "tcp_header": {"flags": "0x0010", "chksum": None, "sport": 179, "dport": 179}
    }
]
