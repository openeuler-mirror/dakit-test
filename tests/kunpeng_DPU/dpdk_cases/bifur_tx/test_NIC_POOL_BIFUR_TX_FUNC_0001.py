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


class TestNicPoolBifurTxFunc0001(BaseTestCase):
    """
    description: 非bond场景，用户态流量TX验证
    test_case_name: 非bond场景，用户态流量TX验证
    test_case_number: NIC_POOL_BIFUR_TX_FUNC_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能队列池化流分叉开关
        P3.设置预留队列32，testpmd正常启动
    steps:
        S1.dpdk纳管pf0、pf1，启动testpmd进程设置为tx模式，目的mac为对端mac
        S2.查询本端内核态pf0口down后对端port0的流量
        S3.查询本端内核态pf1口down后对端port1的流量
        S4.重新up被down掉的本端网口pf0，查询对端port0流量
        S5.重新up被down掉的本端网口pf1，查询对端port1流量
        S6.关闭testpmd并检查dmesg打印
    results:
        E1.testpmd启动成功，用户态pf0、pf1有tx流量
        E2.本端pf0、pf1 down后对端无流量接收
        E3.本端pf0、pf1重新up后对端流量恢复
        E4.testpmd正常退出、dmesg无异常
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
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)

        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 0)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf1_name, 32)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf1_name, 32)

        self.info("P3.设置预留队列32，预留队列查询结果")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_TX_FUNC_0001(self):
        self.info("S1.开启testpmd，设置为txonly模式，目的mac为对端mac")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num,
            rxq=8, txq=8, nb_cores=8, start=False,
            paramkargs=('--eth-peer=0,{} --eth-peer=1,{} --forward-mode=txonly').format(
                self.ssh_client.port_pci_mac, self.ssh_client.port1_pci_mac))
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S2.testpmd开启start")
        self.server_channel.testpmd_send_start()

        self.info("S3.内核态down pf0")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        time.sleep(2)

        self.info("S3.1 查询对端port0的RX计数差值")
        rx_before = self.Nictool.ifconfig(self.ssh_client.port_name)
        time.sleep(2)
        rx_after = self.Nictool.ifconfig(self.ssh_client.port_name)
        rx_diff = rx_after - rx_before
        self.info("E2.pf0 down后对端port0收包差值为%d" % rx_diff)
        self.assert_that(rx_diff).is_equal_to(0)

        self.info("S4.内核态down pf1")
        self.server_channel.dev_down(self.ssh_host.pf1_name)
        time.sleep(2)

        self.info("S4.1 查询对端port1的RX计数差值")
        rx_before = self.Nictool.ifconfig(self.ssh_client.port1_name)
        time.sleep(2)
        rx_after = self.Nictool.ifconfig(self.ssh_client.port1_name)
        rx_diff = rx_after - rx_before
        self.info("E2.pf1 down后对端port1收包差值为%d" % rx_diff)
        self.assert_that(rx_diff).is_equal_to(0)

        self.info("S5.内核态up pf0")
        self.server_channel.dev_up(self.ssh_host.pf_name)
        time.sleep(3)

        self.info("S5.1 查询对端port0的RX计数差值")
        rx_before = self.Nictool.ifconfig(self.ssh_client.port_name)
        time.sleep(2)
        rx_after = self.Nictool.ifconfig(self.ssh_client.port_name)
        rx_diff = rx_after - rx_before
        self.info("E3.pf0 up后对端port0收包差值为%d" % rx_diff)
        self.assert_that(rx_diff).is_greater_than(0)

        self.info("S6.内核态up pf1")
        self.server_channel.dev_up(self.ssh_host.pf1_name)
        time.sleep(3)

        self.info("S6.1 查询对端port1的RX计数差值")
        rx_before = self.Nictool.ifconfig(self.ssh_client.port1_name)
        time.sleep(2)
        rx_after = self.Nictool.ifconfig(self.ssh_client.port1_name)
        rx_diff = rx_after - rx_before
        self.info("E3.pf1 up后对端port1收包差值为%d" % rx_diff)
        self.assert_that(rx_diff).is_greater_than(0)

        self.info("S7.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S8.检查dmesg打印")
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
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_TX_FUNC_0001"]


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "len": 1500, "stream_name": "sip_ipv4",
             "send_percentage": 50, "send_num": 100, "ipv4_flags": 1,
             "rx_q0": "rx_q0_*packets", "rx_q1": "rx_q1_*packets", "rx_q2": "rx_q2_*packets", "rx_q3": "rx_q3_*packets",
             "hash_type_list": ["all"],
             "value_type": "ipv4", "first_value": "",
             'Header': ['ETHERNET2', 'IPv4', 'UDP'],
             "eth_header": {"src": "", "dst": "", "type": '0x0800'},
             "ip_header": {"src": "", "dst": "", "proto": 17},
             "udp_header": {"sport": 178},
             "data_value_len": 1500 - 14 - 20 - 8,
             "port_stats": "stats",
             "RX_PATTERN": "RX-packets",
             "src_ipv4": "",
             "dst_ipv4": "",
             "UDP_header": "179",
             },
        ]
