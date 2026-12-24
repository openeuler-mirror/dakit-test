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


class TestNicPoolBifurSwitchFunc0002(BaseTestCase):
    """
    description: 未使能分流开关，设置预留队列大小
    test_case_name: 未使能分流开关，设置预留队列大小
    test_case_number: NIC_POOL_BIFUR_SWITCH_FUNC_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.设置预留队列32
    steps:
        S1.查询预留队列大小
        S2.使能分流使能命令（先disable再enable）
        S3.再次查询预留队列，有预期结果1
        S4.检查dmesg是否出现Call Trace
    results:
        E1.设置成功，查询结果与配置的一致
        E2.分流使能命令执行成功
        E3.查询结果同E1
        E4.dmesg无Call Trace异常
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

        self.info("P2.设置预留队列")
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)

    def test_NIC_POOL_BIFUR_SWITCH_FUNC_0002(self):
        for data in observations:
            self.info("S1.查询预留队列大小")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match = re.search(r"max_queues:\s*(\d+)", retstr)
            self.assert_that(match).is_not_none()
            max_queues = int(match.group(1))
            self.info("E1.查询到的预留队列大小为%d" % max_queues)
            self.assert_that(max_queues).is_equal_to(32)

            self.info("S2.使能分流使能命令，先执行disable")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 flow_bifur -i {} -f port_flow_bifur -x 0 -e 0".format(
                    self.ssh_host.pf_hinic))
            self.assert_that(retstr).contains("state is disablement.")

            self.info("S2.1 执行enable")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 flow_bifur -i {} -f port_flow_bifur -x 0 -e 1".format(
                    self.ssh_host.pf_hinic))
            self.assert_that(retstr).contains("state is enablement.")
            self.info("E2.分流使能命令执行成功")

            self.info("S3.再次查询预留队列大小")
            retstr = self.server_channel.dpdk_send_recv(
                "hinicadm3 traffic_bifur -i {} -t queue -q".format(self.ssh_host.pf_name))
            match = re.search(r"max_queues:\s*(\d+)", retstr)
            self.assert_that(match).is_not_none()
            max_queues_again = int(match.group(1))
            self.info("E3.再次查询到的预留队列大小为%d" % max_queues_again)
            self.assert_that(max_queues_again).is_equal_to(32)

            self.info("S4.检查dmesg是否出现Call Trace")
            call_trace = self.server_channel.dpdk_send_recv(data["cmd"])
            self.assert_that(call_trace).does_not_contain("Call Trace")
            self.info("E4.dmesg中无Call Trace异常")

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)


# ------------------------------------------------------------用例描述信息------------------------------------------------
testcase_feature = "未使能分流开关，设置预留队列大小"
testcase_name = "hinicadm3 bifur新增命令字验证"
testcase_number = "NIC_POOL_BIFUR_SWITCH_FUNC_0002"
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
