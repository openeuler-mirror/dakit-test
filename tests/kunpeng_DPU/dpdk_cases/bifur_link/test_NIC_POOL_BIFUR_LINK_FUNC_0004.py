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


class TestNicPoolBifurLinkFunc0004(BaseTestCase):
    """
    description: bond场景内核态进行网口down/up，用户态同步link状态
    test_case_name: bond场景内核态进行网口down/up，用户态同步link状态
    test_case_number: NIC_POOL_BIFUR_LINK_FUNC_0004
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.pf0和pf1组bond
        S2.查询当前队列个数并基于pf0、pf1启动testpmd
        S3.内核态pf0设置为down
        S4.查询内核态和用户态pf0状态
        S5.内核态pf0设置为up
        S6.查询内核态和用户态pf0状态
        S7.关闭testpmd，解除bond并检查dmesg打印
    results:
        E1.内核态和用户态pf0均为down
        E2.内核态和用户态pf0均为up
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

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_LINK_FUNC_0004(self):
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

        self.info("S2.查询当前队列个数")
        retstr = self.server_channel.dpdk_send_recv(
            "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
        self.assert_that(retstr).is_not_none()

        self.info("S2.1 开启testpmd")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, pci_No2=self.ssh_host.pf1_pci_num,
            rxq=32, txq=32, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S3.内核态设置端口状态为down")
        self.server_channel.dev_down(self.ssh_host.pf_name)
        time.sleep(10)

        self.info("S4.查看用户态端口状态为down，内核态修改生效")
        for data in observations:
            link_status = self.server_channel.testpmd_show_port(
                PORT_ID, pattern=data["link_pattern"])
            self.assert_that(link_status).contains("down")
            self.info("E1.用户态端口状态为%s" % link_status)

        self.info("S5.内核态设置端口状态为up")
        self.server_channel.dev_up(self.ssh_host.pf_name)
        time.sleep(10)

        self.info("S6.查看用户态端口状态为up，内核态修改生效")
        for data in observations:
            link_status = self.server_channel.testpmd_show_port(
                PORT_ID, pattern=data["link_pattern"])
            self.assert_that(link_status).contains("up")
            self.info("E2.用户态端口状态为%s" % link_status)

        self.info("S7.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S7.1 解除bond")
        ret = self.server_channel.dpdk_send_recv("ip link set dev bond0 down")
        self.assert_that(ret).is_not_none()
        ret = self.server_channel.dpdk_send_recv("ip link set {} nomaster".format(self.ssh_host.pf_name))
        self.assert_that(ret).does_not_contain("Device not found")
        ret = self.server_channel.dpdk_send_recv("ip link set {} nomaster".format(self.ssh_host.pf1_name))
        self.assert_that(ret).does_not_contain("Device not found")
        self.server_channel.dpdk_send_recv("ip link delete bond0")
        self.server_channel.dev_up(self.ssh_host.pf_name)
        self.server_channel.dev_up(self.ssh_host.pf1_name)

        self.info("S7.2 检查dmesg打印")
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
TESTCASE_NAME = "bond场景内核态进行网口down/up，用户态同步link状态"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_LINK_FUNC_0004"]
TESTCASE_TOPOLOGY = 11


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
        {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "send_num": 100, "send_percentage": 0.12,
         "port_stats": "stats", "length": 1500, "off": "off", "link_pattern": "Link status"}
        ]
