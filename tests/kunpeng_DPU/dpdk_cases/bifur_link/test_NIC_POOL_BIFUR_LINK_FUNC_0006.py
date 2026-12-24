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

# 旧用例 llt_port1 常量：testpmd 被测端口号
PORT_ID = 0


class TestNicPoolBifurLinkFunc0006(BaseTestCase):
    """
    description: 多进程场景，用户态同步Link状态
    test_case_name: 多进程场景，用户态同步Link状态
    test_case_number: NIC_POOL_BIFUR_LINK_FUNC_0006
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.基于pf0启动两个testpmd，各占用8个队列
        S2.内核态设置pf0为down，查询两个testpmd的用户态link状态
        S3.内核态设置pf0为up，查询两个testpmd的用户态link状态
        S4.关闭两个testpmd并检查dmesg打印
    results:
        E1.两个testpmd的用户态端口均为down
        E2.两个testpmd的用户态端口均为up
        E3.dmesg无异常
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
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 16)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 48)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_LINK_FUNC_0006(self):
        self.info("S1.开启testpmd0")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S1.1 开启testpmd1")
        retcode, retstr = self.server_channel1.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8,
            file_prefix='dpdk2', start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S2.内核态网口down")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        time.sleep(5)

        self.info("S2.1 testpmd查询link status")
        for data in observations:
            link_status = self.server_channel.testpmd_show_port(
                PORT_ID, pattern=data["link_pattern"])
            self.assert_that(link_status).contains("down")
            self.info("E1.testpmd用户态端口状态为%s" % link_status)
            time.sleep(1)

        self.info("S2.2 testpmd1查询link status")
        for data in observations:
            link_status1 = self.server_channel1.testpmd_show_port(
                PORT_ID, pattern=data["link_pattern"])
            self.assert_that(link_status1).contains("down")
            self.info("E1.testpmd1用户态端口状态为%s" % link_status1)
            time.sleep(1)

        self.info("S3.内核态网口up")
        self.server_channel.dev_up(self.ssh_host.pf_name)
        time.sleep(5)

        self.info("S3.1 testpmd查询link status")
        for data in observations:
            link_status = self.server_channel.testpmd_show_port(
                PORT_ID, pattern=data["link_pattern"])
            self.assert_that(link_status).contains("up")
            self.info("E2.testpmd用户态端口状态为%s" % link_status)
            time.sleep(1)

        self.info("S3.2 testpmd1查询link status")
        for data in observations:
            link_status1 = self.server_channel1.testpmd_show_port(
                PORT_ID, pattern=data["link_pattern"])
            self.assert_that(link_status1).contains("up")
            self.info("E2.testpmd1用户态端口状态为%s" % link_status1)
            time.sleep(1)

        self.info("S4.内核态网口up，恢复环境")
        self.server_channel.dev_up(self.ssh_host.pf_name)
        time.sleep(5)

        self.info("S4.1 关闭testpmd")
        self.server_channel.testpmd_quit()
        self.server_channel1.testpmd_quit()

        self.info("S4.2 检查dmesg打印")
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
TESTCASE_NAME = "多进程场景，用户态同步Link状态"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_LINK_FUNC_0006"]
TESTCASE_TOPOLOGY = 11


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
        {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "send_num": 100, "send_percentage": 0.12,
         "port_stats": "stats", "length": 1500, "off": "off", "link_pattern": "Link status"}
        ]
