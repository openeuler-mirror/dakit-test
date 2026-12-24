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


def _parse_reta(output):
    """从 ethtool -x 回显中解析 RSS 间接表队列号列表。"""
    section = str(output).split("indirection table", 1)[-1]
    values = []
    for line in section.splitlines():
        if "RSS hash" in line:
            break
        if ":" not in line:
            continue
        part = line.split(":", 1)[1]
        values += [int(item) for item in part.split() if item.isdigit()]
    return values


def _parse_hash_index(output, index):
    """从 testpmd 的 rss reta 回显中解析指定 hash index 映射的队列号。"""
    for line in str(output).split("\n"):
        if "hash index={}".format(index) in line:
            match = re.search(r"queue=(\d+)", line)
            return int(match.group(1)) if match else -1
    return -1


class TestNicPoolBifurRestrictFunc0009(BaseTestCase):
    """
    description: dpdk进程起来后，修改RSS间接表验证
    test_case_name: dpdk进程起来后，修改RSS间接表验证
    test_case_number: NIC_POOL_BIFUR_RESTRICT_FUNC_0009
    version: 1.0
    author: TestMate
    preconditions:
        P1.已分配队列个数为32
        P2.使能队列池化流量分叉功能
    steps:
        S1.确保testpmd已停止，启动testpmd
        S2.查询内核态当前的rss间接表
        S3.在内核态修改RSS间接表
        S4.用户态修改RSS间接表
        S5.查询用户态的间接表
        S6.关闭testpmd并检查dmesg打印
    results:
        E1.内核态间接表表项个数与配置一致
        E2.内核态修改后间接表表项个数与配置一致
        E3.用户态修改成功，hash index=10 映射到 queue=5
        E4.dmesg无异常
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

    def test_NIC_POOL_BIFUR_RESTRICT_FUNC_0009(self):
        pf_name = self.ssh_host.pf_name

        self.info("S1.确保testpmd已停止，启动testpmd")
        retcode, retstr = self.server_channel.testpmd_clear_process()
        self.assert_that(retcode).is_equal_to(0)
        retcode, retstr = self.server_channel.testpmd_start_for_bifur(
            pci_No1=self.ssh_host.pf_pci_num, rxq=8, txq=8, nb_cores=8, start=False)
        self.assert_that(retcode).is_equal_to(0)
        time.sleep(10)

        self.info("S2.查询内核态rss间接表")
        retcode, retstr = self.Nictool_server.set_rss_table_num(pf_name, 32)
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.ethtool_get_indirection_table(pf_name)
        self.assert_that(retstr).is_not_none()
        table_values = _parse_reta(retstr)
        self.info("E1.内核态间接表表项个数为%d" % len(table_values))
        self.assert_that(len(table_values)).is_greater_than(0)
        self.assert_that(max(table_values)).is_less_than(32)

        self.info("S3.在内核态修改RSS间接表为4项")
        retcode, retstr = self.Nictool_server.set_rss_table_num(pf_name, 4)
        self.assert_that(retcode).is_equal_to(0)
        retstr = self.Nictool_server.ethtool_get_indirection_table(pf_name)
        self.assert_that(retstr).is_not_none()
        table_values = _parse_reta(retstr)
        self.info("E2.内核态修改后间接表表项个数为%d" % len(table_values))
        self.assert_that(len(table_values)).is_greater_than(0)
        self.assert_that(max(table_values)).is_less_than(4)

        self.info("S4.用户态修改RSS间接表为hash 10映射queue 5")
        retcode, retstr = self.server_channel.testpmd_exec_cmd("port config 0 rss reta (10,5)")
        self.assert_that(retcode).is_equal_to(0)

        self.info("S5.查询用户态间接表")
        retcode, retstr = self.server_channel.testpmd_exec_cmd(
            "show port 0 rss reta 256 (-1,-1,-1,-1,-1,-1,-1,-1)")
        self.assert_that(retcode).is_equal_to(0)
        queue_id = _parse_hash_index(retstr, 10)
        self.info("E3.hash index=10 映射的队列号为%d" % queue_id)
        self.assert_that(queue_id).is_equal_to(5)

        self.info("S6.关闭testpmd")
        self.server_channel.testpmd_quit()
        pids = self.Nictool_server.get_process_pids("dpdk-testpmd")
        self.assert_that(pids).is_empty()

        self.info("S6.1 检查dmesg打印")
        retcode, retstr = self.server_channel.dmesg_check()
        self.info("E4.dmesg检查返回码为%d" % retcode)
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
TESTCASE_NAME = "NIC_POOL_BIFUR_RESTRICT_FUNC_0009"
TESTCASE_NUMBER = ["NIC_POOL_BIFUR_RESTRICT_FUNC_0009"]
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
