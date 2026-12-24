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


class TestDpdkNicLltLinkFecFunc030(BaseTestCase):
    """
    description: 查询FEC能力
    test_case_name: 查询FEC能力
    test_case_number: DPDK_NIC_LLT_LINK_FEC_FUNC_030
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境已经搭建完毕，dpdk可以正常使用
    steps:
        S1.启动dpdk，查看fec capability，查看网卡fec能力ethtool --show-fec eth
    results:
        E1.和网卡的fecmode支持能力一致（sp670支持rs、off，sp681支持rs、off、baser）
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 20
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境已经搭建完毕，dpdk可以正常使用")
        self.server, self.client, self.ssh_host, self.ssh_client = init_env

        self.server_channel = DpdkChannel(self.server)
        self.server_channel1 = DpdkChannel(self.server)
        self.client_channel = DpdkChannel(self.client)
        self.client_channel1 = DpdkChannel(self.client)

        self.Scapy = Scapy(self.client_channel)
        self.Nictool = Nictool(self.client_channel1)
        self.Nictool_server = Nictool(self.server_channel1)

    def test_DPDK_NIC_LLT_LINK_FEC_FUNC_030(self):
        self.info("P2.查询网卡类型")
        hinic_type = self.server_channel.dpdk_get_hinic_type(self.ssh_host.pf_hinic)
        if "CAL_2X25G_LOW" in hinic_type:
            self.card_type = "SP681"
        else:
            self.card_type = "SP670"
        self.assert_that(self.card_type).is_not_none()

        self.info("P3.查询网口的FEC编码能力")
        fec_output = self.Nictool_server.ethtool(self.ssh_host.pf_name, "--show-fec")
        fec_encodings_line = re.findall(r"Configured FEC encodings:\s*(.*)", fec_output)
        self.assert_that(fec_encodings_line).is_not_empty()
        self.fec_encodings = fec_encodings_line[0].split()

        self.info("P4.关闭PF网口并把PCI切到用户态")
        retstr = self.server_channel.dev_down(self.ssh_host.pf_name)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.server_channel.change_pci_to_igb(self.ssh_host.pf_pci_num)
        self.assert_that(retcode).is_equal_to(0)

        for data in observations:
            self.info("S1.开启testpmd")
            output = self.server_channel.testpmd_run(pci_No1=self.ssh_host.pf_pci_num)
            self.assert_that(output).is_not_none()
            time.sleep(3)

            self.info("S1.1查看fec能力")
            fec_encodings = self.server_channel.testpmd_show_port(0, "fec capabilities")
            fec_encodings = fec_encodings.replace("\r", " ").replace("\n", " ")
            self.assert_that(fec_encodings).is_not_empty()

            mismatch = []
            for fec_mode in self.fec_encodings:
                if fec_mode == "LLRS":
                    pci_id = self.ssh_host.pf_pci_num.split(":", 1)[1]
                    lspci_out = self.server_channel.dpdk_send_recv(
                        "lspci | grep {}".format(pci_id))
                    device_id_list = re.findall(r"Device\s+([0-9a-fA-F]+)", lspci_out)
                    device_id = device_id_list[0] if device_id_list else ""
                    if device_id == "0230":
                        self.info("1825非DPDK26.03版本不支持设置llrs")
                        continue
                if fec_mode.lower() not in fec_encodings.lower():
                    mismatch.append(fec_mode)

            self.info("E1.和网卡的fecmode支持能力一致")
            self.assert_that(mismatch).is_empty()

            self.info("S2.关闭testpmd")
            self.server_channel.testpmd_quit()

            self.info("P5.网卡切回内核态并检查dmesg打印")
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
    {"sub_testcase": "DPDK_NIC_LLT_LINK_FEC_FUNC_030_0001", "send_num": 100,
     "send_percentage": 0.12, "port_stats": "stats", "length": 1500, "off": "off",
     "link_pattern": "Link status"}
]
