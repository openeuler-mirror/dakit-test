# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
from __future__ import annotations
import json
import os
import re
import time
import copy
import datetime
import subprocess
import logging
from pytest_testkit.lib.common.log import logger
from typing import overload
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.base.data_process import DataProcess
from lib.dpu_logging import dpu_logging


knet_default_config_list = [
    # key1 key2 类型 默认值 最小值 最大值
    ["version", None, str, "1.4.0", None, None],
    ["common", "mode", int, 0, 0, 1],
    ["common", "log_level", str, "WARNING", None, None],
    ["common", "ctrl_vcpu_nums", int, 1, 1, 8],
    ["common", "ctrl_ring_per_vcpu", int, 1, 1, 8],
    ["common", "ctrl_vcpu_ids", list, [0], 0, 127],
    ["common", "zcopy_enable", int, 0, 0, 1],
    ["common", "cothread_enable", int, 0, 0, 1],

    ["interface", "user_bond_enable", int, 0, 0, 1],
    ["interface", "user_bond_mode", int, 4, 4, 4],
    ["interface", "bdf_nums", list, ["0000:06:00.0"], None, None],
    ["interface", "mac", str, "52:54:00:2e:1b:a0", None, None],
    ["interface", "ip", str, "192.168.1.6", None, None],
    ["interface", "netmask", str, "255.255.255.0", None, None],
    ["interface", "gateway", str, "0.0.0.0", None, None],
    ["interface", "mtu", int, 1500, 256, 9600],

    ["hw_offload", "tso", int, 1, 0, 1],
    ["hw_offload", "lro", int, 1, 0, 1],
    ["hw_offload", "tcp_checksum", int, 1, 0, 1],
    ["hw_offload", "bifur_enable", int, 0, 0, 2],

    ["proto_stack", "max_mbuf", int, 40960, 8192, 1073741823],
    ["proto_stack", "max_worker_num", int, 1, 1, 32],
    ["proto_stack", "max_route", int, 1024, 1, 100000],
    ["proto_stack", "max_arp", int, 1024, 8, 8192],
    ["proto_stack", "max_tcpcb", int, 4096, 32, 1000000],
    ["proto_stack", "max_udpcb", int, 4096, 32, 1000000],
    ["proto_stack", "max_epollcb", int, 64, 1, 1000000],
    ["proto_stack", "tcp_sack", int, 1, 0, 1],
    ["proto_stack", "tcp_dack", int, 1, 0, 1],
    ["proto_stack", "msl_time", int, 30, 1, 30],
    ["proto_stack", "fin_timeout", int, 600, 1, 600],
    ["proto_stack", "min_port", int, 49152, 1, 49152],
    ["proto_stack", "max_port", int, 65535, 50000, 65535],
    ["proto_stack", "max_sendbuf", int, 10485760, 8192, 2147483647],
    ["proto_stack", "def_sendbuf", int, 8192, 8192, 2147483647],
    ["proto_stack", "max_recvbuf", int, 10485760, 8192, 2147483647],
    ["proto_stack", "def_recvbuf", int, 8192, 8192, 2147483647],
    ["proto_stack", "tcp_cookie", int, 0, 0, 1],
    ["proto_stack", "reass_max", int, 1000, 1, 4096],
    ["proto_stack", "reass_timeout", int, 30, 1, 30],
    ["proto_stack", "synack_retries", int, 5, 1, 255],
    ["proto_stack", "zcopy_sge_len", int, 4096, 0, 524288],
    ["proto_stack", "zcopy_sge_num", int, 1048576, 8192, 1073741823],
    ["proto_stack", "epoll_data", str, "0", "0", "18446744073709551615"],

    ["dpdk", "core_list_global", str, "1", None, None],
    ["dpdk", "queue_num", int, 1, 1, 64],
    ["dpdk", "tx_cache_size", int, 1024, 256, 16384],
    ["dpdk", "rx_cache_size", int, 1024, 256, 16384],
    ["dpdk", "socket_mem", str, "--socket-mem=1024", None, None],
    ["dpdk", "socket_limit", str, "--socket-limit=1024", None, None],
    ["dpdk", "external_driver", str, "-dlibrte_net_hinic3.so", None, None],
    ["dpdk", "telemetry", int, 1, 0, 1],
    ["dpdk", "huge_dir", str, "", None, None],
    ["dpdk", "base-virtaddr", str, "", None, None]
]

knet_dtoe_config_list = [
    # key1           key2                  类型     默认值               最小值      最大值
    ["version", None, str, "1.0.0", None, None],
    ["dtoe", "log_level", int, "WARNING", None, None],
    ["dtoe", "channel_num", int, 16, 1, 32],
]


class KnetInterfaceInfo():
    def __init__(self):
        self.logic = ""  # 逻辑口 enp125s0f0
        self.pci = ""  # pci号 7d:00.0
        self.ip = ""
        self.mac = ""
        self.numaMin = -1  # numa范围
        self.numaMax = -1
        self.type = ""  # 网卡型号 sp670, tm280, other,虚机识别不出
        self.driver = ""  # 网卡驱动

    def __repr__(self):
        return f"type: {self.type}, logic: {self.logic}, pci: {self.pci}, ip: {self.ip}, mac: {self.mac}, numaMin: {self.numaMin}, numaMax: {self.numaMax}"


class KnetApi:
    # ------------------------------------------------------------------
    # 通道收发的公共实现已上移到 base.ssh.SSHConnect, 这里只保留旧名转发,
    # 让仍在用 _api_channel_* 命名的老代码(如 knet_telemetry_api)继续可用。
    # ------------------------------------------------------------------
    def _api_channel_sendcmd(self, channel, cmd, time_out=60):
        return SSHConnect.channel_send_cmd(self, channel, cmd, time_out)

    def _api_channel_recv(self, channel, special_end=None, wait_time=5, print_output=True, pure_output=False):
        return SSHConnect.channel_recv_output(self, channel, special_end, wait_time, print_output, pure_output)

    def _api_channel_delete(self, channel):
        return SSHConnect.delete_channel(self, channel)

    def _match_pci_and_logic(self, channel, match):
        """
            CN_name: 内部接口,获取pci和逻辑口关系,返回一个列表 [pci号, 逻辑号]
            AW_desc: 内部接口,获取pci和逻辑口关系,返回一个列表 [pci号, 逻辑号]
        """
        cmd = """ls -al /sys/class/net/ | awk '{print $11}' | grep """ + match
        self._api_channel_sendcmd(channel, cmd)
        buff = self._api_channel_recv(channel)
        pciMatch = re.search(".*devices.*/(.*)/net/(\w+)", buff)

        if pciMatch is None:
            self.knet_print("获取信息失败")
            self.knet_print(buff)
            return None
        else:
            return [pciMatch.group(1), pciMatch.group(2)]

    def _get_interface_type(self, channel, intface: KnetInterfaceInfo):
        """
            CN_name: 内部接口,获取网卡对应型号
            AW_desc: 内部接口,获取网卡对应型号
        """
        types = ["sp670", "tm280", "other", "sp233"]
        drivers = ["hisdk3", '"hns3"', "", "hisdk5"]
        self._api_channel_sendcmd(channel, f"lspci -v -s {int.pci} | grep Subsystem")
        buff = self._api_channel_recv(channel)
        infoLine = re.search("Subsystem:.*", buff)
        if infoLine is None:
            self.knet_print("获取网卡型号失败")
            intface.type = types[2]
            return

        if "00a1" in infoLine.group(0):
            intface.type = types[0]
            intface.driver = drivers[0]
        elif "TM280" in infoLine.group(0) or "0454" in infoLine.group(0):
            intface.type = types[1]
            intface.driver = drivers[1]
        elif "3055" in infoLine.group(0):
            intface.type = types[3]
            intface.driver = drivers[3]
        else:
            intface.type = types[2]
            intface.driver = drivers[2]
        return

    def _get_interface_numa_nodes(self, channel, intface: KnetInterfaceInfo):
        """
            CN_name: 内部接口,获取接口对应的numa范围
            AW_desc: 内部接口,获取接口对应的numa范围
        """
        self._api_channel_sendcmd(channel, f"cat /sys/class/net/{intface.logic}/device/numa_node")
        buff = self._api_channel_recv(channel)
        numaNode = re.search("(-?\d)\n", buff)
        if numaNode is None:
            self.knet_print(f"获取网口{intface.logic} numa节点失败")
            self.knet_print(buff)
            return -1
        numaNode = numaNode.group(1)
        if "-" in numaNode:
            numaNode = "0"

        # 默认使用0cpu, 因为当前配置都是配置的0cpu上的亲和
        numaNode = 0
        self._api_channel_sendcmd(channel, "lscpu")
        buff = self._api_channel_recv(channel)
        match = re.search(f"NUMA node{numaNode} CPU\(s\):\s+(\d+)[-,](\d+)", buff)
        if match is None:
            self.knet_print(f"获取网口{intface.logic} numa节点{numaNode}失败")
            self.knet_print(buff)
            return -1
        intface.numaMin = int(match.group(1))
        intface.numaMax = int(match.group(2))
        return 0

    def _get_interface_ip_and_mac(self, channel, int_info: KnetInterfaceInfo):
        """
            CN_name: 内部接口,获取接口对应的ip和mac
            AW_desc: 内部接口,获取接口对应的ip和mac
        """
        logic = int_info.logic
        self._api_channel_sendcmd(channel, f"ip addr show {logic}")
        buff = self._api_channel_recv(channel)
        if buff is None:
            self.knet_print(f"获取网口{logic} ip和mac信息失败")
            self.knet_print(buff)
            return -1
        try:
            mac = re.search("link/ether (.*) brd", buff).group(1)
            int_info.mac = mac
        except Exception:
            self.knet_print(f"获取{logic} mac信息失败:")
            self.knet_print(buff)
            return -1
        try:
            ip = re.search("inet (.*)/(\d+) ", buff).group(1)
            int_info.ip = ip
        except Exception:
            self.knet_print(f"获取{logic} ip信息失败:")
            self.knet_print(buff)
        return 0

    def _bindding_dpdk(self, channel, pci, drv):
        """
            CN_name: 内部接口,绑定Dpdk
            AW_desc: 内部接口,绑定Dpdk
        """
        self._api_channel_sendcmd(channel, "sudo modprobe vfio enable_unsafe_noiommu_mode=1")
        self._api_channel_sendcmd(channel, "sudo modprobe vfio-pci")
        self._api_channel_sendcmd(channel, "ldconfig")
        time.sleep(2)
        self._api_channel_sendcmd(channel, f"sudo dpdk-devbind.py -b {drv} {pci}")
        buff = self._api_channel_recv(channel)
        if "Error" in buff or "error" in buff:
            if "is not loaded" in buff:
                self._api_channel_sendcmd(channel, f"sudo dpdk-devbind.py -b {drv} {pci}")
                buff = self._api_channel_recv(channel)
                if "Error" in buff or "error" in buff:
                    self.knet_print("绑定dpdk失败: ")
                    return -1
                return 0
            self.knet_print("绑定dpdk失败: ")
            self.knet_print(buff)
            return -1
        return 0

    def _get_interface_driver_by_dpdk(self, info):
        """
            CN_name: 内部接口,获取接口driver
            AW_desc: 内部接口,获取接口driver
        """
        bind = re.search("drv=([\w-]+)", info)
        unbind = re.search("unused=([\w,-]+)", info)
        if not bind and not unbind:
            return ""
        if bind:
            if "hisdk3" in bind.group(1):
                return "hisdk3"
            elif "hns3" in bind.group(1):
                return '"hns3"'
            elif "hinic3" in bind.group(1):
                return '"hinic3"'
            elif "hinic5" in bind.group(1):
                return '"hinic5"'
            elif "hisdk5" in bind.group(1):
                return '"hisdk5"'
        if unbind:
            if "hisdk3" in unbind.group(1):
                return "hisdk3"
            elif "hns3" in unbind.group(1):
                return '"hns3"'
            elif "hinic3" in unbind.group(1):
                return '"hinic3"'
            elif "hisdk5" in unbind.group(1):
                return '"hisdk5"'
            elif "hinic5" in unbind.group(1):
                return "hisdk5"
        return ""

    # 退格/控制字符处理(remove_backspaces / remove_backspaces_single_line)
    # 与通道收发(create/delete/sendcmd/recv)统一由 base.ssh.SSHConnect 提供, 此处不再重复实现。

    def _api_get_interface_info(self, channel, pci) -> KnetInterfaceInfo:
        """
            CN_name: 内部接口,获取接口基本信息
            AW_desc: 内部接口,获取接口基本信息
        """
        intface = KnetInterfaceInfo()
        match = self._match_pci_and_logic(channel, pci)
        if match is None:
            # 可能是被dpdk接管了,解绑一下
            self.knet_bind_dpdk(channel, pci, "", False)
            self.knet_print(f"{pci} 没有找到对应接口,请检查是否被dpdk接管了,或先执行dpdk_bind解绑再获取接口信息")
            match = self._match_pci_and_logic(channel, pci)

        intface.pci = match[0]
        intface.logic = match[1]
        ret = self._get_interface_ip_and_mac(channel, intface)
        ret += self._get_interface_numa_nodes(channel, intface)
        self._get_interface_type(channel, intface)
        self.knet_print("获取到接口信息:")
        self.knet_print(f"type: {intface.type}, logic: {intface.logic}, pci: {intface.pci}, ip: {intface.ip}, "
                        f"mac: {intface.mac}, numaMin: {intface.numaMin}, numaMax: {intface.numaMax}")
        return intface

    def _api_prepare_bifur(self, ssh_host: SSHConnect):
        """
            CN_name: 使能流分叉
            AW_desc: 使能流分叉
            ssh_host:
                    desc: ssh_host
                    type: ssh obj
        """
        # 查看网卡队列和模板是否正确
        queue_num = ssh_host.execute_cmd("hinicadm3 cfg_data -i hinic0 | awk '{print $4}' | sed -n '6p'")[1]
        if int(queue_num) != 32:
            self.knet_print_failed(f"网卡队列数不为32个: {queue_num}")
            return -1

        # 查看网卡是否是模板3
        template = ssh_host.execute_cmd("hinicadm3 cfg_template -i hinic0 | awk '{print $7}' | sed -n '2p'")[1]
        if int(template) != 3:
            self.knet_print_failed("流分叉模板不为3")
            return -1

        # 使能流分叉
        ssh_host.execute_cmd("modprobe vfio enable_unsafe_noiommu_mode=1")
        ssh_host.execute_cmd("modprobe vfio-pci")
        result = ssh_host.execute_cmd("hinicadm3 traffic_bifur -i hinic0 -e 1")[1]
        if "Cmd success" not in result:
            self.knet_print_failed("使能流分叉失败")
            return -1

        return 0

    def _api_prepare_bond(self, ssh_host: SSHConnect, bond_ip, slave_1, slave_2):
        ssh_host.execute_cmd(f"ip addr flush dev {slave_1}")
        ssh_host.execute_cmd(f"ip addr flush dev {slave_2}")
        ssh_host.execute_cmd(f"ip link set dev {slave_1} down")
        ssh_host.execute_cmd(f"ip link set dev {slave_2} down")
        ssh_host.execute_cmd(f"sudo ip link add bond0 type bond mode 4 xmit_hash_policy 1 miimon 100 updelay 100 downdelay 100 lacp_rate fast")
        ssh_host.execute_cmd(f"sudo ip link set dev {slave_1} master bond0")
        ssh_host.execute_cmd(f"sudo ip link set dev {slave_2} master bond0")
        ssh_host.execute_cmd(f"sudo ip addr add {bond_ip}/24 dev bond0")
        ssh_host.execute_cmd(f"ip link set dev {slave_1} up")
        ssh_host.execute_cmd(f"ip link set dev {slave_2} up")
        ssh_host.execute_cmd(f"sudo ip link set dev bond0 up")

        interfaces = [slave_1, slave_2, "bond0"]
        for interface in interfaces:
            cmds = [
                f"ethtool -K {interface} lro on",
                f"ethtool -K {interface} tso on",
                f"ethtool -K {interface} rx on",
                f"ethtool -K {interface} tx on",
            ]
            for cmd in cmds:
                ssh_host.execute_cmd(cmd)

        ssh_host.execute_cmd(f"ethtool -G {slave_1} rx 1024 tx 1024")
        ssh_host.execute_cmd(f"ethtool -G {slave_2} rx 1024 tx 1024")

        ssh_host.execute_cmd("sysctl -w kernel.sched_wakeup_granularity_ns=4000000")

        time.sleep(10)  # 等待协商
        result = int(ssh_host.execute_cmd("cat /sys/class/net/bond0/speed")[1])
        if result != 200000:
            self.knet_print(f"bond口网速不为200g: {result}")
            return -1

        result = ssh_host.execute_cmd("ip addr show dev bond0 | grep UP")[1]
        if "state UP" not in result:
            self.knet_print("bond口没up起来")
            return -1

        return 0

    def _api_prepare_huge_pages(self, channel, page_nums=64, huge_page="512M"):
        """
            CN_name: 配置大页
            AW_desc: 配置大页
            channel:
                    desc: channel
                    type: ssh obj
            page_nums:
                    desc: 大页个数
                    type: int
            huge_page:
                    desc: 大页值
                    type: str
        """
        if huge_page == "512M":
            huge_page = "524288kB"
            dpdk_huge_page = "512Mb"
        elif huge_page == "1G":
            huge_page = "1048576kB"
            dpdk_huge_page = "1Gb"
        elif huge_page == "2048K":
            huge_page = "2048kB"
            dpdk_huge_page = "2Mb"
        else:
            self.knet_print(f"配置大页失败,错误的入参:{huge_page}")

        self._api_channel_sendcmd(channel, "echo never > /sys/kernel/mm/transparent_hugepage/enabled")
        self._api_channel_sendcmd(channel, f"echo {page_nums} > /sys/devices/system/node/node0/hugepages/hugepages-{huge_page}/nr_hugepages")
        self._api_channel_sendcmd(channel, f"echo {page_nums} > /sys/devices/system/node/node1/hugepages/hugepages-{huge_page}/nr_hugepages")
        self._api_channel_sendcmd(channel, f"echo {page_nums} > /sys/devices/system/node/node2/hugepages/hugepages-{huge_page}/nr_hugepages")
        self._api_channel_sendcmd(channel, f"echo {page_nums} > /sys/devices/system/node/node3/hugepages/hugepages-{huge_page}/nr_hugepages")

        self._api_channel_sendcmd(channel, "dpdk-hugepages.py -s")
        result = self._api_channel_recv(channel, pure_output=True)
        huge_pages = re.findall("(\d+)\s+(\d+)\s+(\d+\w+)\s+(\d+\w+)", result)
        for pages in huge_pages:
            if int(pages[1]) != page_nums or pages[2] != dpdk_huge_page:
                self.knet_print("WARNING: 配置大页与实际生效个数不匹配")
        return 0


    """
        对外接口
    """
    @staticmethod
    def knet_print(output):
        """
            CN_name: knet打印输出
            AW_desc: knet打印输出
            Arg:
              output
                  desc: 要输出的内容
                  type: str
            Examples:
              import knetApi
              knetApi.knet_print("hello")
        """
        # 传字符串
        dpu_logging.info(output)

    @staticmethod
    def knet_print_failed(output):
        """
            CN_name: knet打印输出
            AW_desc: knet打印输出
            Arg:
              output
                  desc: 要输出的内容
                  type: str
            Examples:
              import knetApi
              knetApi.knet_print("hello")
        """
        dpu_logging.error(output)

    def knet_get_default_config(self):
        """
            CN_name: 获取knet_comm_conf默认配置
            AW_desc: 获取knet_comm_conf默认配置
        """
        conf_dict = {}
        for item in knet_default_config_list:
            key1 = item[0]
            key2 = item[1]
            default_value = item[3]

            if key2 is None:
                conf_dict[key1] = default_value
            else:
                if key1 not in conf_dict:
                    conf_dict[key1] = {}
                conf_dict[key1][key2] = default_value
        return conf_dict

    def knet_get_dtoe_default_config(self):
        """
            CN_name: 获取dtoe的knet_comm_conf默认配置
            AW_desc: 获取dtoe的knet_comm_conf默认配置
        """
        conf_dict = {}
        for item in knet_dtoe_config_list:
            key1 = item[0]
            key2 = item[1]
            default_value = item[3]

            if key2 is None:
                conf_dict[key1] = default_value
            else:
                if key1 not in conf_dict:
                    conf_dict[key1] = {}
                conf_dict[key1][key2] = default_value
        return conf_dict

    def get_redis_performance(self, result):
        """
            CN_name: 获取redis打流性能
            AW_desc: 获取redis打流性能
            Arg:
                result:
                    desc: 打流输出
                    type: str
            Examples:
                import knetApi
                knetApi.get_redis_performance(result)
        """
        match = re.search(r'(\d+(?:\.\d+)?)\s+requests per second', result)
        if match is None:
            self.knet_print_failed("获取redis打流性能失败")
            self.knet_print(result)
            return -1
        result = float(match.group(1))
        return result

    def knet_bind_dpdk(self, channel, pci, logic, bind):
        """
            CN_name: 网卡绑定dpdk或解绑
            AW_desc: 网卡绑定dpdk或解绑
            Arg:
                channel:
                    desc: 宿主机链接对象
                    type: channel object
                pci:
                    desc: 接口pci号
                    type: str
                logic:
                    desc: 接口名称
                    type: str
                driver:
                    desc: 接口驱动
                    type: str
                bind:
                    desc: 绑定或解绑
                    type: bool
            Examples:
                import knetApi
                knetApi.knet_bind_dpdk(ssh_obj, "0000:01:00.1", "sp670", True)
        """
        dpdk_find = None
        kernel_find = None
        other_find = None

        self._api_channel_sendcmd(channel, "dpdk-devbind.py -s")
        buff = self._api_channel_recv(channel, print_output=True)

        dpdk_regex = r"Network devices using DPDK-compatible driver\n=+(.*?)\n\n"
        dpdk_binding = re.search(dpdk_regex, buff, re.DOTALL)

        kernel_regex = r"Network devices using kernel driver\n=+(.*?)\n\n"
        kernel_binding = re.search(kernel_regex, buff, re.DOTALL)

        other_regex = r"Other Network devices\n=+(.*?)\n\n"
        other_binding = re.search(other_regex, buff, re.DOTALL)

        if dpdk_binding is not None:
            dpdk_find = re.search(r"%s.*" % pci, dpdk_binding.group(1))
            if dpdk_find is not None:
                driver = self._get_interface_driver_by_dpdk(dpdk_find.group(0))
        if kernel_binding is not None:
            kernel_find = re.search(r"%s.*" % pci, kernel_binding.group(1))
            if kernel_find is not None:
                driver = self._get_interface_driver_by_dpdk(kernel_find.group(0))
        if other_binding is not None:
            other_find = re.search(r"%s.*" % pci, other_binding.group(1))
            if other_find is not None:
                driver = self._get_interface_driver_by_dpdk(other_find.group(0))
        if bind:
            driver = "vfio-pci"

        # 分情况绑定网卡
        ret = 0
        if dpdk_find is not None:
            if bind:
                self.knet_print(f"dpdk已经接管网口{pci}")
                self.knet_print(dpdk_find.group(0))
            else:
                ret = self._bindding_dpdk(channel, pci, driver)
        elif kernel_find is not None:
            if not bind:
                self.knet_print(f"内核已经接管网口{pci}")
                self.knet_print(kernel_find.group(0))
            else:
                self._api_channel_sendcmd(channel, f"ip link set {logic} down")
                ret = self._bindding_dpdk(channel, logic, driver)
        elif other_find is not None:
            ret = self._bindding_dpdk(channel, pci, driver)
        else:
            self.knet_print(f"绑定DPDK时出错，没有找到接口{pci}")
            return
        self.knet_print(f"绑定/解绑了网口{pci}, option={bind}, drv={driver}, ret={ret}")

    def _api_get_process_pid(self, channel, process_name):
        processNameStart = process_name[0]
        processNameLeft = process_name[1:]
        cmd = """ps -ef | grep "[%s]%s" | awk '{pid=$2; $1=$2=$3=$4=$5=$6=$7=""; print pid "|" $0}'""" % (processNameStart, processNameLeft)
        self._api_channel_sendcmd(channel, cmd)
        buff = self._api_channel_recv(channel, pure_output=True)
        if buff == "":
            return [], []
        pids = []
        process_name = []
        for line in buff.split("\n"):
            if "|" not in line:
                continue
            if "#" in line:
                continue
            if "" == line:
                continue
            pid, name = line.split("|", 1)
            pids.append(int(pid))
            process_name.append(name)
        return pids, process_name

    @classmethod
    def redefine_and_start_vm(cls, ssh_obj, vm_xml, vm_name, vm_ip, xml_path="/home/images/"):
        """
            CN_name: 启动vm
            AW_desc: 启动vm
            ssh_host:
                    desc: ssh服务端
                    type: ssh obj
            vm_xml:
                    desc: vm配置文件
                    type: str
            vm_name:
                    desc: 虚机名
                    type: str
            vm_ip:
                    desc: 虚机本地ip
                    type: str
            xml_path:
                    desc: 文件路径
                    type: str
        """
        path = xml_path
        vm_xml_new = f"{vm_name}.xml"

        ssh_obj.execute_cmd(f"virsh destroy {vm_name};virsh undefine {vm_name} --nvram")
        time.sleep(1)

        buff = ssh_obj.execute_cmd(f"\cp -f {path}{vm_xml} {path}{vm_xml_new}")[1]
        if "No such file or directory" in buff:
            cls.knet_print(f"启动vm失败: 未找到xml文件")
            return 0
        time.sleep(1)

        buff = ssh_obj.execute_cmd(f"virsh define {path}{vm_xml_new}; virsh start {vm_name}")[1]
        if f"Domain {vm_name} started" not in buff and f"Domain '{vm_name}' started" not in buff:
            cls.knet_print(f"启动vm失败: 未成功启动")
            return -1

        time.sleep(20)  # 等待虚机启动
        count = 0
        while count < 10:
            buff = ssh_obj.execute_cmd(f"ping -c 2 {vm_ip}")[1]
            if "time=" in buff:
                break
            count += 1
            time.sleep(2)
        if count >= 10:
            cls.knet_print(f"启动vm失败: 虚机未通")
            return -1
        time.sleep(3)
        return 0

    @classmethod
    def destroy_and_undefine_vm(cls, ssh_obj, vm_name):
        """
            CN_name: 销毁虚机
            AW_desc: 销毁虚机
            ssh_host:
        """
        ssh_obj.execute_cmd(f"virsh destroy {vm_name};virsh undefine {vm_name} --nvram")

    @classmethod
    def get_iperf3_performance(cls, buff, p):
        """
            CN_name: 获取iperf3打流性能
            AW_desc: 获取iperf3打流性能
        """
        if p == 1:
            match = re.findall("\[[\s\d]+]\s+([\d\.]+-\d+\.\d+)\s+sec\s+([\d\.]+)\s+(\w+)\s+([\d\.]+)\s+(\w+)/sec", buff)
        else:
            match = re.findall("\[SUM]\s+([\d\.]+-\d+\.\d+)\s+sec\s+([\d\.]+)\s+(\w+)\s+([\d\.]+)\s+(\w+)/sec", buff)
        if match is None:
            return -1

        values = 0
        count = 0
        for single_perf in match[1:]:  # 从第1秒开始算
            if single_perf[4] == "bits":
                value = float(single_perf[3]) / 1024 / 1024 / 1024
            elif single_perf[4] == "Kbits":
                value = float(single_perf[3]) / 1024 / 1024
            elif single_perf[4] == "Mbits":
                value = float(single_perf[3]) / 1024
            elif single_perf[4] == "Gbits":
                value = float(single_perf[3])
            else:
                cls.knet_print_failed(f"iperf3单位未知: {single_perf[4]}")
                return -1
            values += value
            count += 1
        if count == 0:
            cls.knet_print_failed(f"iperf3打流失败: 未获取到打流数据")
            return -1
        avg = values / count
        return avg


class KnetChannel(SSHConnect, KnetApi):
    """
    knet 业务通道。

    直接继承 SSHConnect, 主机级操作(execute_cmd/run_cmd/... )与通道收发
    (channel_send_cmd/channel_recv_output/... )全部复用基类实现, 本类只保留
    knet 业务语义(knet_send_cmd / knet_recv_output 等)与 knet 相关路径、配置。

    构造入参(保持原有多重载语义):
        KnetChannel(ssh_obj)                                  复用已有 SSHConnect 的会话
        KnetChannel(knet_channel)                             复用另一个 KnetChannel 的会话与缓存配置
        KnetChannel(ssh_obj, user=..., ip=..., password=...)  在已有会话上再开一条通道(可指定虚机 ip/密码)
    """
    # 每一轮接收的等待间隔(s), knet 原有行为是 1s, 集中在这里便于统一调整
    recv_interval = 1

    @overload
    def __init__(self, ssh_obj: SSHConnect, user: str, ip: str, password: str, is_vm: bool) -> None:
        ...

    @overload
    def __init__(self, knet_channel: KnetChannel, user: str) -> None:
        ...

    def __init__(self, arg, user: str = "root", ip: str = "", password: str = "", is_vm: bool = False):
        self.current_path = os.path.dirname(os.path.realpath(__file__))
        # 虚机文件存放路径
        self.remote_items_path = "/home/images/"
        # 工作环境存放相关文件路径
        self.test_path = "/home/knet_test/"
        # knet cmc包存放路径
        self.knet_deploy_path = "/home/nfs/deploy/"
        # knet配置文件路径
        self.knet_conf_path = "/etc/knet/knet_comm.conf"
        # knet log路径
        self.knet_log_abs_path = "/var/log/knet/"
        self.knet_log_path = "/var/log/knet/knet_comm.log"
        # knet 转储功能相关路径
        self.knet_rsyslog_conf = "/etc/rsyslog.d/knet_rsyslog.conf"
        self.knet_logrotate_conf = "/etc/logrotate.d/knet"
        # redis 默认端口
        self.redis_port = 6379
        # redis 默认启动文件
        self.redis_conf = "/home/redis.conf"
        # excel性能表格数据路径
        self.excel_path = "/home/knet/testdata/"
        # 持久化文件路径
        self.persist_path = "/etc/knet/run/stats/"
        self.persist_file = "knet-persist.json"
        # 普通用户路径
        if user != "root":
            self.comm_user_path = f"/home/{user}/"
        # 接口信息,在condition.py中调用对应函数赋值
        self.int_info: KnetInterfaceInfo = None
        # 配置信息,在condition.py中调用对应函数赋值
        self.knet_comm_conf: dict = None
        # knet版本号
        self.knet_version = "1.4.0"
        # 临时本地ip
        self.temp_server_ip = "192.168.1.54"
        self.temp_client_ip = "192.168.1.56"

        if isinstance(arg, KnetChannel):
            knet_channel = arg
            self.is_vm = knet_channel.is_vm

            self.ssh = knet_channel.ssh
            self.ip = knet_channel.ip
            self.password = knet_channel.password
            self.user = knet_channel.user
            if user != "root":
                self.user = user
            self.int_info = knet_channel.int_info
            if knet_channel.knet_comm_conf is not None:
                self.knet_comm_conf = copy.deepcopy(knet_channel.knet_comm_conf)
            if knet_channel.int_info is not None:
                self.int_info = copy.deepcopy(knet_channel.int_info)
        elif isinstance(arg, SSHConnect):
            self.ssh = arg
            self.ip = self.ssh.host
            self.password = self.ssh.passwd
            if ip != "":
                self.ip = ip
            if password != "":
                self.password = password
            self.user = user
            self.is_vm = is_vm
        else:
            self.knet_print_failed(f"KnetChannel初始化错误,错误的入参:{type(arg)}")
            raise Exception("KnetChannel 初始化错误")

        # 与 SSHConnect 保持一致的连接参数(基类的主机级方法会用到)
        self.host = self.ip
        self.passwd = self.password
        self.invoke_client = None
        if self.is_vm:
            self.password = "xxx"

        self.knet_print(f"connecting: {self.ip}, {self.password}")
        self.channel = self.channel_login(self.ssh, self.user, self.ip, self.password, self.is_vm)

        self.knet_send_cmd(f"mkdir -p {self.test_path}")
        if self.user != "root":
            self.knet_send_cmd(f"export XDG_RUNTIME_DIR=/home/{self.user}/knet")

    def knet_channel_close(self):
        """
            CN_name: 关闭通道
            AW_desc: 关闭通道
        """
        self.knet_channel_stop_process()
        self.delete_channel(self.channel)

    def knet_send_cmd(self, cmd, time_out=60):
        """
            CN_name: 发送一条命令
            AW_desc: 发送一条命令
        """
        self.channel_send_cmd(self.channel, cmd, time_out)

    def knet_recv_output(self, special_end=None, wait_time=5, printing=True, pure_output=False):
        """
            CN_name: 获取命令输出
            AW_desc: 获取命令输出
        """
        return self.channel_recv_output(self.channel, special_end, wait_time, printing, pure_output,
                                        interval=self.recv_interval)

    def knet_send_recv(self, cmd, time_out=60, special_end=None, wait_time=5, printing=True, pure_output=False):
        """
            CN_name: 发送一条命令并获取输出
            AW_desc: 发送一条命令并获取输出
        """
        return self.channel_send_recv(self.channel, cmd, time_out, special_end, wait_time, printing, pure_output,
                                      self.recv_interval)

    def knet_send_cmd_get_ret(self, cmd, wait_time=5, time_out=60):
        """
            CN_name: 发送一条命令并获取其退出码
            AW_desc: 发送一条命令并获取其退出码
            Arg:
                cmd:
                    desc: 要执行的shell命令
                    type: str
                wait_time:
                    desc: 接收输出的最大等待轮数, 每轮1s
                    type: int
                time_out:
                    desc: 发送超时时间(s)
                    type: int
            Returns:
                (输出, 退出码) 元组; 未取到 ret 标记时退出码返回 -1
        """
        self.knet_send_cmd(f"{cmd}; echo ret:$?", time_out=time_out)
        output = self.knet_recv_output(wait_time=wait_time)
        matched = re.search(r"ret:(\d+)", output)
        ret = int(matched.group(1)) if matched else -1
        return output, ret

    def clean_environment(self):
        """
            CN_name: 清理环境
            AW_desc: 清理环境
        """
        self.knet_send_cmd("pkill redis-server")
        self.knet_send_cmd("pkill iperf3")
        self.knet_send_cmd("pkill knet_mp_daemon")
        return

    def knet_set_config(self, json_data, knet_conf_path="/etc/knet/knet_comm.conf"):
        """
            CN_name: 修改knet配置文件
            AW_desc: 修改knet配置文件
            Arg:
                json_data
                    desc: 修改好的json配置数据
                    type: dict
                knet_conf_path：
                    desc: knet的配置地址
                    type: str
            Examples:
                import knetApi
                knetApi.knet_set_conf(host1, json_data)
        """
        try:
            json_string = json.dumps(json_data)
        except Exception as e:
            self.knet_print_failed(f"配置文件转换出错:\n{json_data}")
            raise RuntimeError(f"执行失败: {e}") from e

        file_name = "knet_comm_autogen.conf"
        self.knet_send_cmd(f"echo -e '{json_string}' | jq . > {file_name}")
        self.knet_send_cmd(f"diff -u {knet_conf_path} {file_name}; echo 0")
        self.knet_recv_output()
        self.knet_send_cmd(f"\mv -f {file_name} {knet_conf_path}")
        return 0

    def knet_sh_ctl_scripts(self, option, which="all", path=""):
        """
            CN_name: 执行ctl脚本
            AW_desc: 执行ctl脚本
        """
        if path == "":
            path = os.path.join(self.knet_deploy_path, "Data-Acceleration*/")
        self.knet_send_cmd(f'sh {path}/knet_ctl.sh --{option} comm {which}; echo "ret:$?"')
        ret = self.knet_recv_output(wait_time=15)
        if "ret:0" not in ret:
            self.knet_print_failed(f"执行ctl脚本{option}失败")
            return -1

        if which == "all":
            if f"The knet-libknet package is {option}" not in ret or \
               f"The histackdp package is {option}" not in ret:
                self.knet_print_failed(f"执行ctl脚本{option}失败:\n{ret}")
                return -1
        elif which == "knet":
            if f"The knet-libknet package is {option}" not in ret:
                self.knet_print_failed(f"执行ctl脚本{option}失败:\n{ret}")
                return -1
        elif which == "histack":
            if f"The histackdp package is {option}" not in ret:
                self.knet_print_failed(f"执行ctl脚本{option}失败:\n{ret}")
                return -1
        return 0

    def knet_create_common_user(self, user_name="cap"):
        """
            CN_name: 创建普通用户
            AW_desc: 创建普通用户
        """
        if self.user != "root":
            self.knet_print_failed("创建普通用户需要root用户创建")
            return -1
        self.knet_send_cmd(f"useradd -m -s /bin/bash {user_name}")
        self.knet_send_cmd(f"id -u {user_name}")
        ret = self.knet_recv_output()
        if "no such user" in ret:
            self.knet_print_failed("创建普通用户失败:创建失败")
            return -1

        # 使用默认的
        self.knet_send_cmd(f"echo {user_name}:{self.password} | chpasswd")
        ret = self.knet_recv_output()
        if "err" in ret or "BAD PASSWORD" in ret:
            self.knet_print_failed("创建普通用户失败:BAD PASSWORD")
            return -1

        self.knet_send_cmd(f"tail -n 100 /etc/sudoers |grep {user_name} | grep ALL")
        ret = self.knet_recv_output(pure_output=True)
        if user_name not in ret:
            sudo_permission = f"{user_name}    ALL=(ALL)       NOPASSWD:ALL"
            self.knet_send_cmd(f"chmod +w /etc/sudoers")
            self.knet_send_cmd(f"echo '{sudo_permission}' >> /etc/sudoers")

        # 配置文件权限
        self.knet_send_cmd(f"sudo rm /etc/knet/run/knet_mp.sock")
        self.knet_send_cmd("chmod a+s /usr/lib64/librte_net_hinic3.so")

        return 0

    def knet_init_common_user(self, interface="0000:06:00.0", hugepage="1G"):
        """
            CN_name: 普通用户初次登录后执行的动作
            AW_desc: 普通用户初次登录后执行的动作
        """
        if self.user == "root":
            self.knet_print_failed("初始化普通用户失败:非普通用户")
            return -1
        comm_user = self.user

        self.knet_send_cmd(f"sudo mkdir -p /home/{comm_user}/hugepages")
        self.knet_send_cmd(f"sudo mkdir -p /home/{comm_user}/knet/dpdk/knet")
        self.knet_send_cmd(f"sudo readlink -f /sys/bus/pci/devices/{interface}/iommu_group")
        self.knet_send_cmd(f"sudo chown {comm_user}:{comm_user} /etc/knet/knet_comm.conf")
        self.knet_send_cmd(f"sudo chown -R {comm_user}:{comm_user} /etc/knet/")
        self.knet_send_cmd(f"sudo chown -R {comm_user}:{comm_user} /home/{comm_user}/knet")
        self.knet_send_cmd(f"sudo chown -R {comm_user}:{comm_user} /home/{comm_user}/hugepages")
        self.knet_send_cmd(f"sudo chown -R {comm_user}:{comm_user} /etc/knet/run/stats")

        self.knet_send_cmd("mount | grep huge")
        result = self.knet_recv_output()
        if f"/home/{comm_user}/hugepages" not in result:
            self.knet_send_cmd(f"sudo mount -t hugetlbfs -o pagesize={hugepage} hugetlbfs /home/{comm_user}/hugepages")
            ret = self.knet_recv_output()
            if "bad" in ret or "error" in ret:
                # 失败手动配置512M大页
                self.knet_send_cmd(f"sudo mount -t hugetlbfs -o pagesize=512M hugetlbfs /home/{comm_user}/hugepages")

        chown_list = [
            "/usr/lib64/libknet_frame.so",
            "/usr/lib64/libknet_core.so",
            "/usr/lib64/libhistackdp.so",
            "/usr/bin/knet_mp_daemon",
            "/usr/lib64/libdpstack.so"
        ]
        for chown_file in chown_list:
            self.knet_send_cmd(f"sudo chmod 550 {chown_file}")
            self.knet_send_cmd(f"sudo chown root:{comm_user} {chown_file}")


        self.knet_send_cmd(f"sudo chmod 555 /usr/lib64/libdpstack.so")
        self.knet_send_cmd(f"sudo chmod a+s /usr/lib64/libknet_frame.so")
        self.knet_send_cmd(f"sudo chmod a+s /usr/lib64/librte_net_hinic3.so")
        self.knet_send_cmd(f"sudo setcap cap_sys_rawio,cap_dac_read_search,cap_sys_admin+ep {self.comm_user_path}dumpcap")
        self.knet_send_cmd(f"sudo setcap 'cap_sys_rawio+p cap_net_admin+p cap_dac_read_search+p cap_ipc_lock+p  cap_sys_admin+p cap_net_raw+p cap_dac_override+p' /usr/bin/knet_mp_daemon")
        self.knet_send_cmd(f"sudo setcap 'cap_sys_rawio+p cap_net_admin+p cap_dac_read_search+p cap_ipc_lock+p  cap_sys_admin+p cap_net_raw+p cap_dac_override+p' /usr/local/bin/redis-server")

        self.knet_send_cmd("echo $XDG_RUNTIME_DIR")
        result = self.knet_recv_output()
        if "knet" not in result:
            self.knet_send_cmd(f"export XDG_RUNTIME_DIR=/home/{comm_user}/knet")
        return 0

    def knet_set_interface_conf(self, json_data, intface: KnetInterfaceInfo):
        """
            CN_name: 修改knet配置文件接口参数
            AW_desc: 修改knet配置文件接口参数
            Arg:
                json_data
                    desc: 修改好的json配置数据
                    type: dict
        """
        json_data["interface"]["bdf_nums"] = [f"{intface.pci}"]
        json_data["interface"]["mac"] = intface.mac
        json_data["interface"]["ip"] = intface.ip
        return

    def knet_get_env_config(self, path=""):
        """
            CN_name: 获取当前环境knet_comm_conf配置
            AW_desc: 获取当前环境knet_comm_conf配置
        """
        if path == "":
            path = self.knet_conf_path

        # jq会输出颜色转义字符,用cat过滤一下
        self.knet_send_cmd(f"jq -c -e . {path} | cat")
        buff = self.knet_recv_output(pure_output=True)
        try:
            json_data = json.loads(buff)
        except Exception:
            self.knet_print_failed("获取到非法json字符串")
            self.knet_print_failed(repr(buff))
            return None
        return json_data

    def knet_get_log_info(self, n=20, path=""):
        """
            CN_name: 获取knet日志信息
            AW_desc: 获取knet日志信息
        """
        if path == "":
            path = self.knet_log_path
        self.knet_send_cmd(f"tail -n {n} {path}")
        buff = self.knet_recv_output(pure_output=True)
        return buff

    def knet_get_self_config(self):
        """
            CN_name: 实例更新knet_comm_conf默认配置文件
            AW_desc: 实例更新knet_comm_conf默认配置文件
        """
        self.knet_comm_conf = self.knet_get_default_config()

    def knet_channel_start_process(self, cmd, expect_output, wait_time=10, back=False):
        """
            CN_name: 启动进程
            AW_desc: 启动进程
            Arg:
                cmd:
                    desc: 启动命令
                    type: str
                expect_output
                    desc: 期望输出,证明进程起来
                    type: str
        """
        if back:
            cmd = cmd + " &"

        self.knet_send_cmd(cmd)
        if back:
            time.sleep(3)
            result = self.knet_recv_output(wait_time=wait_time)
            self.knet_send_cmd("")
        else:
            result = self.knet_recv_output(wait_time=wait_time)

        if not re.search(expect_output, result):
            self.knet_print(f"cmd: {cmd} 未找到期望输出 {expect_output}")
            cmd = "tail -n 30 /var/log/knet/knet_comm.log"
            self.knet_send_cmd(cmd)
            self.knet_recv_output(wait_time=wait_time)
            return ""
        return result

    def knet_start_redis_server(self, ip, hijack=True, task_set="", redis_port="", wait_time=5, back=False):
        """
            CN_name: 启动redis-server进程
            AW_desc: 启动redis-server进程
            Arg:
                hijack:
                    desc: 是否劫持
                    type: bool
                task_set:
                    desc: 绑核, 例如"0-31"
                    type: str
        """
        if redis_port == "":
            redis_port = self.redis_port

        pre_cmd = ""
        if task_set != "":
            pre_cmd = f"taskset -c {task_set} "
            if hijack:
                pre_cmd = f"taskset -c {task_set} env "
        if hijack:
            if self.user != "root":
                pre_cmd = pre_cmd + "LD_PRELOAD=libknet_frame.so "
            else:
                pre_cmd = pre_cmd + "LD_PRELOAD=/usr/lib64/libknet_frame.so "

        # taskset -c 0-23 env LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf --bind xxx --port xxx
        cmd = pre_cmd + f"redis-server {self.redis_conf} --port {redis_port} --bind {ip}"
        result = self.knet_channel_start_process(cmd, "Ready to accept", wait_time, back)
        return result

    def knet_start_redis_benchmark(self, ip, t="get", c=100, n=1000000, r=1000000, d=0, threads=15, task_set="", redis_port="", loop=False):
        """
            CN_name: 启动redis benchmark打流
            AW_desc: 启动redis benchmark打流
            Arg:
                task_set:
                    desc: 绑核, 例如"0-31"
                    type: str
        """
        if redis_port == "":
            redis_port = self.redis_port

        pre_cmd = ""
        if task_set != "":
            pre_cmd = f"taskset -c {task_set} "

        pre_cmd = pre_cmd + f"redis-benchmark -h {ip} -p {redis_port} -t {t} -c {c} -n {n} -r {r} "
        if d != 0:
            pre_cmd = pre_cmd + f"-d {d} "
        if threads != 0:
            pre_cmd = pre_cmd + f"--threads {threads} "
        if cluster:
            pre_cmd = pre_cmd + f"--cluster "

        pre_cmd = pre_cmd + "-q "
        if loop:
            pre_cmd = pre_cmd + "-l "

        self.knet_send_cmd(pre_cmd)
        return 0

    def knet_redis_flushall(self, ip, port):
        """
            CN_name: redis清库
            AW_desc: redis清库
        """
        cmd = f"redis-cli -h {ip} -p {port} flushall"
        self.knet_send_cmd(cmd)
        ret = self.knet_recv_output()
        if "OK" in ret:
            return 0
        if "replica" in ret:
            return 0
        self.knet_channel_stop_process()
        return -1


    def knet_start_iperf3_server(self, ip, port, hijack=True, task_set="", wait_time=5, back=False):
        """
            CN_name: 启动iperf3 server进程
            AW_desc: 启动iperf3 server进程
            Arg:
                hijack:
                    desc: 是否劫持
                    type: bool
                task_set:
                    desc: 绑核, 例如"0-31"
                    type: str
        """
        pre_cmd = ""
        if task_set != "":
            pre_cmd = f"taskset -c {task_set} "
            if hijack:
                pre_cmd = f"taskset -c {task_set} env "
        if hijack:
            if self.user != "root":
                pre_cmd = pre_cmd + "LD_PRELOAD=libknet_frame.so "
            else:
                pre_cmd = pre_cmd + "LD_PRELOAD=/usr/lib64/libknet_frame.so "

        # taskset -c 0-23 env LD_PRELOAD=/usr/lib64/libknet_frame.so iperf3 -s -4 -p xxx -B xxx
        cmd = pre_cmd + f"iperf3 -s -4 -p {port} -B {ip}"

        result = self.knet_channel_start_process(cmd, f"Server listening on {port}", wait_time, back)
        return result

    def knet_start_iperf3_benchmark(self, ip, port, task_set="", run_time=0, run_bytes=0, pktlen=64, processes=1, udp=False, reverse=False):
        """
            CN_name: 启动iperf3 benchmark打流
            AW_desc: 启动iperf3 benchmark打流
            Arg:
                task_set:
                    desc: 绑核, 例如"0-31"
                    type: str
        """
        ret = self.test_remote_tcp_port(ip, port)
        if ret != 0:
            self.knet_print_failed("iperf3打流失败:对端端口不通")
            return -1

        pre_cmd = ""
        if task_set != "":
            pre_cmd = f"taskset -c {task_set} "
        else:
            pre_cmd = f"taskset -c 1-15 "

        if run_time != 0 and run_bytes != 0:
            self.knet_print_failed("iperf3打流参数错误:不能同时设置-t和-n")
            return -1
        elif run_time != 0:
            pre_cmd = pre_cmd + f"iperf3 -c {ip} -p {port} -b 0 -t {run_time} "
        elif run_bytes != 0:
            pre_cmd = pre_cmd + f"iperf3 -c {ip} -p {port} -b 0 -n {run_bytes} "
        else:
            self.knet_print_failed("iperf3打流参数错误:必须设置-t或-n")
            return -1

        if udp:
            pre_cmd = pre_cmd + f" -u "

        pre_cmd = pre_cmd + f"-l {pktlen} -P {processes}"
        if reverse:
            pre_cmd = pre_cmd + f" -R"

        # taskset -c 0-23 iperf3 -c xxx -p 10000 [-n 81920|-t 10] -l 64 -b 0 -P 1
        self.knet_send_cmd(pre_cmd)
        return 0

    def knet_telemetry_start(self):
        """
            CN_name: 启动telemetry进程
            AW_desc: 启动telemetry进程
        """
        cmd = "dpdk-telemetry.py -f knet -i 1"
        buff = self.knet_channel_start_process(cmd, expect_output="Connected to application")
        return buff

    def knet_telemetry_get_item(self, key="", param="", wait_time=10):
        """
            CN_name: 获取telemetry数据
            AW_desc: 获取telemetry数据
        """
        cmd = f"{key},{param}"
        self.knet_send_cmd(cmd)
        ret = self.knet_recv_output(special_end="--> ", wait_time=wait_time+10, pure_output=True)
        try:
            json_data = json.loads(ret)
            json_data = json_data[key]
            return json_data
        except Exception:
            self.knet_print_failed("解析telemetry数据失败")
            self.knet_print(repr(ret))
            return None

    def knet_channel_stop_process(self, wait_time=5, print_output=False):
        """
            CN_name: 停止进程
            AW_desc: 停止进程
            Arg:
                channel:
                    desc: channel通道
                    type: ssh channel object
                cmd:
                    desc: 启动命令
                    type: str
                expect_output
                    desc: 期望输出,证明进程起来
                    type: str
            Examples:
                import knetApi
                knetApi.knet_channel_start_process(host1, vm1_control_ip, 6380 ,vm1_server_ip, host)
        """
        self.knet_print("进程退出中...")
        result = self.channel_recv_output(self.channel, wait_time=1, print_output=print_output,
                                          interval=self.recv_interval)
        self.channel_send_cmd(self.channel, '\x03')
        result2 = self.channel_recv_output(self.channel, wait_time=wait_time, print_output=print_output,
                                           interval=self.recv_interval)
        return result + result2

    def knet_get_self_int_info_by_pci(self, pci):
        """
            CN_name: 通过pci号获取网口信息
            AW_desc: 通过pci号获取网口信息
            Arg:
                pci:
                    desc: pci号
                    type: str
        """
        self.int_info = self._api_get_interface_info(self.channel, pci)
        return

    def knet_set_huge_pages(self, page_nums=2, page_size="1G"):
        """
            CN_name: 配置大页
            AW_desc: 配置大页
        """
        if page_size == "512M":
            huge_page = "524288kB"
            dpdk_huge_page = "512Mb"
        elif page_size == "1G":
            huge_page = "1048576kB"
            dpdk_huge_page = "1Gb"
        elif page_size == "2048K":
            huge_page = "2048kB"
            dpdk_huge_page = "2Mb"
        else:
            self.knet_print_failed(f"配置大页失败,错误的入参:{page_size}")
            return -1

        self.knet_send_cmd("echo never > /sys/kernel/mm/transparent_hugepage/enabled")
        if self.is_vm:
            self.knet_send_cmd(f"echo {page_nums} > /sys/kernel/mm/hugepages/hugepages-{huge_page}/nr_hugepages")
        else:
            self.knet_send_cmd(f"echo {page_nums} > /sys/devices/system/node/node0/hugepages/hugepages-{huge_page}/nr_hugepages")
            self.knet_send_cmd(f"echo {page_nums} > /sys/devices/system/node/node1/hugepages/hugepages-{huge_page}/nr_hugepages")
            self.knet_send_cmd(f"echo {page_nums} > /sys/devices/system/node/node2/hugepages/hugepages-{huge_page}/nr_hugepages")
            self.knet_send_cmd(f"echo {page_nums} > /sys/devices/system/node/node3/hugepages/hugepages-{huge_page}/nr_hugepages")

        self.knet_send_cmd("dpdk-hugepages.py -s")
        result = self.knet_recv_output(pure_output=True)
        huge_pages = re.findall("(\d+)\s+(\d+)\s+(\d+\w+)\s+(\d+\w+)", result)
        for pages in huge_pages:
            if int(pages[1]) != page_nums or pages[2] != dpdk_huge_page:
                self.knet_print("大页与配置的不匹配!")
                self.knet_print(result)
                return 0
        return 0


    def knet_set_temp_port(self, int_info: KnetInterfaceInfo):
        """
            CN_name: 临时端口配置
            AW_desc: 临时端口配置
        """
        self.knet_print("配置临时接口")
        self.knet_send_cmd(f"ip addr flush dev {int_info.logic}")
        self.knet_send_cmd(f"ip addr add {int_info.ip}/24 dev {int_info.logic}")
        self.knet_send_cmd(f"ip link set {int_info.logic} up")
        self.knet_send_cmd(f"ethtool -K {int_info.logic} lro on")
        self.knet_send_cmd(f"ethtool -K {int_info.logic} gro on")
        self.knet_send_cmd(f"ethtool -K {int_info.logic} tso on")
        self.knet_send_cmd(f"ethtool -K {int_info.logic} rx on")
        self.knet_send_cmd(f"ethtool -K {int_info.logic} tx on")

        return

    def knet_prepare_single_port(self, interface, ip):
        """
            CN_name: 给单个网口配置ip,lro等并up起来
            AW_desc: 给单个网口配置ip,lro等并up起来
            ssh_host:
                    desc: ssh_host
                    type: ssh obj
            interface:
                    desc: 网口逻辑口
                    type: str
            ip:
                    desc: 网口ip
                    type: str
        """
        self.knet_send_cmd(f"sudo ip addr add {ip}/24 dev {interface}")
        self.knet_send_cmd(f"ip link set dev {interface} up")

        cmds = [
            f"ethtool -K {interface} lro on",
            f"ethtool -K {interface} tso on",
            f"ethtool -K {interface} rx on",
            f"ethtool -K {interface} tx on",
        ]
        for cmd in cmds:
            self.knet_send_cmd(cmd)

        self.knet_send_cmd(f"ethtool -G {interface} rx 1024 tx 1024")
        self.knet_send_cmd(f"ip addr show dev {interface} | grep UP")
        result = self.knet_recv_output(pure_output=True)
        if "state UP" not in result:
            self.knet_print(f"{interface}口没up起来")
            return -1

        return 0


    def knet_set_single_bifur(self, intface: KnetInterfaceInfo):
        """
            CN_name: 配置单网口使能流分叉功能
            AW_desc: 配置单网口使能流分叉功能
            Arg:
                intface:
                    desc: 接口信息
                    type: KnetInterfaceInfo
        """
        if self.is_vm:
            self.knet_print_failed("当前为虚机环境，跳过此步骤")
            return -1

        ret = self.get_hinic_type()
        if ret == "hinic5":
            # 配置1872网卡的流分叉
            logic = intface.logic

            self.knet_unbind_dpdk_port(intface)
            if self.knet_prepare_single_port(intface.logic, intface.ip):
                return -1

            self.knet_send_cmd(f"ip link set {logic} down")
            time.sleep(1)
            self.knet_send_cmd(f"ethtool -L {logic} combined 32")
            time.sleep(1)
            self.knet_send_cmd(f"ethtool -L {logic} combined 32")
            time.sleep(1)

            self.knet_send_cmd(f"hinicadm5 traffic_bifur -i {logic} -t queue -n 32")
            ret = self.knet_recv_output()
            if "Set qpooling group success, group is 2" not in ret:
                return -1

            self.knet_send_cmd(f"hinicadm5 traffic_bifur -i {logic} -t queue -q")
            ret = self.knet_recv_output()
            if "traffic_bifur state is enablement" not in ret:
                return -1

            if self.knet_prepare_single_port(intface.logic, intface.ip):
                return -1
            return 0

        self.knet_send_cmd("sysctl -w kernel.sched_wakeup_granularity_ns=4000000")
        if self._api_prepare_bifur(self.ssh):
            return -1

        self.knet_unbind_dpdk_port(intface)
        if self.knet_prepare_single_port(intface.logic, intface.ip):
            return -1

        return 0

    def knet_set_dpdk_bind_port(self, interface: KnetInterfaceInfo):
        """
            CN_name: 绑定单网口绑定dpdk
            AW_desc: 绑定单网口绑定dpdk
            Arg:
                intface:
                    desc: 接口信息
                    type: KnetInterfaceInfo
        """
        self.knet_bind_dpdk(self.channel, interface.pci, interface.logic, True)

        time.sleep(1)
        self.knet_send_cmd(f"dpdk-devbind.py -s | grep {interface.pci}")
        buff = self.knet_recv_output()

        if "drv=vfio-pci" not in buff:
            self.knet_print(f"绑定dpdk失败")
            self.knet_print_failed(buff)
            return -1
        return 0

    def knet_unbind_dpdk_port(self, interface: KnetInterfaceInfo):
        """
            CN_name: 解绑定网口
            AW_desc: 解绑定网口
        """
        KnetApi.knet_print(f"开始解绑网口{interface.pci}...")
        self.knet_bind_dpdk(self.channel, interface.pci, interface.logic, False)
        time.sleep(1)
        self.knet_send_cmd(f"ip a | grep {interface.logic}")
        buff = self.knet_recv_output(pure_output=True)
        if interface.logic in buff:
            KnetApi.knet_print("解绑网口成功")
            return 0
        KnetApi.knet_print_failed(f"解绑网口失败")
        return 1

    def knet_start_dumpcap(self, dump_path="", w="", c=0, interface="", extra=""):
        """
            CN_name: 启动dumpcap抓包进程
            AW_desc: 启动dumpcap抓包进程
        """
        if dump_path == "":
            dump_path = self.test_path + "dumpcap"
        if interface == "":
            interface = self.int_info.pci
        if w == "":
            w = "dump_tmp.pcap"
        w = self.test_path + w

        self.knet_send_cmd(f"\\rm -f {w}")

        pktnum = ""
        if c != 0:
            pktnum = f"-c {c}"
        cmd = f'LD_PRELOAD=/usr/lib64/librte_net_hinic3.so {dump_path} -i {interface} {pktnum} -w "{w}" {extra}'

        self.knet_send_cmd(cmd)
        return w

    def get_process_pid(self, process_name):
        """
            CN_name: 获取进程pid号
            AW_desc: 获取进程pid号
            Arg:
                channel:
                    desc: 宿主机链接对象
                    type: channel object
                processName:
                    desc: 进程名
                    type: str
            举例:
                pid, process_name = channel.get_process_pid("mlx5")
                如果存在多个匹配到的进程名:
                [root@49108 wjj]# ps -ef | grep "[m]lx5"
                root        1044       2  0 Feb25 ?        00:00:00 [mlx5_lag]
                root        1045       2  0 Feb25 ?        00:00:00 [mlx5_lag_mp]
                root        1046       2  0 Feb25 ?        00:00:00 [mlx5_health0000]
                函数返回
                pid = [1044, 1045, 1046]
                process_name = ["mlx5_lag", "mlx5_lag_mp", "mlx5_health0000"]
        """
        return self._api_get_process_pid(self.channel, process_name)

    def get_env_cpu_cores(self):
        """
            CN_name: 获取环境cpu核数
            AW_desc: 获取环境cpu核数
        """
        self.knet_send_cmd("lscpu | grep CPU")
        result = self.knet_recv_output(pure_output=True)
        match = re.search("CPU\(s\):\s+(\d+)", result)
        if match:
            return int(match.group(1))
        return -1

    def ping_remote(self, ip, count=3, ping_time=2):
        """
            CN_name: ping对端
            AW_desc: ping对端
        """
        while ping_time > 0:
            self.knet_send_cmd(f"ping -c {count} {ip}")
            result = self.knet_recv_output(wait_time=20)
            if "time=" in result:
                return 0
            ping_time = ping_time - 1

        self.knet_print(f"ping失败,对端不通")
        return -1

    def test_remote_tcp_port(self, ip, port):
        """
            CN_name: 检测对端tcp端口是否在监听
            AW_desc: 检测对端tcp端口是否在监听
        """
        self.knet_send_cmd(f"nc -w 5 -zv {ip} {port}")
        ret = self.knet_recv_output()
        if "TIMEOUT" in ret or "Connection refused" in ret or "No route to host" in ret:
            return -1
        if "Connected to" not in ret:
            return -1
        return 0

    def write_excel_bifur_bond_perf(self, test_case, case, base_value, cur_value):
        """
            CN_name: 填充bond卸载性能数据到excel
            AW_desc: 填充bond卸载性能数据到excel
        """
        now = datetime.datetime.now(tz=datetime.timezone.utc)
        formatted_time = now.strftime("%Y-%m-%d %H:%M:%S")
        DataProcess.fill_excel(sheet_name=test_case,
                               data_dict={'field_name': ["时间", "测试场景", "并发/包长", "基线值", "实测值"],
                                          '时间': formatted_time,
                                          '测试场景': test_case,
                                          "并发/包长": case,
                                          '基线值': base_value,
                                          '实测值': cur_value},
                               excel_extension_name="bifur_bond_performance",
                               excel_dir=self.excel_path)

    def write_excel_redis_perf(self, sheet_name, ip, is_knet, option, perf, c, n, r, threads):
        """
            CN_name: 填充redis性能数据到excel
            AW_desc: 填充redis性能数据到excel
        """
        now = datetime.datetime.now(tz=datetime.timezone.utc)
        formatted_time = now.strftime("%Y-%m-%d %H:%M:%S")
        DataProcess.fill_excel(sheet_name=sheet_name,
                               data_dict={'field_name': ["时间", "环境", "请求数", "key", "线程数", "操作", "测试场景", "并发数", "值"],
                                          '环境': ip,
                                          '时间': formatted_time,
                                          '测试场景': "K-NET" if is_knet else "OS",
                                          '操作': option,
                                          '并发数': c,
                                          '请求数': n,
                                          'key': r,
                                          '线程数': threads,
                                          '值': perf},
                               excel_extension_name="redis_performance",
                               excel_dir=self.excel_path)

    def redis_benchmark_and_write_to_excel(self, ip, port, is_knet, option, c, cluster=False):
        """
            CN_name: redis打流并将结果写到excel
            AW_desc: redis打流并将结果写到excel
        """
        self.knet_redis_flushall(ip, port)
        time.sleep(2)
        if c > 1000:
            self.knet_send_cmd("ulimit -n 51026")

        # 打流10000000请求
        n = 10000000
        if cluster:
            threads = 30
        else:
            threads = 15
        if option == "set":
            r = 100000
        else:
            r = 10000000
        self.knet_start_redis_benchmark(ip,
                                        t=option,
                                        c=c,
                                        n=n,
                                        r=r,
                                        threads=threads,
                                        task_set=self.client_task_set,
                                        redis_port=port,
                                        cluster=cluster)
        time.sleep(30)

        ret = self.knet_recv_output(wait_time=120)
        perf = self.get_redis_performance(ret)
        self.write_excel_redis_perf(self.test_name,
                                    ip,
                                    is_knet,
                                    option,
                                    perf,
                                    c=c,
                                    n=n,
                                    r=r,
                                    threads=threads)
        return perf

    def get_process_cpu_and_mem_usage(self, pid):
        """
            CN_name: 获取进程cpu使用率和内存使用量
            AW_desc: 获取进程cpu使用率和内存使用量
        """
        self.knet_send_cmd(f"ps -p {pid} -o pid,ppid,%mem,%cpu,rss,etime,cmd")
        ret = self.knet_recv_output(pure_output=True)
        ret = ret.splitlines()
        for line in ret:
            if f"{pid}" in line:
                line = line.split()
                cpu_usage = line[3]
                mem_usage = line[4]
                return int(cpu_usage), int(mem_usage)
        self.knet_print_failed("获取进程cpu和内存使用率失败")
        return None, None

    def get_knet_cmc_pkt_name(self, path):
        """
            CN_name: 获取knet cmc包名
            AW_desc: 获取knet cmc包名
        """
        self.knet_send_cmd(f"ls -l {path} -d */ | grep KNET")
        ret = self.knet_recv_output(pure_output=True)
        match = re.search("(Data-Acc.*)/", ret)
        if match is None:
            self.knet_print_failed("未匹配到KNET包名")
            return None
        return match.group(1)

    def knet_open_rpm_install(self, path=""):
        """
            CN_name: 安装knet rpm包
            AW_desc: 安装knet rpm包
        """
        if path == "":
            path = os.path.join(self.knet_deploy_path, "knet/build/rpmbuild/RPMS/")
        file = os.path.join(path, f"knet-{self.knet_version}.aarch64.rpm")
        self.knet_send_cmd(f"rpm -Uvh {file} --force --nodeps")
        ret = self.knet_recv_output()
        if "100%" not in ret:
            self.knet_print_failed("安装knet rpm包失败")
            return -1
        return 0

    def knet_open_rpm_uninstall(self):
        """
            CN_name: 卸载knet rpm包
            AW_desc: 卸载knet rpm包
        """
        # 判断一下安装路径下有没有包，没有则不卸载了，防止恢复不了导致后面的用例失败
        path = os.path.join(self.knet_deploy_path, "knet/build/rpmbuild/RPMS/")
        rpm = os.path.join(path, f"knet-{self.knet_version}.aarch64.rpm")
        if not self.check_file_exist(rpm):
            return -1

        self.knet_send_cmd("rpm -e knet")
        self.knet_send_cmd("rpm -qa | grep knet")
        ret = self.knet_recv_output()
        if f"knet-{self.knet_version}" in ret:
            self.knet_print_failed("卸载knet rpm包失败")
            return -1
        return 0

    def knet_start_tperf(self, ip, port, tperf, threads, start_core, task_set=""):
        """
            CN_name: 启动tperf进程
            AW_desc: 启动tperf进程
        """
        cmd = ""
        if task_set:
            cmd += f"taskset -c {task_set} "
        cmd += f"{tperf} -s -l {ip} -p {port} -n {threads} -S {start_core}"

        ret = self.knet_channel_start_process(cmd, expect_output="Listening on", wait_time=10)
        if "failed" in ret:
            self.knet_print_failed("启动tperf失败")
            return ""
        return ret

    def get_tperf_performance(self, buff, run_type="write"):
        """
            CN_name: 获取tperf性能数据
            AW_desc: 获取tperf性能数据
        """
        if run_type == "write":
            w_pattern = re.compile(r'^\s*\d+\s+W\s+0\.000\s+read\s+Gbits/sec\s+([\d.]+)\s+write\s+Gbits/sec', re.MULTILINE)
        elif run_type == "read":
            w_pattern = re.compile(r'^\s*\d+\s+R\s+([\d.]+)\s+read\s+Gbits/sec\s+0\.000\s+write\s+Gbits/sec', re.MULTILINE)
        else:
            self.knet_print_failed("获取tperf性能数据失败,错误的type")
            return -1

        w_values = [float(x) for x in w_pattern.findall(buff)]

        w_values = w_values[1:] # 去掉第一个数据
        avg = sum(w_values) / len(w_values)

        return avg

    def get_tperf_latency(self, buff):
        """
            CN_name: 获取tperf时延数据
            AW_desc: 获取tperf时延数据
        """
        w_pattern = re.compile(r'avg=([\d.]+)us', re.MULTILINE)
        w_values = [float(x) for x in w_pattern.findall(buff)]

        w_values = w_values[1:] # 去掉第一个数据
        avg = sum(w_values) / len(w_values)

        return avg

    def check_env_bifur_enable(self):
        """
            CN_name: 检查环境是否使能流分叉
            AW_desc: 检查环境是否使能流分叉
        """
        if self.get_hinic_type() == "hinic5":
            self.knet_send_cmd(f"hinicadm5 traffic_bifur -i {self.int_info.logic} -t queue -q")
            ret = self.knet_recv_output(pure_output=True)
            if "traffic_bifur state is enablement" in ret:
                return True
            # 没有使能的话，直接使能
            ret = self.knet_set_single_bifur(self.int_info)
            if ret == 0:
                return True
            return False

        self.knet_send_cmd("hinicadm3 traffic_bifur -i hinic0 -q")
        ret = self.knet_recv_output(pure_output=True)
        if "traffic_bifur state is enablement now" in ret:
            return True
        return False

    def knet_set_up_bond_bifur(self, bond_ip, slave_1, slave_2):
        """
            CN_name: 配置SP670内核bond口
            AW_desc: 配置SP670内核bond口
            ssh_host:
                    desc: ssh_host
                    type: ssh obj
            slave_1:
                    desc: slave口1的逻辑口
                    type: str
            slave_2:
                    desc: slave口2的逻辑口
                    type: str
            bond_ip:
                    desc: bond口ip
                    type: str
        """
        return self._api_prepare_bond(self.ssh, bond_ip, slave_1, slave_2)

    def am_i_virtual_machine(self):
        self.knet_send_cmd("dmidecode -s system-manufacturer")
        buff = self.knet_recv_output()
        if "QEMU" in buff:
            return True
        return False

    def scp_remote_file_to_local(self, remote_path, remote_file):
        """
            CN_name: 将远程文件拷贝到本地临时目录下
            AW_desc: 将远程文件拷贝到本地临时目录下
            return:
                文件绝对路径
        """
        local_path = os.path.join(self.current_path, "temp_files")
        os.makedirs(local_path, exist_ok=True)
        ip = self.ip
        KnetChannel.knet_print(f"开始传输文件到本地: {remote_file} --> {local_path}")
        cmd = f'scp -o StrictHostKeyChecking=no root@{ip}:{remote_path}/{remote_file} {local_path}'
        output = subprocess.getoutput(cmd)
        KnetChannel.knet_print(output)
        if "error" in output or "failed" in output:
            KnetChannel.knet_print_failed(f"scp文件到本地失败")
            return ""

        return os.path.join(local_path, remote_file)

    def check_file_exist(self, file):
        self.knet_send_cmd(f"ls -al {file}")
        ret = self.knet_recv_output()
        if "No such file" in ret:
            return False
        return True

    def get_interface_packets_stats(self, interface):
        """
        查看网卡包统计
        """
        self.knet_recv_output()
        self.knet_send_cmd(f"ip -j -s link show dev {interface}")
        ret = self.knet_recv_output(pure_output=True)
        ret = json.loads(ret[1:-1])
        rx_bytes = ret["stats64"]["rx"]["bytes"]
        rx_packets = ret["stats64"]["rx"]["packets"]
        tx_bytes = ret["stats64"]["tx"]["bytes"]
        tx_packets = ret["stats64"]["tx"]["packets"]

        return [rx_bytes, rx_packets, tx_bytes, tx_packets]

    def arping(self, ip, logic, count=3):
        """
            CN_name: 发送arp报文探测
            AW_desc: 发送arp报文探测
        """
        self.knet_send_cmd(f"arping -c {count} -I {logic} {ip}")
        ret = self.knet_recv_output(wait_time=(count * 3))
        if "Received 0 response(s)" in ret:
            return -1
        return 0

    def get_hinic_type(self):
        """
            CN_name: 查看hinic类型
            AW_desc: 查看hinic类型
            ssh_host:
                    desc: ssh_host
                    type: ssh obj
        """
        self.knet_send_cmd("lsmod | grep hinic")
        hinic = self.knet_recv_output()
        # 不保证同时有多个hinic类型的情况下的正确性
        if "hinic3" in hinic:
            return "hinic3"
        elif "hinic5" in hinic:
            return "hinic5"
        else:
            self.knet_print_failed(f"未获取到hinic类型!")
            return ""

