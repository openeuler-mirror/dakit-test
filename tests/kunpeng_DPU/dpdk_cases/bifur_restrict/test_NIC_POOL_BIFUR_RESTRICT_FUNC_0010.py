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


class TestNicPoolBifurRestrictFunc0010(BaseTestCase):
    """
    description: dpdk进程起来后，内核间接表查询
    test_case_name: dpdk进程起来后，内核间接表查询
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0010
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.确保testpmd已停止，查询内核RSS哈希算法
        S2.启动testpmd
        S3.修改内核态RSS规则为sdfn并查询
        S4.修改内核态RSS规则为sd并查询
        S5.用户态修改RSS规则并查询
        S6.关闭testpmd并检查dmesg打印
    results:
        E1.内核RSS算法可查询
        E2.内核态RSS规则修改为sdfn成功
        E3.内核态RSS规则修改为sd成功
        E4.用户态RSS规则修改成功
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
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 0)
        self.assert_that(retstr).is_not_none()
        retcode, retstr = self.Nictool_server.set_cur_combined_num(self.ssh_host.pf_name, 32)
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.hinicadm3_traffic_bifur(self.ssh_host.pf_name, 32)
        self.assert_that(retstr).is_not_none()

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0010(self):
        pf_name = self.ssh_host.pf_name

        self.info("S1.确保testpmd已停止，查询内核RSS哈希算法")
        retcode, retstr = self.server_channel.testpmd_clear_process()
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.ethtool_get_rss_algorithm(pf_name)
        self.info("E1.内核RSS哈希算法为%s" % retstr)
        self.assert_that(retstr).is_not_none()

        self.info("S2.启动testpmd")
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S3.修改内核态RSS规则为sdfn")
        retstr = self.server_channel.dpdk_send_recv("ethtool -N {} tcp4 sdfn".format(pf_name))
        self.assert_that(retstr).is_not_none()
        retstr = self.server_channel.dpdk_send_recv("ethtool -n {} tcp4".format(pf_name))
        self.info("E2.内核态RSS规则查询回显包含sdfn")
        self.assert_that(retstr).contains("sdfn")

        self.info("S4.修改内核态RSS规则为sd")
        retstr = self.server_channel.dpdk_send_recv("ethtool -N {} tcp4 sd".format(pf_name))
        self.assert_that(retstr).is_not_none()
        retstr = self.server_channel.dpdk_send_recv("ethtool -n {} tcp4".format(pf_name))
        self.info("E3.内核态RSS规则查询回显包含sd且不再包含sdfn")
        self.assert_that(retstr).contains("sd")
        self.assert_that(retstr).does_not_contain("sdfn")

        self.info("S5.用户态修改RSS规则为udp")
        retcode, retstr = self.server_channel.testpmd_port_config(
            option="rss", value="udp", port_id="all")
        self.assert_that(retcode).is_equal_to(0)
        retcode, retstr = self.server_channel.testpmd_exec_cmd("show port rss-hash 0")
        self.assert_that(retcode).is_equal_to(0)
        self.info("E4.用户态RSS规则中不再包含ipv4-other")
        self.assert_that(retstr).does_not_contain("ipv4-other")

        self.info("S6.关闭testpmd")
        self.server_channel.testpmd_quit()

        self.info("S6.1 检查dmesg打印")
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
TESTCASE_NAME = "NIC_POOL_BIFUR_RESTRICT_FUNC_0010"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RESTRICT_FUNC_0010"]
TESTCASE_TOPOLOGY = 0


# ----------------------------------------------------------测试用例样本点变量---------------------------------------------


observations = [
            {"sub_testcase": TESTCASE_NUMBER[0] + "_0001", "send_num": 10, "send_percentage": 50,
             "RX_PATTERN": "RX-packets",
             "rx_bytes": "RX-bytes", "tx_bytes": "TX-bytes", "rx_cksum": "--enable-rx-cksum",
             "TX_PATTERN": "TX-packets",
             "eth_header": {"src": "", "dst": "", "type": '0x0800'},
             "ip_header": {"version": "4", "len": 1500, "proto": 6, "chksum": None},
             "tcp_header": {"sport": 0, "dport": 0},
             "rx_error": "RX-errors", "length": 1514, "port_stats": "stats", "dmac": ""}
        ]
