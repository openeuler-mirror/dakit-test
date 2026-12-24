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


class TestDpdkQpoolCheck0001(BaseTestCase):
    """
    description: 队列池化模式下反复增删RSS规则不会出现异常
    test_case_name: 队列池化模式下反复增删RSS规则不会出现异常
    test_case_number: DPDK_QPOOL_CHECK_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.下发规则
        S2.查询所有规则
        hinicadm3 table -i hinic0 -t 16 -x <function_id>
        S3.flow flush 0删除所有流表
        S4.再次查询所有规则，有预期结果
        S5.再次下发流表并查询，有预期结果
    results:
        E1.规则下发成功
        E2.查询规则无异常
        E3.规则已清除
        E4.无残留流表
        E5.所有信息包括队列与配置的一致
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

        self.info("P2.使能分流开关和流量隔离")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()

    def test_DPDK_QPOOL_CHECK_0001(self):
        for data in observations:
            self.info("S1.开启testpmd，队列池化模式下分配8个收发队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.重复流表下发和清除")
            for j in range(20):
                for i in range(1, 11):
                    self.server_channel.flow_create_rss_message_type_rules(
                        port_id=0,
                        num='ipv4 src is 192.168.1.{} / udp src is {} '.format(
                            i, data["UDP_header"]),
                        flow_type='rss', queue_num='0 1 2 3')
                for i in range(0, 10):
                    self.server_channel.flow_del_message_type_rules(port_id=0, value='{}'.format(i))
            self.info("E1.20轮规则增删执行完成")

            self.info("S3.查询所有规则，验证没有残留流表")
            retcode, retstr = self.server_channel.testpmd_flow_list(0)
            self.assert_that(retcode).is_equal_to(0)
            self.assert_that(retstr).is_not_none()
            residual_rules = retstr.count("=>")
            self.info("E3.残留流表数量为%d" % residual_rules)
            self.assert_that(residual_rules).is_equal_to(0)

            self.info("S4.再次下发流表")
            create_retcodes = []
            for i in range(1, 11):
                retcode, retstr = self.server_channel.flow_create_rss_message_type_rules(
                    port_id=0,
                    num='ipv4 src is 192.168.1.{} / udp src is {} '.format(
                        i, data["UDP_header"]),
                    flow_type='rss', queue_num='0 1 2 3')
                create_retcodes.append(retcode)
                self.assert_that(retcode).is_equal_to(0)
            self.info("E1.再次下发流表10条，全部返回0")

            self.info("S4.1 再次查询所有规则")
            retcode, retstr = self.server_channel.testpmd_flow_list(0)
            self.assert_that(retcode).is_equal_to(0)
            rule_num = retstr.count("=>")
            self.info("E5.查询到流表数量为%d" % rule_num)
            self.assert_that(rule_num).is_equal_to(len(create_retcodes))

            self.info("S5.获取pf mac地址")
            pf_mac = self.server_channel.testpmd_show_port(0, pattern="MAC address")
            self.assert_that(pf_mac).contains(":")

            self.info("S5.1 开启scapy")
            self.Scapy.run_scapy()

            self.info("S5.2 设置报文外层Eth层参数")
            data["eth_header"]["src"] = self.ssh_client.port_pci_mac
            data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
            eth_head = self.Scapy.set_eth_header(data["eth_header"])
            self.assert_that(eth_head).contains("Ether")

            self.info("S5.3 设置IPv4层参数")
            ip_head = self.Scapy.set_ip_header(data["ip_header"])
            self.assert_that(ip_head).contains("IP(")

            self.info("S5.4 设置UDP层参数")
            udp_head = self.Scapy.set_udp_header(data["udp_header"])
            self.assert_that(udp_head).contains("UDP(")

            self.info("S5.5 设置data参数")
            data_len = data["data_value_len"]
            data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
            self.assert_that(data_head).is_not_none()

            self.info("S5.6 构造完整报文流%s" % data["stream_name"])
            pkt_header = [eth_head, ip_head, udp_head, data_head]
            self.Scapy.constrct_complete_packet(pkt_header)

            self.info("S6.testpmd开启start")
            self.server_channel.testpmd_send_start()

            self.info("S6.1 记录打流前用户态port0的接收计数")
            rx_before = self.server_channel.testpmd_show_port(
                0, data["port_stats"], data["RX_PATTERN"])
            self.assert_that(rx_before).is_not_none()

            self.info("S6.2 通过scapy发送指定数量的报文")
            self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

            self.info("S6.3 查询用户态port0的接收计数，校验差值")
            rx_after = self.server_channel.testpmd_show_port(
                0, data["port_stats"], data["RX_PATTERN"])
            rx_diff = rx_after - rx_before
            self.info("E5.打流前后用户态收包差值为%d" % rx_diff)
            self.assert_that(rx_diff).is_equal_to(data["send_num"])

        self.info("S7.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S7.1 关闭scapy")
        self.Scapy.exit_scapy()

        self.info("S7.2 检查dmesg打印")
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
TESTCASE_NAME = "队列池化模式下反复增删RSS规则不会出现异常"
TESTCASE_NUMBER = ["DPDK_QPOOL_CHECK_0001"]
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
             "ip_header": {"src": ['', '', '', '', '', '',
                                   '', '', '', ''], "dst": "", "proto": 17},
             "udp_header": {"sport": 179},
             "data_value_len": 1500 - 14 - 20 - 8,
             "port_stats": "xstats",
             "RX_PATTERN": "rx_good_packets",
             "src_ipv4": "",
             "dst_ipv4": "",
             "UDP_header": "179",
             },
        ]
