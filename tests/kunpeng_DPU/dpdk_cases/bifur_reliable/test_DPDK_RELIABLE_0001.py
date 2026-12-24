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


class TestDpdkReliable0001(BaseTestCase):
    """
    description: 流分叉模式异常退出后网卡被正确释放到内核态
    test_case_name: 流分叉模式异常退出后网卡被正确释放到内核态
    test_case_number: DPDK_RELIABLE_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.启动dpdk-testpmd，接着kill杀死进程，有预期结果E1
        S2.kill -9杀死进程，有预期结果E2
        S3.对端scapy打流观察内核态是否正常，有预期结果E3
    results:
        E1.能够正确启动
        E2.进程被杀死
        E3.内核态收发正常
        E4.dmesg无异常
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

    def test_DPDK_RELIABLE_0001(self):
        for i in range(5):
            for data in observations:
                self.info("S1.开启testpmd")
                retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                    pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
                    start=False)
                self.info("E1.testpmd启动返回码为%d" % retcode)
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(10)

                self.info("S1.1. 获取pf mac地址，用于构造对端报文")
                pf_mac = self.server_channel.testpmd_show_port(0, pattern="MAC address")
                self.assert_that(pf_mac).contains(":")

                self.info("S1.2. 查询dpdk进程号，并强制杀掉该进程")
                pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
                self.assert_that(len(pids)).is_greater_than(0)
                for pid in pids:
                    self.Nictool_server.pkill_process(pid)
                time.sleep(10)

                self.info("S2.确认dpdk进程已被杀死")
                pids_after_kill = self.Nictool_server.get_process_pids("dpdk-testpmd")
                self.assert_that(len(pids_after_kill)).is_equal_to(0)
                self.info("E2.dpdk进程已被杀死，队列应释放回内核态")

                self.info("S3.开启scapy")
                self.Scapy.run_scapy()

                self.info("S3.1 设置报文外层Eth层参数")
                data["eth_header"]["src"] = self.ssh_client.port_pci_mac
                data["eth_header"]["dst"] = self.ssh_host.pf_pci_mac
                eth_head = self.Scapy.set_eth_header(data["eth_header"])
                self.assert_that(eth_head).contains("Ether")

                self.info("S3.2 设置IPv4层参数")
                ip_head = self.Scapy.set_ip_header(data["ip_header"])
                self.assert_that(ip_head).contains("IP(")

                self.info("S3.3 设置UDP层参数")
                udp_head = self.Scapy.set_udp_header(data["udp_header"])
                self.assert_that(udp_head).contains("UDP(")

                self.info("S3.4 设置data参数")
                data_len = data["data_value_len"]
                data_head = self.Scapy.set_data_value(str(random.randint(0, 9)), data_len)
                self.assert_that(data_head).is_not_none()

                self.info("S3.5 构造完整报文流%s" % data["stream_name"])
                pkt_header = [eth_head, ip_head, udp_head, data_head]
                self.Scapy.constrct_complete_packet(pkt_header)

                self.info("S3.6 查询内核态RX计数")
                kernel_rx_before = self.Nictool_server.ifconfig(self.ssh_host.pf_name)
                self.assert_that(kernel_rx_before).is_not_none()

                self.info("S3.7 通过scapy发送指定数量的报文")
                self.Scapy.send_packets(iface=self.ssh_client.port_name, count=data["send_num"])

                self.info("S3.8 查询内核态RX计数，校验收发是否正常")
                kernel_rx_after = self.Nictool_server.ifconfig(self.ssh_host.pf_name)
                kernel_rx_diff = kernel_rx_after - kernel_rx_before
                self.info("E3.打流前后内核态收包差值为%d" % kernel_rx_diff)
                self.assert_that(kernel_rx_diff).is_equal_to(data["send_num"])

                self.info("S3.9 关闭scapy")
                self.Scapy.exit_scapy()

        self.info("S4.确认testpmd进程已全部退出")
        pids_final = self.Nictool_server.get_process_pids("dpdk-testpmd")
        self.assert_that(len(pids_final)).is_equal_to(0)

        self.info("S5.检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E4.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "流分叉模式异常退出后网卡被正确释放到内核态"
TESTCASE_NUMBER = ["DPDK_RELIABLE_0001"]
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
             "ip_header": {"src": "", "dst": "", "proto": 17},
             "udp_header": {"sport": 179},
             "data_value_len": 1500 - 14 - 20 - 8,
             "port_stats": "stats",
             "RX_PATTERN": "RX-packets",
             "src_ipv4": "",
             "dst_ipv4": "",
             "UDP_header": "179",
             },
        ]
