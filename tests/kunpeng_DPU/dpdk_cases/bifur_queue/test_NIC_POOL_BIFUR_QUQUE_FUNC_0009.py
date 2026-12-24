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


class TestNicPoolBifurQuqueFunc0009(BaseTestCase):
    """
    description: 队列申请和释放验证
    test_case_name: 队列申请和释放验证
    test_case_number: NIC_POOL_BIFUR_QUQUE_FUNC_0009
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.开启testpmd，占用2个队列
        S2.开启testpmd1，占用1个队列
        S3.再开启一个testpmd2，无可用队列，期望失败
        S4.正常退出testpmd1后再开启一个testpmd，期望成功
        S5.强制杀掉testpmd进程后再开启一个testpmd，期望成功
        S6.关闭testpmd并检查dmesg
    results:
        E1.testpmd启动成功
        E2.testpmd1启动成功
        E3.无可用预留队列时testpmd2启动失败
        E4.队列释放后testpmd重新启动成功
        E5.进程被强制杀掉后队列释放，testpmd重新启动成功
        E6.dmesg无异常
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

        self.info("P2.使能队列池化流量分叉功能")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 3)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 3)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_QUQUE_FUNC_0009(self):
        for data in observations:
            self.info("S1.开启testpmd，占用2个队列")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=2, txq=2, nb_cores=2,
                file_prefix='dpdk1', start=False)
            self.info("E1.testpmd启动返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.开启testpmd1，占用1个队列")
            retcode, retstr = self.server_channel1.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=1, txq=1, nb_cores=1,
                file_prefix='dpdk2', start=False)
            self.info("E2.testpmd1启动返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S3.再开启一个testpmd2，无可用预留队列，期望失败")
            retcode, retstr = self.server_channel2.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=1, txq=1, nb_cores=1,
                file_prefix='dpdk3', start=False)
            self.info("E3.testpmd2启动返回码为%d" % retcode)
            self.assert_that(retcode).is_not_equal_to(0)
            time.sleep(10)

            self.info("S4.正常退出testpmd1")
            self.server_channel1.testpmd_quit()
            time.sleep(1)

            self.info("S4.1 队列释放后再开启一个testpmd，期望成功")
            retcode, retstr = self.server_channel1.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=1, txq=1, nb_cores=1,
                file_prefix='dpdk4', start=False)
            self.info("E4.队列释放后testpmd启动返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S5.查询dpdk4进程号，并强制杀掉该进程")
            pids = self.Nictool_server.get_process_pids("dpdk4")
            self.info("查询到的dpdk4进程号为%s" % pids)
            self.assert_that(len(pids)).is_greater_than(0)
            for pid in pids:
                self.server_channel1.dpdk_send_recv("kill -9 {}".format(pid))
            time.sleep(10)

            self.info("S5.1 确认进程已退出")
            pids_after = self.Nictool_server.get_process_pids("dpdk4")
            self.info("杀掉进程后查询到的dpdk4进程号为%s" % pids_after)
            self.assert_that(len(pids_after)).is_equal_to(0)

            self.info("S5.2 强制杀进程后队列释放，再开启一个testpmd，期望成功")
            retcode, retstr = self.server_channel1.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=1, txq=1, nb_cores=1,
                file_prefix='dpdk5', start=False)
            self.info("E5.进程被杀后testpmd启动返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S6.关闭testpmd")
            self.server_channel.testpmd_quit()
            self.server_channel1.testpmd_quit()
            self.server_channel2.testpmd_quit()
            time.sleep(1)

        self.info("S6.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E6.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1, self.server_channel2,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
TESTCASE_NAME = "队列申请和释放验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_FLOW_FUNC_0001"]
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
