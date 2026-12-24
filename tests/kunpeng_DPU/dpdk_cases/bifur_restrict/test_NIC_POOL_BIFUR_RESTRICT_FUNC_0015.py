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


class TestNicPoolBifurRestrictFunc0015(BaseTestCase):
    """
    description: dpdk进程起来后，队列组释放
    test_case_name: dpdk进程起来后，队列组释放
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0015
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.启动testpmd，查询日志
        S2.强制kill掉testpmd进程
        S3.重新加载bifur驱动并重新分配队列组
        S4.重新启动dpdk
        S5.关闭testpmd并检查dmesg打印
    results:
        E1.dpdk启动，分配group0
        E2.kill -9后group0释放
        E3.队列组重新分配成功
        E4.testpmd正常拉起
        E5.dmesg无异常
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
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(self.ssh_host.pf_name)
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.assert_that(retcode).is_equal_to(0)
        self.server_channel.dev_down(self.ssh_host.pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(self.ssh_host.pf_name)

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0015(self):
        pf_name = self.ssh_host.pf_name

        self.info("S1.开启testpmd")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S2.强制杀掉该进程")
        retstr = self.Nictool_server.pkill("dpdk-testpmd")
        self.assert_that(retstr).is_not_none()
        time.sleep(10)
        pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
        self.info("E2.kill -9后残留testpmd进程数为%d" % len(pids))
        self.assert_that(pids).is_empty()

        self.info("S3.重新加载bifur驱动并重新分配队列组")
        retstr = self.server_channel.dpdk_send_recv("""rmmod hibifur5

            modprobe hibifur5""")
        self.assert_that(retstr).is_not_none()
        time.sleep(10)
        self.server_channel.dev_down(pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(pf_name, 0)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(pf_name)
        retcode, retstr = self.Nictool_server.set_cur_combined_num(pf_name, 32)
        self.assert_that(retcode).is_equal_to(0)
        self.server_channel.dev_down(pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(pf_name, 32)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(pf_name)
        self.info("E3.队列组重新分配完成")
        time.sleep(10)

        self.info("S4.重新拉起testpmd")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.info("E4.重新拉起testpmd返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S5.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S5.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E5.dmesg检查返回码为%d" % retcode)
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
TESTCASE_NAME = "NIC_POOL_BIFUR_RESTRICT_FUNC_0015"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RESTRICT_FUNC_0015"]
TESTCASE_TOPOLOGY = 0
