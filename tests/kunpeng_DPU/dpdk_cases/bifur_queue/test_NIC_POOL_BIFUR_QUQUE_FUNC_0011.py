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


class TestNicPoolBifurQuqueFunc0011(BaseTestCase):
    """
    description: 用户态端口启停验证
    test_case_name: 用户态端口启停验证
    test_case_number: NIC_POOL_BIFUR_QUQUE_FUNC_0011
    version: 1.0
    author: TestMate
    preconditions:
        P1.启动固件已升级
        P2.使能分流开关和流量隔离
        P3.设置预留队列
    steps:
        S1.启动testpmd
        S2.所有端口start
        S3.设置端口0的启停状态为stop
        S4.查询队列0的rx和tx状态
        S5.设置端口0的启停状态为start
        S6.查询队列0的rx和tx状态
        S7.关闭testpmd并检查dmesg
    results:
        E1.端口启停设置成功，队列0状态为stopped
        E2.端口启停设置成功，队列0状态为started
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
        self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.server_channel.dev_up(self.ssh_host.pf_name)

        self.info("P3.设置预留队列")
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_QUQUE_FUNC_0011(self):
        for data in observations:
            self.info("S1.开启testpmd")
            retcode, retstr = self.server_channel.testpmd_start_for_bifur(
                pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8)
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(10)

            self.info("S2.所有端口start")
            retcode, retstr = self.server_channel.testpmd_port_run("start", "all")
            self.assert_that(retcode).is_equal_to(0)
            time.sleep(1)

            self.info("S3.停止端口0")
            retcode, retstr = self.server_channel.testpmd_exec_cmd("stop")
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_part_port(0, port_option="stop")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S4.查询队列0的rx和tx状态")
            retcode, retstr = self.server_channel.testpmd_queue_info(
                "rxq", 0, 0, "Rx queue state: stopped")
            self.info("E1.rxq0 状态查询返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_queue_info(
                "txq", 0, 0, "Tx queue state: stopped")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S5.开启端口0")
            retcode, retstr = self.server_channel.testpmd_part_port(0, port_option="start")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S6.查询队列0的rx和tx状态")
            retcode, retstr = self.server_channel.testpmd_queue_info(
                "rxq", 0, 0, "Rx queue state: started")
            self.info("E2.rxq0 状态查询返回码为%d" % retcode)
            self.assert_that(retcode).is_equal_to(0)
            retcode, retstr = self.server_channel.testpmd_queue_info(
                "txq", 0, 0, "Tx queue state: started")
            self.assert_that(retcode).is_equal_to(0)

            self.info("S7.关闭testpmd")
            self.server_channel.testpmd_quit()
            time.sleep(1)

        self.info("S7.1 检查dmesg打印")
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
TESTCASE_NAME = "用户态端口启停验证"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_QUQUE_FUNC_0011"]
TESTCASE_TOPOLOGY = 0


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------
observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001",

             }
        ]
