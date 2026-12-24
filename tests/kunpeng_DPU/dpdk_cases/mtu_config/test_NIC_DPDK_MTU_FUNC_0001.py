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
import re


class TestNicDpdkMtuFunc0001(BaseTestCase):
    """
    description: dpdk设置mtu值
    test_case_name: dpdk设置mtu值
    test_case_number: NIC_DPDK_MTU_FUNC_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.HOST和SPU侧环境已安装最新版本包
    steps:
        S1.dpdk纳管网口后，启动testpmd
        S2.设置mtu为256
    results:
        E1.设置成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.HOST和SPU侧环境已安装最新版本包")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

    def test_NIC_DPDK_MTU_FUNC_0001(self):
        for data in observations:
            self.info("P2.关闭PF网口并把PCI切到用户态")
            retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
            self.assert_that(retstr).is_not_none()
            retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
            self.assert_that(retcode).is_equal_to(0)

            self.info("S1.开启testpmd")
            output = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(output).is_not_none()

            self.info("S2.设置mtu为256")
            retcode, retstr = self.server_channel.testpmd_set_mtu(
                "0", value=data["mtu_set"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("S2.1检查mtu是否为256")
            retstr = self.server_channel.testpmd_show_port("0", pattern=None)
            mtu_list = re.findall(r"MTU:\s+(\w+)", retstr)
            self.info("E1.设置成功")
            self.assert_that(mtu_list).is_not_empty()
            self.assert_that(mtu_list[0]).is_equal_to(data["mtu_set"])

            self.info("S3.恢复mtu为初始值")
            retcode, retstr = self.server_channel.testpmd_set_mtu(
                "0", value=data["mtu_init"])
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("S5.dpdk取消纳管网口")
            pci_id = self.ssh_host.pf_pci_num.split(":", 1)[1]
            lspci_out = self.server_channel.dpdk_send_recv("lspci | grep {}".format(pci_id))
            device_id_list = re.findall(r"Device\s+([0-9a-fA-F]+)", lspci_out)
            device_id = device_id_list[0] if device_id_list else ""
            if device_id == "0230":
                bind_driver = "hisdk5"
            else:
                bind_driver = "hisdk3"
            retstr = self.server_channel.dpdk_send_recv(
                "dpdk-devbind.py -b {} {}".format(bind_driver, self.ssh_host.pf_pci_num))
            self.assert_that(retstr.lower()).does_not_contain("error", "fail")

            self.info("P3.网卡切内核态并检查dmesg打印")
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
    {"sub_testcase": "NIC_DPDK_MTU_FUNC_0001",
     "bond": "bond0",
     "mtu_set": "256",
     "mtu_init": "1500",
     }
]
