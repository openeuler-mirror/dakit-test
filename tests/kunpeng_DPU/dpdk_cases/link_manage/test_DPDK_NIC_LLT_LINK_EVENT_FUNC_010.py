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


class TestDpdkNicLltLinkEventFunc010(BaseTestCase):
    """
    description: 主动Link Up/Down端口
    test_case_name: 主动Link Up/Down端口
    test_case_number: DPDK_NIC_LLT_LINK_EVENT_FUNC_010
    version: 1.0
    author: TestMate
    preconditions:
        P1.端口0,1分别连接tesgine端口A,B口；启动testpmd；关闭混杂模式；开启报文二层转发模式
    steps:
        S1.启动testpmd查看端口状态
        S2.调用testpmd>set link-down port 0
        S3.查看端口状态
        S4.调用testpmd>set link-up port 0
        S5.查看端口状态
        S6.重复执行S2~S5步骤N次，并检测预期结果
    results:
        E1.配置端口信息成功
        E2.查看端口状态为down状态
        E3.配置端口信息成功
        E4.查看端口信息为up状态
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.端口0,1分别连接tesgine端口A,B口；启动testpmd；关闭混杂模式；开启报文二层转发模式")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

    def test_DPDK_NIC_LLT_LINK_EVENT_FUNC_010(self):
        for data in observations:
            self.info("P2.获取本端服务器MAC地址")
            self.pf0_pf_mac = self.server_channel.get_mac(self.ssh_host.pf_name)
            self.assert_that(self.pf0_pf_mac).is_not_empty()

            self.info("P3.关闭PF网口并把PCI切到用户态")
            retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
            self.assert_that(retstr).is_not_none()
            retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.启动testpmd查看端口状态")
            output = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(output).is_not_none()
            time.sleep(3)

            self.info("S1.1关闭端口混杂模式")
            retcode, retstr = self.server_channel.testpmd_exec_cmd(
                "set promisc 0 {}".format(data["off"]))
            self.assert_that(retcode).is_equal_to(0)

            for _ in range(3):
                self.info("S2.调用set link-down port 0")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("set link-down port 0")
                self.info("E1.配置端口信息成功")
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(10)

                self.info("S3.查看端口状态")
                link_status = self.server_channel.testpmd_show_port(
                    0, "info", data["link_pattern"])
                self.info("E2.查看端口状态为down状态")
                self.assert_that(link_status).contains("down")

                self.info("S4.调用set link-up port 0")
                retcode, retstr = self.server_channel.testpmd_exec_cmd("set link-up port 0")
                self.info("E3.配置端口信息成功")
                self.assert_that(retcode).is_equal_to(0)
                time.sleep(10)

                self.info("S5.查看端口状态")
                link_status = self.server_channel.testpmd_show_port(
                    0, "info", data["link_pattern"])
                self.info("E4.查看端口信息为up状态")
                self.assert_that(link_status).contains("up")

            self.info("S6.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P4.网卡切回内核态并检查dmesg打印")
            retcode, retstr = self.server_channel.change_pci_to_hinic(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.dmesg_check()
            self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


observations = [
    {"sub_testcase": "DPDK_NIC_LLT_LINK_EVENT_FUNC_010_0001", "send_num": 100,
     "send_percentage": 0.12, "port_stats": "stats", "length": 1500, "off": "off",
     "link_pattern": "Link status"}
]
