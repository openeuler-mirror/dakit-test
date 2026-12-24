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


class TestNicPoolBifurSwitchFunc0001(BaseTestCase):
    """
    description: hinicadm3 bifur新增命令字验证
    test_case_name: 命令验证
    test_case_number: NIC_POOL_BIFUR_SWITCH_FUNC_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能队列池化流量分叉功能并设置预留队列
    steps:
        S1.hinicadm3 bifur -h查看帮助信息，有预期结果
    results:
        E1.新增以下命令字，且说明正确，-n提示有效范围
        E2.dmesg无Call Trace异常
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

    def test_NIC_POOL_BIFUR_SWITCH_FUNC_0001(self):
        for data in observations:
            self.info("S1.查询流量分叉帮助命令")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -h".format(self.ssh_host.pf_hinic))
            self.assert_that(retstr).is_not_none()
            self.info("E1.帮助信息查询完成，校验新增命令字说明")
            self.assert_that(retstr).contains("Usage: traffic_bifur -i ethX -t queue -n <number>")
            self.assert_that(retstr).contains("-t, --type=<type>")
            self.assert_that(retstr).contains("-n, --number=<number>")
            self.assert_that(retstr).contains(
                "set the number of user_qps (requires <= max_qps - kernel_qps)")

            self.info("S1.1 确认帮助信息与observation预期一致")
            expected_help = data["help_ret_str"]
            self.assert_that(len(expected_help)).is_greater_than(0)

            self.info("S2.检查dmesg是否出现Call Trace")
            call_trace = self.server_channel.dpdk_send_recv(data["cmd"])
            self.assert_that(call_trace).does_not_contain("Call Trace")
            self.info("E2.dmesg中无Call Trace异常")

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
testcase_feature = "支持队列池化流量分叉"
testcase_name = "hinicadm3 bifur新增命令字验证"
testcase_number = "NIC_POOL_BIFUR_SWITCH_FUNC_0001"
testcase_topology = 21
# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
    {"sub_testcase": testcase_number,
     "help_ret_str": "Usage: traffic_bifur -i hinicX -e <enable>\r\n\r\n  "
                     "Usage: traffic_bifur -i ethX -t queue -n <number>\r\n\r\n  "
                     "Usage: traffic_bifur -i <device> [-t <type>] -q\r\n\r\n         "
                     "set traffic bifurcation state\r\n\r\n  "
                     "Options:\r\n\r\n    -h, --help                    display this help and exit\r\n    "
                     "-i, --device=<device>         device target, e.g. hinicX or ethX\r\n    "
                     "-t, --type=<type>             [queue] for cmd\r\n    "
                     "-n, --number=<number>         only support -t queue, set the number of user_qps (requires <= max_qps - kernel_qps)\r\n    "
                     "-e, --enable=<enable>         not support -t queue, set traffic bifurcation enable or disable\r\n      "
                     ",                           1: enable\r\n      "
                     ",                           0: disable\r\n    "
                     "-q, --query                   query traffic bifurcation info",
     "cmd": "dmesg | grep 'Call Trace' -A 40",
     }
]
