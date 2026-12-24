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


def _parse_queue_field(output, key):
    """从 testpmd 队列信息回显中解析指定字段的数值，未找到返回 -1。"""
    for line in str(output).split("\n"):
        if line.strip().startswith(key):
            return int(line.split(":", 1)[1].strip())
    return -1


class TestNicPoolBifurRestrictFunc0001(BaseTestCase):
    """
    description: dpdk进程起来后，修改TX/RX队列深度失败
    test_case_name: dpdk进程起来后，修改TX/RX队列深度失败
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.启动testpmd，查询用户态队列深度
        S2.在内核态修改tx/rx队列深度
        S3.在用户态修改队列深度并查询
        S4.释放testpmd进程
        S5.不使能流量分叉，在内核态修改队列深度
        S6.恢复正常队列深度
        S7.检查dmesg打印
    results:
        E1.testpmd正常启动，用户态队列深度可查询
        E2.内核态修改队列深度失败
        E3.用户态修改队列深度失败，队列深度仍为内核态生效值
        E4.testpmd释放成功
        E5.不使能流量分叉时内核态修改队列深度成功
        E6.队列深度恢复成功，dmesg无异常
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

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0001(self):
        pf_name = self.ssh_host.pf_name

        self.info("S1.开启testpmd并查询用户态队列深度")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        retcode, retstr = self.server_channel.testpmd_exec_cmd(
            "show rxq info {} 0".format(PORT_ID))
        self.assert_that(retcode).is_equal_to(0)
        rxd_before = _parse_queue_field(retstr, "rx-Number of RXDs:")
        self.info("E1.用户态当前RX队列深度为%d" % rxd_before)
        self.assert_that(rxd_before).is_greater_than(0)

        self.info("S2.在内核态修改tx/rx队列深度，预期失败")
        ret_tx = self.server_channel.dpdk_send_recv("ethtool -G {} tx 16384".format(pf_name))
        ret_rx = self.server_channel.dpdk_send_recv("ethtool -G {} rx 16384".format(pf_name))
        kernel_ret = "{}\n{}".format(ret_tx, ret_rx)
        kernel_words = ("netlink error", "Cannot", "Invalid argument", "not supported")
        kernel_failed = any(word in kernel_ret for word in kernel_words)
        self.info("E2.内核态修改队列深度回显是否含失败关键字：%s" % kernel_failed)
        self.assert_that(kernel_failed).is_true()

        self.info("S3.在用户态修改队列深度")
        self.server_channel.testpmd_send_stop()
        self.server_channel.testpmd_port()
        retcode, retstr = self.server_channel.testpmd_port_config("rxd", 512)
        self.assert_that(retcode).is_equal_to(0)
        retcode, retstr = self.server_channel.testpmd_port_config("txd", 512)
        self.assert_that(retcode).is_equal_to(0)

        retcode, retstr = self.server_channel.testpmd_exec_cmd(
            "show rxq info {} 0".format(PORT_ID))
        self.assert_that(retcode).is_equal_to(0)
        rxd_after = _parse_queue_field(retstr, "rx-Number of RXDs:")
        self.info("E3.用户态修改后RX队列深度为%d，修改前为%d" % (rxd_after, rxd_before))
        self.assert_that(rxd_after).is_equal_to(rxd_before)

        self.info("S4.释放testpmd进程")
        self.server_channel.testpmd_quit()
        pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
        self.info("E4.testpmd释放后残留进程数为%d" % len(pids))
        self.assert_that(pids).is_empty()

        self.info("S5.不使能流量分叉，在内核态修改队列深度")
        self.server_channel.dev_down(pf_name)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(pf_name, 0)
        self.assert_that(retstr).is_not_none()
        self.server_channel.dev_up(pf_name)
        time.sleep(2)
        retstr = self.server_channel.dpdk_send_recv(
            "ethtool -G {} rx 16382 tx 65536".format(pf_name))
        self.info("E5.不使能流量分叉后内核态修改队列深度回显：%s" % retstr)
        self.assert_that(retstr).does_not_contain(
            "netlink error", "Invalid argument", "not supported")

        self.info("S6.恢复正常队列深度")
        retcode, retstr = self.Nictool_server.set_cur_ring_dpt(pf_name, 1024, 1024)
        self.assert_that(retcode).is_equal_to(0)

        self.info("S7.检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E6.dmesg检查返回码为%d" % retcode)
        self.assert_that(retcode).is_equal_to(0)

    def teardown_method(self):
        for channel in (self.server_channel, self.server_channel1,
                        self.client_channel, self.client_channel1):
            try:
                channel.dpdk_channel_close()
            except Exception as err:
                self.warning("关闭通道异常: %s", err)
