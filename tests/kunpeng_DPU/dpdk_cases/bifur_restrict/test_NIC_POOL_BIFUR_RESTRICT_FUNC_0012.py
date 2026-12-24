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


class TestNicPoolBifurRestrictFunc0012(BaseTestCase):
    """
    description: dpdk进程起来后，用户态修改rq_buff_size验证
    test_case_name: dpdk进程起来后，用户态修改rq_buff_size验证
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0012
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.启动testpmd
        S2.在内核态查询rq_buff_size
        S3.重新启动testpmd并修改rq_buff_size
        S4.检查dmesg打印
    results:
        E1.内核态rq_buff_size与网卡型号匹配
        E2.用户态修改rx_buff失败，testpmd启动失败
        E3.dmesg无异常
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已分配队列个数为32")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

        self.info("P2.使能队列池化流量分叉功能")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0012(self):
        self.info("S1.启动testpmd")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S2.在内核态查询rq_buff_size")
        pci_target = self.ssh_host.pf_pci_num.split(':')
        retstr1 = self.server_channel.dpdk_send_recv(
            "lspci | grep {}:{}".format(pci_target[1], pci_target[2]))
        self.assert_that(retstr1).is_not_none()
        retcode, retstr = self.Nictool_server.get_table_mac_info(
            self.ssh_host.pf_hinic, num=0, table_type=2)
        self.assert_that(retcode).is_equal_to(0)
        line = next((item for item in retstr.split('\n') if 'buffer' in item), '')
        value = line.split('=')[1].strip().split()[0] if line else ''
        if "0230" in retstr1:
            self.info("E1.0230网卡内核态rq_buff_size为%s" % value)
            self.assert_that("4" in value).is_true()
        elif "0222" in retstr1:
            self.info("E1.0222网卡内核态rq_buff_size为%s" % value)
            self.assert_that("2048" in value).is_true()
        else:
            self.info("E1.未识别网卡型号，仅校验查询回显：%s" % retstr1)
            self.assert_that(retstr).contains("buffer")

        self.info("S3.重新启动testpmd，修改rq_buff_size，启动失败")
        self.server_channel.testpmd_quit()
        time.sleep(2)
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
            start=False, mbuf=4096)
        self.info("E2.用户态修改rq_buff_size后testpmd启动返回码为%d" % retcode)
        self.assert_that(retcode).is_not_equal_to(0)
        time.sleep(10)
        self.server_channel.testpmd_quit()

        self.info("S4.检查dmesg打印")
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
TESTCASE_FEATURE = "DPDK_NIC"
TESTCASE_NAME = "dpdk进程起来后，用户态修改rq_buff_size验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RESTRICT_FUNC_0012"]
TESTCASE_TOPOLOGY = 0
