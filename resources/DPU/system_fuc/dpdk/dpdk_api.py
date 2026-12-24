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

# -*- encoding: utf-8 -*-
"""DPDK 通道与 testpmd / rte_flow / 网卡操作接口。

- DpdkApi      : 通道原语、日志与纯解析工具（不直接操作业务通道）
- DpdkChannel  : 面向单台主机 SSH 通道的 testpmd、flow、网卡与环境操作
- Scapy/Nictool: 已拆分到 dpdk_scapy.py / dpdk_nictool.py，此处保留导出以兼容旧用例
"""
from __future__ import annotations
import copy
import itertools
import os
import random
import re
import time
from dataclasses import dataclass, replace

import paramiko
from typing import overload

from lib.dpu_logging import dpu_logging
from resources.DPU.base.ssh import SSHConnect

# 统一返回码：与旧框架 dpdk_nic_testpmd / dpdk_nic_common 的约定保持一致
RET_OK = 0
RET_ERR = 1


@dataclass
class TestpmdRunOptions:
    """testpmd_run 的参数集合，避免单个方法承载过长参数列表。"""

    testpmd: str = "dpdk-testpmd"
    dpdk_version: str = "21.11"
    cpu_list: str = "32-63"
    iova_mode: str = "pa"
    pci_No1: str = None
    pci_No2: str = None
    file_prefix: str = "dpdk1"
    nb_cores: int = None
    num: int = 8192
    rxq: int = 16
    txq: int = 16
    rxd: int = 1024
    txd: int = 1024
    hairpinq: str = None
    hairpin_mode: int = None
    hairpin_map: str = None
    parameter: str = None
    time_out: int = 10
    use24: bool = False
    burst: str = None


class DpdkInterfaceInfo():
    """网口接口信息：逻辑口、PCI、IP、MAC、NUMA 范围、型号与驱动。"""
    def __init__(self):
        """
            CN_name: 初始化
            AW_desc: 初始化
            Examples:
                import dpdkApi
                info = dpdkApi.DpdkInterfaceInfo()
        """
        self.logic = ""   # 逻辑口 enp125s0f0
        self.pci = ""     # pci号 7d:00.0
        self.ip = ""
        self.mac = ""
        self.driver = ""  # 网卡驱动

    def __repr__(self):
        """
            CN_name: 对象描述
            AW_desc: 对象描述
            Examples:
                import dpdkApi
                print(dpdkApi.DpdkInterfaceInfo())
        """
        return f"logic: {self.logic}, pci: {self.pci}, ip: {self.ip}, mac: {self.mac}"


class DpdkApi:
    """DPDK 接口基类：通道原语、日志输出与纯解析工具。"""
    def _api_channel_delete(self, channel):
        # 公共实现已上移到 base.ssh.SSHConnect
        return SSHConnect.delete_channel(self.ssh, channel)

    def _api_channel_recv(self, channel, special_end=None, wait_time=10, print_output=True, pure_output=False):
        # 公共实现已上移到 base.ssh.SSHConnect; 沿用原 0.5s 轮询间隔保持行为一致
        return SSHConnect.channel_recv_output(self.ssh, channel, special_end, wait_time,
                                              print_output, pure_output, interval=0.5)

    def _api_channel_sendcmd(self, channel, cmd, time_out=60):
        # 公共实现已上移到 base.ssh.SSHConnect
        return SSHConnect.channel_send_cmd(self.ssh, channel, cmd, time_out)

    @staticmethod
    def dpdk_print(output):
        """
            CN_name: 打印输出
            AW_desc: dpdk打印输出
            Arg:
                output
                    desc: 要输出的内容
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.dpdk_print("str")
        """
        dpu_logging.info(output)

    @staticmethod
    def dpdk_print_failed(output):
        """
            CN_name: 打印错误输出
            AW_desc: dpdk打印输出
            Arg:
                output
                    desc: 要输出的内容
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.dpdk_print_failed("str")
        """
        dpu_logging.error("----- DPDK PRINT ERROR -----\n%s" % output)

    def get_random_qgroup(self, num=1):
        """
            CN_name: 随机队列组
            AW_desc: 随机队列组
            Arg:
                num
                    desc: 数量
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.get_random_qgroup(0)
        """
        queues = list(range(16))
        queue_subsets = []
        for r in range(len(queues) + 1):
            for subset in itertools.combinations(queues, r):
                queue_subsets.append(subset)
        random_queue_subsets = random.sample(queue_subsets, num)
        return random_queue_subsets

    @staticmethod
    def _wait_polls(timeout):
        """
            CN_name: 超时换算
            AW_desc: 把旧框架的秒级超时换算为新通道的轮询次数（每次约 0.5s）。
            Arg:
                timeout
                    desc: 超时时间(s)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi._wait_polls(0)
        """
        return max(5, int(timeout * 2))

    def check_fdir(self, info, expect):
        """
            CN_name: 校验fdir结果
            AW_desc: 检查 fdir 查询结果中是否包含期望值。
            Arg:
                info
                    desc: 待检查的信息
                    type: str
                expect
                    desc: 期望值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.check_fdir(info, expect)
        """
        values = expect if isinstance(expect, list) else [expect]
        for value in values:
            if value not in info:
                return RET_ERR, ""
        return RET_OK, ""

    def check_get_packets(self, packets_before=None, packets_after=None, scaling=1, send_num=1):
        """
            CN_name: 校验收包计数
            AW_desc: 比较收包前后计数是否达到 scaling * send_num。
            Arg:
                packets_before
                    desc: 收包前计数
                    type: str
                packets_after
                    desc: 收包后计数
                    type: str
                scaling
                    desc: 缩放系数
                    type: int
                send_num
                    desc: 发送报文数
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.check_get_packets("str", "str", 0, 0)
        """
        packets_num = int(packets_after[0]) - int(packets_before[0])
        return (RET_OK if packets_num >= scaling * send_num else RET_ERR), packets_num

    def check_packet(self, old_packets, new_packets, send_packets):
        """
            CN_name: 校验报文计数
            AW_desc: 比较收包差值是否恰好等于发送数。
            Arg:
                old_packets
                    desc: 旧计数
                    type: str
                new_packets
                    desc: 新计数
                    type: str
                send_packets
                    desc: 发送报文数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.check_packet("str", "str", "str")
        """
        recve_packets = int(new_packets) - int(old_packets)
        return (RET_OK if recve_packets == send_packets else RET_ERR), recve_packets

    def message_tso_len_compare(self, mess_list, com_value):
        """
            CN_name: 比较TSO报文长度
            AW_desc: TSO 切片报文长度比较，返回超长列表。
            Arg:
                mess_list
                    desc: 报文长度列表
                    type: list
                com_value
                    desc: 比较阈值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.message_tso_len_compare([], "str")
        """
        err_list = [length for length in mess_list if int(str(length).strip()) > com_value]
        return (RET_OK if not err_list else RET_ERR), err_list

    def check_pkt_lro(self, len_list, com_value):
        """
            CN_name: 校验LRO报文长度
            AW_desc: LRO 聚合报文长度比较。
            Arg:
                len_list
                    desc: 报文长度列表
                    type: list
                com_value
                    desc: 比较阈值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.check_pkt_lro([], "str")
        """
        lro_list = [length for length in len_list if int(str(length).strip()) > com_value]
        retcode = RET_OK if len(lro_list) >= len(len_list) // 2 else RET_ERR
        return retcode, lro_list

    def check_cs(self, cs_list, check_value=None):
        """
            CN_name: 校验checksum
            AW_desc: 校验 checksum 列表。
            Arg:
                cs_list
                    desc: checksum 列表
                    type: list
                check_value
                    desc: 期望校验值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.check_cs([], "str")
        """
        if not check_value:
            check_value = "[correct]"
        return (RET_OK if any(check_value in item for item in cs_list) else RET_ERR), ""

    def get_checksum(self, cs_list, check_value=None):
        """
            CN_name: 获取checksum
            AW_desc: 旧名兼容：校验 checksum 列表。
            Arg:
                cs_list
                    desc: checksum 列表
                    type: list
                check_value
                    desc: 期望校验值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.get_checksum([], "str")
        """
        return self.check_cs(cs_list, check_value)

    def get_frame_length(self, length_list, com_value=None):
        """
            CN_name: 获取帧长度
            AW_desc: 旧名兼容：取报文长度列表或按阈值过滤。
            Arg:
                length_list
                    desc: 长度列表
                    type: list
                com_value
                    desc: 比较阈值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.get_frame_length([], "str")
        """
        if com_value is None:
            return length_list
        return [length for length in length_list if int(str(length).strip()) > com_value]



class DpdkChannel(SSHConnect, DpdkApi):
    """单台主机的 DPDK 通道：testpmd、rte_flow、网卡及环境操作。"""
    @overload
    def __init__(self, ssh_obj: SSHConnect, user: str, ip: str, password: str, is_vm: bool) -> None:
        ...

    @overload
    def __init__(self, dpdk_channel: DpdkChannel, user: str) -> None:
        ...

    def __init__(self, arg, user: str = "root", ip: str = "", password: str = "", is_vm: bool = False):
        """
            CN_name: 初始化
            AW_desc: 初始化
            Arg:
                arg
                    desc: SSHConnect 对象或已有 DpdkChannel
                    type: str
                user
                    desc: 登录用户名
                    type: str
                ip
                    desc: 主机 IP
                    type: str
                password
                    desc: 登录密码
                    type: str
                is_vm
                    desc: 是否为虚机
                    type: bool
            Examples:
                import dpdkApi
                channel = dpdkApi.DpdkChannel(ssh_obj)
        """
        self.current_path = os.path.dirname(os.path.realpath(__file__))
        # 虚机文件存放路径
        self.remote_items_path = "/home/images/"
        # 工作环境存放相关文件路径
        self.test_path = "/home/dpdk_test/"
        # dpdk cmc包存放路径
        self.dpdk_deploy_path = "/home/dpdk_test/dpdk/"
        # dpdk配置文件路径
        self.dpdk_conf_path = "/etc/dpdk/dpdk_comm.conf"
        # dpdk log路径
        self.dpdk_log_abs_path = "/var/log/dpdk/"
        self.dpdk_log_path = "/var/log/dpdk/dpdk_comm.log"
        # dpdk 转储功能相关路径
        self.dpdk_rsyslog_conf = "/etc/rsyslog.d/dpdk_rsyslog.conf"
        self.dpdk_logrotate_conf = "/etc/logrotate.d/dpdk"
        # redis 默认端口
        self.redis_port = 6379
        # redis 默认启动文件
        self.redis_conf = "/home/redis.conf"
        # excel性能表格数据路径
        self.excel_path = self.test_path
        # 持久化文件路径
        self.persist_path = "/etc/dpdk/run/stats/"
        self.persist_file = "dpdk-persist.json"
        # 默认服务端和客户端ip地址, 当环境没有配的时候默认配成这个
        self.default_server_ip = "192.168.1.11"
        self.default_client_ip = "192.168.1.12"
        # 普通用户路径
        if user != "root":
            self.comm_user_path = f"/home/{user}/"
        # 接口信息,在condition.py中调用对应函数赋值
        self.int_info: DpdkInterfaceInfo = None
        # 配置信息,在condition.py中调用对应函数赋值
        self.dpdk_comm_conf: dict = None

        # G.CLS.01: 先确定父类构造所需参数, 再显式调用父类 __init__。
        # 入参已携带可用 SSH 连接, 必须传 auto_connect=False 复用连接, 避免重复建链。
        if isinstance(arg, DpdkChannel):
            host, passwd = arg.ip, arg.password
            parent_user = arg.user if user == "root" else user
        elif isinstance(arg, SSHConnect):
            host, passwd = ip or arg.host, password or arg.passwd
            parent_user = user
        else:
            self.dpdk_print_failed(f"DpdkChannel初始化错误,错误的入参:{type(arg)}")
            raise Exception("DpdkChannel 初始化错误")

        super().__init__(host, passwd, parent_user, auto_connect=False)

        if isinstance(arg, DpdkChannel):
            dpdk_channel = arg
            self.is_vm = dpdk_channel.is_vm

            self.ssh = dpdk_channel.ssh
            self.ip = dpdk_channel.ip
            self.password = dpdk_channel.password
            self.user = parent_user
            self.int_info = dpdk_channel.int_info
            if dpdk_channel.dpdk_comm_conf is not None:
                self.dpdk_comm_conf = copy.deepcopy(dpdk_channel.dpdk_comm_conf)
            if dpdk_channel.int_info is not None:
                self.int_info = copy.deepcopy(dpdk_channel.int_info)
        else:
            self.ssh = arg
            self.ip = host
            self.password = passwd
            self.user = parent_user
            self.is_vm = is_vm

        # 通道创建走 base.ssh.SSHConnect 的公共实现(非root/虚机会在通道内二次登录)
        self.channel = SSHConnect.channel_login(self.ssh, self.ssh, self.user,
                                                self.ip, self.password, self.is_vm)

        self.dpdk_send_cmd(f"mkdir -p {self.test_path}")
        if self.user != "root":
            self.dpdk_send_cmd(f"export XDG_RUNTIME_DIR=/home/{self.user}/dpdk")

    def dpdk_channel_close(self):
        """
            CN_name: 关闭通道
            AW_desc: 关闭通道
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_channel_close()
        """
        self.dpdk_channel_stop_process()
        self._api_channel_delete(self.channel)

    def dpdk_send_cmd(self, cmd, time_out=60):
        """
            CN_name: 发送命令
            AW_desc: 发送一条命令
            Arg:
                cmd
                    desc: 要执行的命令
                    type: str
                time_out
                    desc: 超时时间(s)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_send_cmd("show port info 0", 0)
        """
        self._api_channel_sendcmd(self.channel, cmd, time_out)

    def dpdk_recv_output(self, special_end=None, wait_time=5, print_output=True, pure_output=False):
        """
            CN_name: 接收命令输出
            AW_desc: 获取命令输出
            Arg:
                special_end
                    desc: 特殊结束符
                    type: str
                wait_time
                    desc: 等待时间(s)
                    type: int
                print_output
                    desc: 是否打印输出
                    type: bool
                pure_output
                    desc: 是否返回纯净输出
                    type: bool
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_recv_output("str", 0, True, True)
        """
        return self._api_channel_recv(self.channel, special_end, wait_time, print_output, pure_output)

    def dpdk_send_recv(self, cmd, time_out=60, special_end=None, wait_time=5, print_output=True, pure_output=False):
        """
            CN_name: 发送命令并接收输出
            AW_desc: 发送一条命令,获取命令输出
            Arg:
                cmd
                    desc: 要执行的命令
                    type: str
                time_out
                    desc: 超时时间(s)
                    type: int
                special_end
                    desc: 特殊结束符
                    type: str
                wait_time
                    desc: 等待时间(s)
                    type: int
                print_output
                    desc: 是否打印输出
                    type: bool
                pure_output
                    desc: 是否返回纯净输出
                    type: bool
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_send_recv("show port info 0", 0, "str", 0, True, True)
        """
        self._api_channel_sendcmd(self.channel, cmd, time_out)

        return self._api_channel_recv(self.channel, special_end, wait_time, print_output, pure_output)

    def dpdk_channel_stop_process(self, wait_time=5, print_output=False):
        """
            CN_name: 停止进程
            AW_desc: 停止进程
            Arg:
                wait_time
                    desc: 等待时间(s)
                    type: int
                print_output
                    desc: 是否打印输出
                    type: bool
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_channel_stop_process(0, True)
        """
        self.dpdk_print("进程退出中...")
        result = self._api_channel_recv(self.channel, wait_time=1, print_output=print_output)
        self._api_channel_sendcmd(self.channel, '\x03')
        result2 = self._api_channel_recv(self.channel, wait_time=wait_time, print_output=print_output)
        return result + result2

    def get_numa_info(self, pf_name):
        """
            CN_name: 获取NUMA信息
            AW_desc: pf_name:创建VF设备的PF设备名
            Arg:
                pf_name
                    desc: PF 设备名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).get_numa_info("enp1s0f0")
        """

        retcode = -1

        # 1. 组装命令
        raw_numa = self.dpdk_send_recv(f"cat /sys/class/net/{pf_name}/device/numa_node")
        lines = raw_numa.strip().splitlines()
        numa_node = None
        for line in lines:
            stripped = line.strip()
            if stripped.isdigit():
                numa_node = stripped
                break

        if not numa_node:
            dpu_logging.error("Failed to extract NUMA node from: %s", repr(raw_numa))
            retcode = 1
        else:
            cmd = f'lscpu | grep "NUMA node{numa_node}"'
            raw_cpu = self.dpdk_send_recv(cmd)

            match = re.search(r'(\d+[-,]\d+)', raw_cpu)
            if not match:
                dpu_logging.error("Failed to extract CPU range from lscpu output: %s", repr(raw_cpu))
                retcode = 1
            else:
                cpu_range = match.group(1).split(',')[0]
                retcode = 0
                dpu_logging.info("网卡所在numa为%s，cpu范围为%s", numa_node, cpu_range)

        return cpu_range

    def create_vf_get_pcie_num(self, dev, vf_num=1, pattern_net="net", pattern_pcie=""):
        """
            CN_name: 创建VF并获取PCI地址
            AW_desc: pf_name:创建VF设备的PF设备名
            Arg:
                dev
                    desc: 网口名
                    type: str
                vf_num
                    desc: VF 数量
                    type: int
                pattern_net
                    desc: 网卡匹配模式
                    type: str
                pattern_pcie
                    desc: PCI 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).create_vf_get_pcie_num("enp1s0f0", 0, "str", "str")
        """
        # 1. 查询该PF无VF的pcie
        retcode = -1
        retstr = ""
        cmd = r"echo {} > /sys/class/net/{}/device/sriov_numvfs".format(0, dev)
        self.dpdk_send_cmd(cmd)
        retstr = self.dpdk_recv_output()

        # 2.无VF设备的pcie
        cmd_lspci = "lspci | grep {}".format(pattern_net)
        self.dpdk_send_cmd(cmd_lspci)
        retstr = self.dpdk_recv_output()
        if pattern_pcie:
            pcie_num_list_before = re.findall(pattern_pcie, retstr)
            DpdkChannel.dpdk_print(pcie_num_list_before)
        # 3.创建VF
        cmd = r"echo {} > /sys/class/net/{}/device/sriov_numvfs".format(vf_num, dev)
        self.dpdk_send_cmd(cmd)
        retstr = self.dpdk_recv_output()
        time.sleep(3)
        if vf_num == 0:
            retcode = 0

        elif "err" in retstr or "fail" in retstr:
            retcode = 1

        else:
            cmd_lspci = "lspci | grep {}".format(pattern_net)
            self.dpdk_send_cmd(cmd_lspci)
            retstr = self.dpdk_recv_output()
            if pattern_pcie:
                pcie_num_list_after = re.findall(pattern_pcie, retstr)
                DpdkChannel.dpdk_print(pcie_num_list_after)
            if pcie_num_list_after:
                retcode = 0
                retstr = [pcie_num for pcie_num in pcie_num_list_after if pcie_num not in pcie_num_list_before]


        return retstr

    def flow_create_rules(self, port_id=0, message="any", queue=None, action="rss types ipv4-tcp", level=None):
        """
            CN_name: 创建流规则
            AW_desc: 创建流规则
            Arg:
                port_id
                    desc: 端口号
                    type: int
                message
                    desc: 流规则 pattern
                    type: str
                queue
                    desc: 队列配置
                    type: str
                action
                    desc: 动作
                    type: str
                level
                    desc: 优先级
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_create_rules(0, "str", "str", "str", "str")
        """
        cmd = r"flow create {} ingress pattern {} / end actions {} ".format(port_id, message, action)
        if level is not None:
            cmd = cmd + " level {} ".format(level)
        if queue is not None:
            cmd = cmd + " {} / end".format(queue)
        else:
            cmd = cmd + " / end"

        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        output = self.dpdk_recv_output()
        return output, cmd

    def flow_destory_rules(self, port_id=0, rule_id=0):
        """
            CN_name: 删除流规则
            AW_desc: 删除流规则
            Arg:
                port_id
                    desc: 端口号
                    type: int
                rule_id
                    desc: 规则 ID
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_destory_rules(0, 0)
        """
        cmd = r"flow destroy {} rule {} ".format(port_id, rule_id)
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        output = self.dpdk_recv_output()
        return

    def flow_flush(self, port_id="all"):
        """
            CN_name: 清空流规则
            AW_desc: 清空流规则
            Arg:
                port_id
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_flush(0)
        """
        cmd = r"flow flush {} ".format(port_id)
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def testpmd_start(self, port_id=0, message="any", queue="3", action="rss types ipv4-tcp", level=None):
        # 1. 组装命令
        """
            CN_name: 启动testpmd转发
            AW_desc: 启动testpmd转发
            Arg:
                port_id
                    desc: 端口号
                    type: int
                message
                    desc: 流规则 pattern
                    type: str
                queue
                    desc: 队列配置
                    type: str
                action
                    desc: 动作
                    type: str
                level
                    desc: 优先级
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_start(0, "str", "str", "str", "str")
        """
        cmd = r"start"
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def management_vf(self, pf_name, vf_num=0):
        """
            CN_name: 管理VF设备
            AW_desc: pf_name:创建VF设备的PF设备名
            Arg:
                pf_name
                    desc: PF 设备名
                    type: str
                vf_num
                    desc: VF 数量
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).management_vf("enp1s0f0", 0)
        """

        cmd = "echo {} > /sys/class/net/{}/device/sriov_numvfs".format(vf_num, pf_name)
        self.dpdk_send_cmd(cmd)
        ret = self.dpdk_recv_output()

        return ret

    def testpmd_run(self, options=None, **kwargs):
        """
            CN_name: 启动testpmd
            AW_desc: pci_No1:第1个端口的bus号
            Arg:
                options
                    desc: 参数对象，未传时使用默认值
                    type: TestpmdRunOptions
                **kwargs
                    desc: 兼容旧调用的关键字参数，字段名同 TestpmdRunOptions
                    type: Any
                testpmd
                    desc: testpmd 可执行文件名
                    type: str
                dpdk_version
                    desc: DPDK 版本
                    type: str
                cpu_list
                    desc: CPU 核列表
                    type: str
                iova_mode
                    desc: IOVA 模式
                    type: str
                pci_No1
                    desc: 第 1 个端口 PCI 地址
                    type: str
                pci_No2
                    desc: 第 2 个端口 PCI 地址
                    type: str
                file_prefix
                    desc: file-prefix
                    type: str
                nb_cores
                    desc: 转发核数
                    type: int
                num
                    desc: 数量
                    type: int
                rxq
                    desc: RX 队列数
                    type: int
                txq
                    desc: TX 队列数
                    type: int
                rxd
                    desc: RX 队列深度
                    type: int
                txd
                    desc: TX 队列深度
                    type: int
                hairpinq
                    desc: hairpin 队列
                    type: str
                hairpin_mode
                    desc: hairpin 模式
                    type: str
                hairpin_map
                    desc: hairpin 映射
                    type: str
                parameter
                    desc: 附加参数
                    type: str
                time_out
                    desc: 超时时间(s)
                    type: int
                use24
                    desc: 是否使用 24 核版本
                    type: bool
                burst
                    desc: burst 大小
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_run(TestpmdRunOptions(pci_No1="0000:01:00.0"))
        """
        opts = options if options is not None else TestpmdRunOptions()
        unknown = set(kwargs) - set(TestpmdRunOptions.__dataclass_fields__)
        if unknown:
            raise TypeError("testpmd_run() got unexpected keyword arguments: {}".format(
                ", ".join(sorted(unknown))))
        if kwargs:
            opts = replace(opts, **kwargs)
        testpmd = opts.testpmd
        dpdk_version = opts.dpdk_version
        cpu_list = opts.cpu_list
        iova_mode = opts.iova_mode
        pci_No1 = opts.pci_No1
        pci_No2 = opts.pci_No2
        file_prefix = opts.file_prefix
        nb_cores = opts.nb_cores
        num = opts.num
        rxq = opts.rxq
        txq = opts.txq
        rxd = opts.rxd
        txd = opts.txd
        hairpinq = opts.hairpinq
        hairpin_mode = opts.hairpin_mode
        hairpin_map = opts.hairpin_map
        parameter = opts.parameter
        time_out = opts.time_out
        use24 = opts.use24
        burst = opts.burst

        if dpdk_version == "19.11" or dpdk_version == "20.11":
            pci_prefix = "-w"
        elif dpdk_version == "21.11":
            pci_prefix = "-a"

        if hairpin_mode == 0x12:
            testpmd = "dpdk-testpmd-pistar"
        if use24:
            testpmd = "dpdk-testpmd-pistar"

        # 1. 组装命令
        if pci_No2 is not None:
            cmd = r"{} {} {} {} {} -l {} --iova-mode={} --file-prefix={} --  --rxq={} --txq={} --rxd={} --txd={} -i".format(testpmd, pci_prefix, pci_No1, pci_prefix, pci_No2, cpu_list, iova_mode, file_prefix, rxq, txq, rxd, txd)
        elif pci_No1 is not None:
            cmd = r"{} {} {} -l {} --iova-mode={} --file-prefix={} --  --rxq={} --txq={} --rxd={} --txd={} -i ".format(testpmd, pci_prefix, pci_No1, cpu_list, iova_mode, file_prefix, rxq, txq, rxd, txd)
        else:
            cmd = r"{} -l {} --iova-mode={} --file-prefix={} --  --rxq={} --txq={} --rxd={} --txd={} -i ".format(testpmd, cpu_list, iova_mode, file_prefix, rxq, txq, rxd, txd)


        if hairpinq is not None:
            cmd = cmd + " --hairpinq={}".format(hairpinq)
        if hairpin_mode is not None:
            cmd = cmd + " --hairpin-mode={}".format(hairpin_mode)
        if hairpin_map is not None:
            cmd = cmd + " --hairpin-map={}".format(hairpin_map)
        if nb_cores is not None:
            cmd = cmd + " --nb-cores={}".format(nb_cores)
        if burst is not None:
            cmd = cmd + " --burst={}".format(burst)
        if parameter is not None:
            cmd = cmd + parameter
        time.sleep(2)
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        ret = self.dpdk_recv_output()
        return ret

    def testpmd_quit(self):
        """
            CN_name: 退出testpmd
            AW_desc: 退出testpmd
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_quit()
        """

        # 1. 组装命令
        cmd = r"quit"
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def tcam_extend(self, function='hinic0', option='on'):
        """
            CN_name: 配置TCAM扩展
            AW_desc: function:网卡物理端口
            Arg:
                function
                    desc: 网卡物理端口
                    type: str
                option
                    desc: 配置选项
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).tcam_extend("str", "on")
        """
        if option == 'on':
            option = '1'
        else:
            option = '0'

        # 1. 组装命令
        cmd = r"hinicadm3 tcam_extend -i {} -s {}".format(function, option)
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()

    def testpmd_send_start(self):
        """
            CN_name: 下发start命令
            AW_desc: 下发start命令
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_send_start()
        """
        # 1. 组装命令
        cmd = r"start"
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def testpmd_send_stop(self):
        """
            CN_name: 下发stop命令
            AW_desc: 下发stop命令
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_send_stop()
        """
        # 1. 组装命令
        cmd = r"stop"
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def testpmd_set_mtu(self, port_id, value=1500):
        """
            CN_name: 设置MTU
            AW_desc: 设置MTU
            Arg:
                port_id
                    desc: 端口号
                    type: int
                value
                    desc: 设置值
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_mtu(0, 1)
        """
        # 1. 组装命令
        cmd = r"port config mtu {} {}".format(port_id, value)

        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        retstr = self.dpdk_recv_output()

        # 3. 做全局级别的判断然后返回
        if "Set MTU failed" in retstr:
            ret = -1
        elif "mtu cannot be less than 64" in retstr:
            ret = -1
        else:
            ret = 0

        return ret, retstr

    def testpmd_show_port_stats(self, port_id, pattern=None):
        """
            CN_name: 查询端口统计信息
            AW_desc: 查询端口统计信息
            Arg:
                port_id
                    desc: 端口号
                    type: int
                port_option
                    desc: 端口操作类型
                    type: str
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                show port stats 0
                ######################## NIC statistics for port 0  ########################
                RX-packets: 0          RX-missed: 200        RX-bytes:  0
                RX-errors: 0
                RX-nombuf:  0
                TX-packets: 0          TX-errors: 0          TX-bytes:  0

                Throughput (since last show)
                Rx-pps:            0          Rx-bps:            0
                Tx-pps:            0          Tx-bps:            0
                ############################################################################
        """
        cmd = r"show port stats {}".format(port_id)
        ret = self.dpdk_send_recv(cmd)
        if pattern is None:
            return ret
        pattern = r"%s:\s+(\S+)" % pattern
        match = re.search(pattern, ret)
        if match:
            return int(match.group(1))
        else:
            return None

    def testpmd_show_port_xstats(self, port_id, pattern=None):
        """
            CN_name: 查询端口扩展统计信息
            AW_desc: show port xstats <port>，按 pattern 提取字段值
            Arg:
                port_id
                    desc: 端口号
                    type: int
                pattern
                    desc: 匹配模式/字段名前缀
                    type: str
            Examples:
                show port xstats 0
                rx_good_packets: 10
        """
        cmd = r"show port xstats {}".format(port_id)
        ret = self.dpdk_send_recv(cmd)
        if pattern is None:
            return ret
        pattern = r"%s:\s+(\S+)" % pattern
        match = re.search(pattern, ret)
        if match:
            return int(match.group(1))
        else:
            return None

    def testpmd_get_port_mac(self, port_id=0, timeout=3):
        """
            CN_name: 查询 testpmd 端口 MAC
            AW_desc: 从 show port info <port> 回显中解析 MAC address
            Arg:
                port_id
                    desc: 端口号
                    type: int
                timeout
                    desc: 等待回显超时时间(s)
                    type: int
            Returns:
                str: MAC 地址；解析失败返回 None
        """
        ret, output = self.testpmd_exec_cmd("show port info {}".format(port_id), timeout=timeout)
        if ret != 0:
            return None
        match = re.search(r"MAC address:\s*([0-9A-Fa-f:]{17})", output)
        return match.group(1) if match else None

    def rss_hash_type_judgment(self, port_id, pattern="None"):
        """
            CN_name: 判断RSS哈希类型
            AW_desc: 判断RSS哈希类型
            Arg:
                port_id
                    desc: 端口号
                    type: int
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).rss_hash_type_judgment(0, "str")
        """
        cmd = r"show port xstats {}".format(port_id)

        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        output = self.dpdk_recv_output()

        # 3. 做全局级别的判断然后返回
        pattern = r"rx_q(\d+)_packets:\s+(\d+)"

        ret = re.findall(pattern, output)
        count = sum(int(val) > 0 for _, val in ret)
        return count

    def testpmd_clear_states(self, port_id, port_option="stats", pattern="None"):
        """
            CN_name: 清除统计
            AW_desc: 清除统计
            Arg:
                port_id
                    desc: 端口号
                    type: int
                port_option
                    desc: 端口操作类型
                    type: str
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_clear_states(0, "str", "str")
        """
        # 1. 组装命令
        cmd = r"clear port {} {}".format(port_option, port_id)
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def testpmd_config_rss(self, port_id='all', action="all"):
        """
            CN_name: 配置RSS
            AW_desc: 配置RSS
            Arg:
                port_id
                    desc: 端口号
                    type: int
                action
                    desc: 动作
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_config_rss(0, "str")
        """
        # 1. 组装命令
        cmd = r"port config {} rss {}".format(port_id, action)
        # 2. 发送命令
        self.dpdk_send_cmd(cmd)
        self.dpdk_recv_output()
        return

    def rss_judgment(self, data, rule, num=2, qgroup_num=None):
        """
            CN_name: 判断RSS分流
            AW_desc: 判断RSS分流
            Arg:
                data
                    desc: 测试数据
                    type: str
                rule
                    desc: 规则内容
                    type: str
                num
                    desc: 数量
                    type: int
                qgroup_num
                    desc: 队列组数量
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).rss_judgment("str", rule, 0, "str")
        """
        if qgroup_num:
            queue_subset = list(range(qgroup_num))
        elif rule:
            queue_subset = re.search(r'queues ([\d ]+)', rule).group(1).split()

        ret = self.testpmd_show_port(data["port_id"], data["port_stats"])
        ret = re.findall(r"rx_q[0-9]{1,2}_packets:\s+(\d+)", ret)
        for queue in queue_subset:


            if ret[queue] == 0:
                return False
        return True

    def testpmd_exec_cmd(self, cmd, expect_str="testpmd> ", wait_rsp_timeout=10,
                         check_err=True, timeout=None):
        """
            CN_name: 执行testpmd命令
            AW_desc: 下发一条 testpmd 交互命令并返回 (retcode, retstr)。
            Arg:
                cmd
                    desc: 要执行的命令
                    type: str
                expect_str
                    desc: 期望结束符
                    type: str
                wait_rsp_timeout
                    desc: 等待响应超时(s)
                    type: int
                check_err
                    desc: 是否检查错误关键字
                    type: bool
                timeout
                    desc: 超时时间(s)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_exec_cmd("show port info 0", "str", 0, True, 0)
        """
        if timeout is not None:
            wait_rsp_timeout = timeout
        self.dpdk_send_cmd(cmd, wait_rsp_timeout)
        retstr = self.dpdk_recv_output(special_end=expect_str,
                                      wait_time=self._wait_polls(wait_rsp_timeout))
        retcode = RET_OK
        if check_err and ("HINIC:Hilink" in retstr or "Bad arguments" in retstr):
            retcode = RET_ERR
        return retcode, retstr

    def testpmd_show_fwd(self, port_id, port_option="stats", pattern=None):
        """
            CN_name: 查询转发统计
            AW_desc: show fwd 查询转发统计。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                port_option
                    desc: 端口操作类型
                    type: str
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_show_fwd(0, "str", "str")
        """
        retcode, retstr = self.testpmd_exec_cmd("show fwd {} {}".format(port_option, port_id), timeout=30)
        if retcode == RET_OK and pattern is not None:
            retstr = re.findall(pattern, retstr)
            if not retstr:
                retcode = RET_ERR
        return retcode, retstr

    def testpmd_port(self, port_option="stop"):
        """
            CN_name: 启停全部端口
            AW_desc: port start|stop all。
            Arg:
                port_option
                    desc: 端口操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_port("str")
        """
        return self.testpmd_exec_cmd("port {} all".format(port_option), timeout=30)

    def testpmd_part_port(self, port_id, port_option="stop"):
        """
            CN_name: 启停指定端口
            AW_desc: port start|stop <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                port_option
                    desc: 端口操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_part_port(0, "str")
        """
        return self.testpmd_exec_cmd("port {} {}".format(port_option, port_id), timeout=30)

    def testpmd_queue_port(self, port_id, queue, queue_id, port_option="stop"):
        """
            CN_name: 启停指定队列
            AW_desc: port <port> rxq|txq <qid> start|stop。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                queue
                    desc: 队列配置
                    type: str
                queue_id
                    desc: 队列号
                    type: int
                port_option
                    desc: 端口操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_queue_port(0, "str", 0, "str")
        """
        return self.testpmd_exec_cmd("port {} {} {} {}".format(port_id, queue, queue_id, port_option), timeout=30)

    def testpmd_set_port(self, port_id, port_option="link-down"):
        """
            CN_name: 设置端口状态
            AW_desc: set link-down|link-up port <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                port_option
                    desc: 端口操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_port(0, "str")
        """
        return self.testpmd_exec_cmd("set {} port {}".format(port_option, port_id), timeout=30)

    def testpmd_set_link_down(self, port):
        """
            CN_name: 设置端口link down
            AW_desc: set link-down port <port>。
            Arg:
                port
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_link_down(0)
        """
        return self.testpmd_exec_cmd("set link-down port {}".format(port), timeout=30)

    def testpmd_set_port_list(self, port_list):
        """
            CN_name: 设置端口列表
            AW_desc: set portlist <list>。
            Arg:
                port_list
                    desc: 端口列表
                    type: list
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_port_list([0])
        """
        return self.testpmd_exec_cmd("set portlist {}".format(port_list), timeout=30)

    def testpmd_set_mac(self, port_id, mac_addr):
        """
            CN_name: 设置MAC地址
            AW_desc: mac_addr set <port> <mac>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                mac_addr
                    desc: MAC 地址
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_mac(0, "")
        """
        return self.testpmd_exec_cmd("mac_addr set {} {}".format(port_id, mac_addr), timeout=30)

    def testpmd_add_mac(self, port_id, mac_addr):
        """
            CN_name: 添加MAC地址
            AW_desc: mac_addr add <port> <mac>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                mac_addr
                    desc: MAC 地址
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_add_mac(0, "")
        """
        return self.testpmd_exec_cmd("mac_addr add {} {}".format(port_id, mac_addr), timeout=30)

    def testpmd_remove_mac(self, port_id, mac_addr):
        """
            CN_name: 删除MAC地址
            AW_desc: mac_addr remove <port> <mac>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                mac_addr
                    desc: MAC 地址
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_remove_mac(0, "")
        """
        return self.testpmd_exec_cmd("mac_addr remove {} {}".format(port_id, mac_addr), timeout=30)

    def testpmd_add_mcast(self, port_id, mcast_addr):
        """
            CN_name: 添加组播MAC
            AW_desc: mcast_addr add <port> <mac>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                mcast_addr
                    desc: 组播 MAC 地址
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_add_mcast(0, "str")
        """
        return self.testpmd_exec_cmd("mcast_addr add {} {}".format(port_id, mcast_addr), timeout=30)

    def testpmd_set_allmulti(self, port_id, switch):
        """
            CN_name: 设置全组播
            AW_desc: set allmulti <port> on|off。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                switch
                    desc: 开关状态
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_allmulti(0, "on")
        """
        return self.testpmd_exec_cmd("set allmulti {} {}".format(port_id, switch), timeout=30)

    def testpmd_set_eth_peer(self, port, mac):
        """
            CN_name: 设置对端MAC
            AW_desc: set eth-peer <port> <mac>。
            Arg:
                port
                    desc: 端口号
                    type: int
                mac
                    desc: MAC 地址
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_eth_peer(0, "str")
        """
        return self.testpmd_exec_cmd("set eth-peer {} {}".format(port, mac), timeout=30)

    def testpmd_set_promisc(self, port_id, switch):
        """
            CN_name: 设置混杂模式
            AW_desc: set promisc <port|all> on|off。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                switch
                    desc: 开关状态
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_promisc(0, "on")
        """
        return self.testpmd_exec_cmd("set promisc {} {}".format(port_id, switch), timeout=30)

    def testpmd_offload(self, port_id, offload_type, expect_str=None):
        """
            CN_name: 查询卸载配置
            AW_desc: show port <port> <offload_type> configuration。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                offload_type
                    desc: 卸载类型
                    type: str
                expect_str
                    desc: 期望结束符
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_offload(0, "str", "str")
        """
        retcode, retstr = self.testpmd_exec_cmd(
            "show port {} {} configuration".format(port_id, offload_type), timeout=30)
        if expect_str is not None and expect_str not in retstr:
            retcode = RET_ERR
        return retcode, retstr

    def testpmd_queue_info(self, queue_type, port_id, qid, expect_str=None):
        """
            CN_name: 查询队列信息
            AW_desc: show <queue_type> info <port> <qid>。
            Arg:
                queue_type
                    desc: 队列类型
                    type: str
                port_id
                    desc: 端口号
                    type: int
                qid
                    desc: 队列号
                    type: int
                expect_str
                    desc: 期望结束符
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_queue_info("str", 0, 0, "str")
        """
        retcode, retstr = self.testpmd_exec_cmd(
            "show {} info {} {}".format(queue_type, port_id, qid), timeout=30)
        if expect_str is not None and expect_str not in retstr:
            retcode = RET_ERR
        return retcode, retstr

    def testpmd_set_mode(self, mode_option="rxonly"):
        """
            CN_name: 设置转发模式
            AW_desc: set fwd <mode>。
            Arg:
                mode_option
                    desc: 模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_mode("str")
        """
        return self.testpmd_exec_cmd("set fwd {}".format(mode_option), timeout=30)

    def testpmd_set_speed(self, port_id, speed=10000):
        """
            CN_name: 设置端口速率
            AW_desc: port config all speed <speed> duplex full。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                speed
                    desc: 速率(Mbps)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_speed(0, 0)
        """
        return self.testpmd_exec_cmd(
            "port config all speed {} duplex full".format(speed), timeout=30)

    def testpmd_vlan_set(self, switch, port_id, vlan_option="filter"):
        """
            CN_name: 设置VLAN过滤
            AW_desc: vlan set filter|strip|... <on|off> <port>。
            Arg:
                switch
                    desc: 开关状态
                    type: str
                port_id
                    desc: 端口号
                    type: int
                vlan_option
                    desc: VLAN 操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_vlan_set("on", 0, "str")
        """
        return self.testpmd_exec_cmd(
            "vlan set {} {} {}".format(vlan_option, switch, port_id), timeout=30)

    def testpmd_vlan_insert_on(self, port_id, vlan_id, vlan_option="set"):
        """
            CN_name: 开启VLAN插入
            AW_desc: tx_vlan set <port> <vlan>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                vlan_id
                    desc: VLAN ID
                    type: int
                vlan_option
                    desc: VLAN 操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_vlan_insert_on(0, 0, "str")
        """
        return self.testpmd_exec_cmd(
            "tx_vlan {} {} {}".format(vlan_option, port_id, vlan_id), timeout=30)

    def testpmd_vlan_insert_off(self, port_id, vlan_option="reset"):
        """
            CN_name: 关闭VLAN插入
            AW_desc: tx_vlan reset <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                vlan_option
                    desc: VLAN 操作类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_vlan_insert_off(0, "str")
        """
        return self.testpmd_exec_cmd(
            "tx_vlan {} {}".format(vlan_option, port_id), timeout=30)

    def testpmd_set_vlan_tag(self, vlan_id, port_id, dpdk_version=None, vlan_type="rx_vlan"):
        """
            CN_name: 添加VLAN标签
            AW_desc: rx_vlan add <vlan> <port>。
            Arg:
                vlan_id
                    desc: VLAN ID
                    type: int
                port_id
                    desc: 端口号
                    type: int
                dpdk_version
                    desc: DPDK 版本
                    type: str
                vlan_type
                    desc: VLAN 类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_vlan_tag(0, 0, "str", "str")
        """
        return self.testpmd_exec_cmd(
            "{} add {} {}".format(vlan_type, vlan_id, port_id), timeout=30)

    def testpmd_rm_vlan_tag(self, vlan_id, port_id, vlan_type="rx_vlan"):
        """
            CN_name: 删除VLAN标签
            AW_desc: rx_vlan rm <vlan> <port>。
            Arg:
                vlan_id
                    desc: VLAN ID
                    type: int
                port_id
                    desc: 端口号
                    type: int
                vlan_type
                    desc: VLAN 类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_rm_vlan_tag(0, 0, "str")
        """
        return self.testpmd_exec_cmd(
            "{} rm {} {}".format(vlan_type, vlan_id, port_id), timeout=30)

    def testpmd_vlan(self, port_id, vlan_id=""):
        """
            CN_name: 启用VLAN过滤
            AW_desc: vlan set filter on <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                vlan_id
                    desc: VLAN ID
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_vlan(0, 0)
        """
        return self.testpmd_exec_cmd("vlan set filter on {}".format(port_id), timeout=30)

    def testpmd_port_config(self, option, value, port_id="all"):
        """
            CN_name: 配置端口参数
            AW_desc: port config <port> <option> <value>。
            Arg:
                option
                    desc: 配置选项
                    type: str
                value
                    desc: 设置值
                    type: str
                port_id
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_port_config("on", 1, 0)
        """
        return self.testpmd_exec_cmd(
            "port config {} {} {}".format(port_id, option, value), timeout=30)

    def testpmd_set_csum_mode(self, csum_type, mode, port_id):
        """
            CN_name: 设置checksum模式
            AW_desc: csum set <type> <mode> <port>。
            Arg:
                csum_type
                    desc: checksum 类型
                    type: str
                mode
                    desc: 模式
                    type: str
                port_id
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_csum_mode("str", "on", 0)
        """
        return self.testpmd_exec_cmd(
            "csum set {} {} {}".format(csum_type, mode, port_id), timeout=30)

    def testpmd_set_parse_tunnel(self, port_id, mode="on"):
        """
            CN_name: 设置隧道解析
            AW_desc: csum parse-tunnel <on|off> <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                mode
                    desc: 模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_parse_tunnel(0, "on")
        """
        return self.testpmd_exec_cmd(
            "csum parse-tunnel {} {}".format(mode, port_id), timeout=30)

    def testpmd_clear_port(self, port_id, timeout=30):
        """
            CN_name: 清除端口统计
            AW_desc: clear port stats <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                timeout
                    desc: 等待回显超时时间(s)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_clear_port(0)
        """
        return self.testpmd_exec_cmd("clear port stats {}".format(port_id), timeout=timeout)

    def testpmd_clear_port_xstats(self, port_id, timeout=30):
        """
            CN_name: 清除端口扩展统计
            AW_desc: clear port xstats <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                timeout
                    desc: 等待回显超时时间(s)
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_clear_port_xstats(0)
        """
        return self.testpmd_exec_cmd("clear port xstats {}".format(port_id), timeout=timeout)

    def testpmd_port_run(self, port_option, port_id):
        """
            CN_name: 启停端口
            AW_desc: port start|stop <port>（与 testpmd_part_port 同义，保留旧名）。
            Arg:
                port_option
                    desc: 端口操作类型
                    type: str
                port_id
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_port_run("str", 0)
        """
        return self.testpmd_part_port(port_id, port_option)

    def testpmd_set_verbose(self, value):
        """
            CN_name: 设置日志级别
            AW_desc: set verbose <value>。
            Arg:
                value
                    desc: 设置值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_verbose(1)
        """
        return self.testpmd_exec_cmd("set verbose {}".format(value), timeout=30)

    def testpmd_tso_set(self, value, port, mode="tso"):
        """
            CN_name: 设置TSO
            AW_desc: tso|tso set <value> <port>。
            Arg:
                value
                    desc: 设置值
                    type: str
                port
                    desc: 端口号
                    type: int
                mode
                    desc: 模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_tso_set(1, 0, "on")
        """
        return self.testpmd_exec_cmd("{} set {} {}".format(mode, value, port), timeout=30)

    def testpmd_tso_offload(self, port, mode="tx_offload", value="on"):
        """
            CN_name: 配置TSO卸载
            AW_desc: port config <port> tx_offload tcp_tso <on|off>。
            Arg:
                port
                    desc: 端口号
                    type: int
                mode
                    desc: 模式
                    type: str
                value
                    desc: 设置值
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_tso_offload(0, "on", 1)
        """
        return self.testpmd_exec_cmd(
            "port config {} {} tcp_tso {}".format(port, mode, value), timeout=30)

    def testpmd_set_txpkts(self, pkts):
        """
            CN_name: 设置发送报文数
            AW_desc: set txpkts <pkts>。
            Arg:
                pkts
                    desc: 发送报文数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_txpkts("str")
        """
        return self.testpmd_exec_cmd("set txpkts {}".format(pkts), timeout=30)

    def testpmd_send_close(self, port_id="all"):
        """
            CN_name: 关闭端口
            AW_desc: port close <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_send_close(0)
        """
        return self.testpmd_exec_cmd("port close {}".format(port_id), timeout=30)

    def testpmd_flow_list(self, ids=0):
        """
            CN_name: 查询流规则列表
            AW_desc: flow list <ids>。
            Arg:
                ids
                    desc: 规则 ID
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_flow_list(0)
        """
        return self.testpmd_exec_cmd("flow list {}".format(ids), timeout=30)

    def testpmd_flow_flush(self, port_id=0):
        """
            CN_name: 清空流规则
            AW_desc: flow flush <port>。
            Arg:
                port_id
                    desc: 端口号
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_flow_flush(0)
        """
        return self.testpmd_exec_cmd("flow flush {}".format(port_id), timeout=200)

    def testpmd_clear_process(self):
        """
            CN_name: 清理testpmd进程
            AW_desc: 终止残留 testpmd 进程。
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_clear_process()
        """
        retstr = self.dpdk_send_recv("ps -elf | grep testpmd;pkill -9 testpmd")
        return RET_OK, retstr

    def testpmd_start_for_bifur(self, pci_No1, pci_No2=None, **kwargs):
        """
            CN_name: 启动分叉testpmd
            AW_desc: 流量分叉场景启动 testpmd。
            Arg:
                pci_No1
                    desc: 第 1 个端口 PCI 地址
                    type: str
                pci_No2
                    desc: 第 2 个端口 PCI 地址
                    type: str
                iova_mode
                    desc: IOVA 模式
                    type: str
                file_prefix
                    desc: file-prefix
                    type: str
                rxq
                    desc: RX 队列数
                    type: int
                txq
                    desc: TX 队列数
                    type: int
                rxd
                    desc: RX 队列深度
                    type: int
                txd
                    desc: TX 队列深度
                    type: int
                nb_cores
                    desc: 转发核数
                    type: int
                mbuf
                    desc: mbuf 大小
                    type: str
                paramkargs
                    desc: 附加参数
                    type: str
                start
                    desc: 是否自动 start
                    type: bool
                **kwargs
                    desc: 其余可选参数（iova_mode/file_prefix/rxq/txq/rxd/txd/nb_cores/mbuf/paramkargs/start），按关键字传入
                    type: Any
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_start_for_bifur("0000:01:00.0", "0000:02:00.0", rxq=8)
        """
        iova_mode = kwargs.pop("iova_mode", "pa")
        file_prefix = kwargs.pop("file_prefix", "dpdk1")
        rxq = kwargs.pop("rxq", 8)
        txq = kwargs.pop("txq", 8)
        rxd = kwargs.pop("rxd", 1024)
        txd = kwargs.pop("txd", 1024)
        nb_cores = kwargs.pop("nb_cores", 7)
        mbuf = kwargs.pop("mbuf", None)
        paramkargs = kwargs.pop("paramkargs", None)
        start = kwargs.pop("start", True)
        if kwargs:
            raise TypeError("testpmd_start_for_bifur() got unexpected keyword arguments: {}".format(
                ", ".join(sorted(kwargs))))
        if pci_No2 is not None:
            cmd = ("dpdk-testpmd --iova-mode={} -a {} -a {} --file-prefix={} -c 0xffff -n {} "
                   "-- --rxq={} --txq={} --rxd={} --txd={} --nb-cores={} -i").format(
                iova_mode, pci_No1, pci_No2, file_prefix, nb_cores, rxq, txq, rxd, txd, nb_cores)
        else:
            cmd = ("dpdk-testpmd --iova-mode={} -a {} --file-prefix={} -c 0xffff -n {} "
                   "-- --rxq={} --txq={} --rxd={} --txd={} --nb-cores={} -i").format(
                iova_mode, pci_No1, file_prefix, nb_cores, rxq, txq, rxd, txd, nb_cores)
        if mbuf is not None:
            cmd = cmd + " --mbuf-size={}".format(mbuf)
        if paramkargs is not None:
            cmd = cmd + " " + paramkargs
        self.dpdk_send_cmd(cmd, 20)
        retstr = self.dpdk_recv_output(special_end="testpmd>", wait_time=self._wait_polls(20))
        if "Enable promiscuous" in retstr or "Done" in retstr:
            retcode = RET_OK
            if start is True:
                self.testpmd_send_start()
        else:
            retcode = RET_ERR
        return retcode, retstr

    def testpmd_start_for_bifur2(self, pci_No1, pci_No2=None, pci_No3=None, pci_No4=None, **kwargs):
        """
            CN_name: 启动分叉性能testpmd
            AW_desc: 流量分叉性能场景启动 testpmd。
            Arg:
                pci_No1
                    desc: 第 1 个端口 PCI 地址
                    type: str
                pci_No2
                    desc: 第 2 个端口 PCI 地址
                    type: str
                pci_No3
                    desc: 第 3 个端口 PCI 地址
                    type: str
                pci_No4
                    desc: 第 4 个端口 PCI 地址
                    type: str
                iova_mode
                    desc: IOVA 模式
                    type: str
                rxq
                    desc: RX 队列数
                    type: int
                txq
                    desc: TX 队列数
                    type: int
                rxd
                    desc: RX 队列深度
                    type: int
                txd
                    desc: TX 队列深度
                    type: int
                nb_cores
                    desc: 转发核数
                    type: int
                paramkargs
                    desc: 附加参数
                    type: str
                start
                    desc: 是否自动 start
                    type: bool
                **kwargs
                    desc: 其余可选参数（iova_mode/rxq/txq/rxd/txd/nb_cores/paramkargs/start），按关键字传入
                    type: Any
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_start_for_bifur2("0000:01:00.0", "0000:02:00.0")
        """
        iova_mode = kwargs.pop("iova_mode", "pa")
        rxq = kwargs.pop("rxq", 4)
        txq = kwargs.pop("txq", 4)
        rxd = kwargs.pop("rxd", 1024)
        txd = kwargs.pop("txd", 1024)
        nb_cores = kwargs.pop("nb_cores", 4)
        paramkargs = kwargs.pop("paramkargs", None)
        start = kwargs.pop("start", True)
        if kwargs:
            raise TypeError("testpmd_start_for_bifur2() got unexpected keyword arguments: {}".format(
                ", ".join(sorted(kwargs))))
        pci_list = [pci for pci in (pci_No1, pci_No2, pci_No3, pci_No4) if pci is not None]
        cmd = "dpdk-testpmd --iova-mode={} ".format(iova_mode)
        cmd += " ".join("-a {}".format(pci) for pci in pci_list)
        cmd += (" -l 0-15 -- --rxq={} --txq={} --rxd={} --txd={} --nb-cores={} -i").format(
            rxq, txq, rxd, txd, nb_cores)
        if paramkargs is not None:
            cmd = cmd + " " + paramkargs
        self.dpdk_send_cmd(cmd, 20)
        retstr = self.dpdk_recv_output(special_end="testpmd>", wait_time=self._wait_polls(20))
        if "Enable promiscuous" in retstr or "Done" in retstr:
            retcode = RET_OK
            if start is True:
                self.testpmd_send_start()
        else:
            retcode = RET_ERR
        return retcode, retstr

    def testpmd_start_multi(self, pci_No1, core, rxq=16, txq=16, rxd=1024, txd=1024,
                            num_procs=3, proc_id=0, start=True):
        """
            CN_name: 启动多进程testpmd
            AW_desc: 多进程场景启动 testpmd。
            Arg:
                pci_No1
                    desc: 第 1 个端口 PCI 地址
                    type: str
                core
                    desc: CPU 核列表
                    type: str
                rxq
                    desc: RX 队列数
                    type: int
                txq
                    desc: TX 队列数
                    type: int
                rxd
                    desc: RX 队列深度
                    type: int
                txd
                    desc: TX 队列深度
                    type: int
                num_procs
                    desc: 进程数
                    type: int
                proc_id
                    desc: 进程 ID
                    type: int
                start
                    desc: 是否自动 start
                    type: bool
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_start_multi("str", "str", 0, 0, 0, 0, 0, 0, True)
        """
        pci = "-a {} ".format(pci_No1) if pci_No1 else ""
        cmd = ("export LD_LIBRARY_PATH=/usr/local/lib64/:$LD_LIBRARY_PATH && "
               "dpdk-testpmd -d librte_net_hinic3.so {pci}-l {core} --file-prefix=dpdk "
               "--proc-type=auto -- --rxq={rxq} --txq={txq} --rxd={rxd} --txd={txd} -i "
               "--num-procs={num_procs} --proc-id={proc_id}").format(
                   pci=pci, core=core, rxq=rxq, txq=txq, rxd=rxd, txd=txd,
                   num_procs=num_procs, proc_id=proc_id)
        self.dpdk_send_cmd(cmd, 30)
        retstr = self.dpdk_recv_output(special_end="testpmd>", wait_time=self._wait_polls(30))
        if "testpmd>" not in retstr:
            # 启动失败（进程崩溃/超时）：不要向 shell 发 start，原样带回失败现场
            self.dpdk_print_failed("testpmd 多进程启动失败(proc_id={}), 最近回显:\n{}".format(
                proc_id, "\n".join(retstr.strip().splitlines()[-15:])))
            return RET_ERR, retstr
        if start is True:
            self.testpmd_send_start()
        return RET_OK, retstr

    def testpmd_create_bonded(self, mode, socket):
        """
            CN_name: 创建bond端口
            AW_desc: 创建bond端口
            Arg:
                mode
                    desc: 模式
                    type: str
                socket
                    desc: socket ID
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_create_bonded("on", "str")
        """
        return self.testpmd_exec_cmd("create bonded device {} {}".format(mode, socket), timeout=30)

    def testpmd_add_bonding_slave(self, port, bonded_port):
        """
            CN_name: 添加bond成员口
            AW_desc: 添加bond成员口
            Arg:
                port
                    desc: 端口号
                    type: int
                bonded_port
                    desc: bond 端口
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_add_bonding_slave(0, "str")
        """
        return self.testpmd_exec_cmd("add bonding slave {} {}".format(port, bonded_port), timeout=30)

    def testpmd_show_bonding_config(self, bonded_port):
        """
            CN_name: 查询bond配置
            AW_desc: 查询bond配置
            Arg:
                bonded_port
                    desc: bond 端口
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_show_bonding_config("str")
        """
        return self.testpmd_exec_cmd("show bonding config {}".format(bonded_port), timeout=30)

    def testpmd_set_bonding(self, option, port, bonded_port):
        """
            CN_name: 设置bond参数
            AW_desc: 设置bond参数
            Arg:
                option
                    desc: 配置选项
                    type: str
                port
                    desc: 端口号
                    type: int
                bonded_port
                    desc: bond 端口
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_set_bonding("on", 0, "str")
        """
        return self.testpmd_exec_cmd("set bonding {} {} {}".format(option, port, bonded_port), timeout=30)

    def testpmd_remove_bonding_slave(self, port, bonded_port):
        """
            CN_name: 移除bond成员口
            AW_desc: 移除bond成员口
            Arg:
                port
                    desc: 端口号
                    type: int
                bonded_port
                    desc: bond 端口
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).testpmd_remove_bonding_slave(0, "str")
        """
        return self.testpmd_exec_cmd("remove bonding slave {} {}".format(port, bonded_port), timeout=30)

    def flow_create_message_type_rules(self, port_id=0, num="0xffffffff", sip="0x1020306",
                                       dip="0x1020306", message_type="any", queue_num=3,
                                       ip_type="ipv4", table_type=None, src=0):
        """
            CN_name: 创建报文类型流规则
            AW_desc: 按报文类型下发 fdir 队列规则。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                num
                    desc: 数量
                    type: int
                sip
                    desc: 源 IP
                    type: str
                dip
                    desc: 目的 IP
                    type: str
                message_type
                    desc: 报文类型
                    type: str
                queue_num
                    desc: 队列号
                    type: int
                ip_type
                    desc: IP 类型
                    type: str
                table_type
                    desc: 表类型
                    type: str
                src
                    desc: 源方向标志
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_create_message_type_rules(0, 0, "str", "str", "str", 0, "str", "str", 0)
        """
        self.testpmd_send_start()
        if table_type is not None:
            cmd = "flow create {} ingress pattern eth {} / {}end actions queue index {} / end".format(
                port_id, num, message_type, queue_num)
        elif src == 1:
            cmd = ("flow create {} ingress pattern eth / {} src mask {} src spec {} / {} / end "
                   "actions queue index {} / end").format(
                port_id, ip_type, num, sip, message_type, queue_num)
        elif src == 0:
            cmd = ("flow create {} ingress pattern eth / {} dst mask {} dst spec {} / {} / end "
                   "actions queue index {} / end").format(
                port_id, ip_type, num, dip, message_type, queue_num)
        else:
            cmd = ("flow create {} ingress pattern eth / {} src mask {} src spec {} dst mask {} "
                   "dst spec {} / {} / end actions queue index {} / end").format(
                port_id, ip_type, num, sip, num, dip, message_type, queue_num)
        retcode, retstr = self.testpmd_exec_cmd(cmd, wait_rsp_timeout=5)
        if "error" in retstr or "fail" in retstr or "Bad arguments" in retstr:
            retcode = -1
        return retcode, retstr

    def flow_create_rules_refer_l4proto(self, port_id=0, num="0xffffffff", sip="0x1020306",
                                        dip="0x1020306", message_type="any", queue_num=3,
                                        ip_type="ipv4", l4_proto=6, src=1):
        """
            CN_name: 创建引用L4协议流规则
            AW_desc: 在 L3 层引用 L4 协议字段下发 fdir 规则。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                num
                    desc: 数量
                    type: int
                sip
                    desc: 源 IP
                    type: str
                dip
                    desc: 目的 IP
                    type: str
                message_type
                    desc: 报文类型
                    type: str
                queue_num
                    desc: 队列号
                    type: int
                ip_type
                    desc: IP 类型
                    type: str
                l4_proto
                    desc: L4 协议号
                    type: int
                src
                    desc: 源方向标志
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_create_rules_refer_l4proto(0, 0, "str", "str", "str", 0, "str", 0, 0)
        """
        self.testpmd_send_start()
        if message_type == "any":
            if src == 0:
                cmd = ("flow create {} ingress pattern eth / {} dst mask {} dst spec {} proto "
                       "mask 0xff proto spec {} / end actions queue index {} / end").format(
                    port_id, ip_type, num, dip, l4_proto, queue_num)
            elif src == 1:
                cmd = ("flow create {} ingress pattern eth / {} src mask {} src spec {} proto "
                       "mask 0xff proto spec {} / end actions queue index {} / end").format(
                    port_id, ip_type, num, sip, l4_proto, queue_num)
            else:
                cmd = ("flow create {} ingress pattern eth / {} src mask {} src spec {} dst mask {} "
                       "dst spec {} proto mask 0xff proto spec {} / end actions queue index {} / end").format(
                    port_id, ip_type, num, sip, num, dip, l4_proto, queue_num)
        else:
            if src == 0:
                cmd = ("flow create {} ingress pattern eth / {} dst mask {} dst spec {} proto "
                       "mask 0xff proto spec {} / {} / end actions queue index {} / end").format(
                    port_id, ip_type, num, dip, l4_proto, message_type, queue_num)
            elif src == 1:
                cmd = ("flow create {} ingress pattern eth / {} src mask {} src spec {} proto "
                       "mask 0xff proto spec {} / {} / end actions queue index {} / end").format(
                    port_id, ip_type, num, sip, l4_proto, message_type, queue_num)
            else:
                cmd = ("flow create {} ingress pattern eth / {} src mask {} src spec {} dst mask {} "
                       "dst spec {} proto mask 0xff proto spec {} / {} / end actions queue index {} / end").format(
                    port_id, ip_type, num, sip, num, dip, l4_proto, message_type, queue_num)
        retcode, retstr = self.testpmd_exec_cmd(cmd, wait_rsp_timeout=5)
        if "error" in retstr:
            retcode = -1
        return retcode, retstr

    def flow_del_message_type_rules(self, port_id=0, value=0):
        """
            CN_name: 删除报文类型流规则
            AW_desc: 删除 fdir 规则。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                value
                    desc: 设置值
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_del_message_type_rules(0, 1)
        """
        retcode, retstr = self.testpmd_exec_cmd(
            "flow destroy {} rule {}".format(port_id, value), timeout=30)
        if "error" in retstr:
            retcode = RET_ERR
        return retcode, retstr

    def flow_create_rss_message_type_rules(self, port_id=0, num="0xffffffff", flow_type=None,
                                           queue_num=0, parm=None):
        """
            CN_name: 创建RSS报文类型流规则
            AW_desc: 按 flow_type 下发 rss/fdir/drop 规则。
            Arg:
                port_id
                    desc: 端口号
                    type: int
                num
                    desc: 数量
                    type: int
                flow_type
                    desc: 流规则类型
                    type: str
                queue_num
                    desc: 队列号
                    type: int
                parm
                    desc: 附加参数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_create_rss_message_type_rules(0, 0, "str", 0, "str")
        """
        self.testpmd_send_start()
        if flow_type == "rss":
            cmd = "flow create {} ingress pattern eth / {} / end actions rss queues {} end / end".format(
                port_id, num, queue_num)
        elif flow_type == "fdir":
            cmd = "flow create {} ingress pattern eth / {} / end actions queue index {} / end".format(
                port_id, num, queue_num)
        elif flow_type == "fdir-rss":
            cmd = "flow create {} ingress pattern eth / {} / end actions rss {} queues {} end / end".format(
                port_id, num, parm, queue_num)
        elif flow_type == "drop":
            cmd = "flow create {} ingress pattern eth {} / end actions drop / end".format(port_id, parm)
        elif flow_type == "other":
            cmd = "flow create {} ingress pattern eth / {} / end actions {} end / end".format(
                port_id, num, parm)
        else:
            return -1, "unsupported flow_type: {}".format(flow_type)
        retcode, retstr = self.testpmd_exec_cmd(cmd, wait_rsp_timeout=5)
        if "succeed" not in retstr and "created" not in retstr:
            retcode = -1
        return retcode, retstr

    def flow_createmessage_type_rules(self, rule):
        """
            CN_name: 创建完整流规则
            AW_desc: 下发一条完整 flow 规则命令。
            Arg:
                rule
                    desc: 规则内容
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).flow_createmessage_type_rules(rule)
        """
        self.testpmd_send_start()
        retcode, retstr = self.testpmd_exec_cmd(rule, wait_rsp_timeout=5)
        if "succeed" not in retstr and "created" not in retstr:
            retcode = -1
        return retcode, retstr

    def dpdk_bind_driver(self, pci, ko="vfio-pci"):
        """
            CN_name: 绑定DPDK驱动
            AW_desc: modprobe 驱动并把 PCI 绑定到该驱动。
            Arg:
                pci
                    desc: PCI 地址
                    type: str
                ko
                    desc: 驱动模块名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_bind_driver("0000:7d:00.0", "str")
        """
        self.dpdk_send_cmd("modprobe {}".format(ko))
        ret = self.dpdk_send_recv("dpdk-devbind.py -b {} {}".format(ko, pci))
        if "Error" in ret or "error" in ret:
            return RET_ERR, ret
        return RET_OK, ret

    def set_port_binding_driver(self, pci=None, ko="vfio-pci"):
        """
            CN_name: 设置端口绑定驱动
            AW_desc: 旧名兼容：绑定 PCI 驱动。
            Arg:
                pci
                    desc: PCI 地址
                    type: str
                ko
                    desc: 驱动模块名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).set_port_binding_driver("0000:7d:00.0", "str")
        """
        return self.dpdk_bind_driver(pci, ko)

    def change_pci_to_igb(self, pci, bind_type="vfio-pci"):
        """
            CN_name: 切换PCI到用户态
            AW_desc: 把 PCI 从内核态切到 DPDK 用户态（默认 vfio-pci）。
            Arg:
                pci
                    desc: PCI 地址
                    type: str
                bind_type
                    desc: 绑定驱动类型
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).change_pci_to_igb("0000:7d:00.0", "str")
        """
        self.dpdk_send_cmd("modprobe uio")
        self.dpdk_send_cmd("modprobe vfio")
        self.dpdk_send_cmd("modprobe vfio-pci")
        return self.dpdk_bind_driver(pci, bind_type)

    def _get_interface_driver_by_dpdk(self, info):
        """
            CN_name: 获取dpdk绑定/解绑时需要指定的驱动
            AW_desc: 获取dpdk绑定/解绑时需要指定的驱动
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

    def change_pci_to_hinic(self, pci):
        """
            CN_name: 切换PCI到内核态
            AW_desc: 把 PCI 从 DPDK 用户态切回内核态驱动。
            Arg:
                pci
                    desc: PCI 地址
                    type: str
                path
                    desc: 工具路径
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).change_pci_to_hinic("0000:7d:00.0", "str")
        """
        buff = self.dpdk_send_recv("dpdk-devbind.py -s")

        dpdk_regex = r"Network devices using DPDK-compatible driver\n=+(.*?)\n\n"
        dpdk_binding = re.search(dpdk_regex, buff, re.DOTALL)

        other_regex = r"Other Network devices\n=+(.*?)\n\n"
        other_binding = re.search(other_regex, buff, re.DOTALL)

        driver = ""
        if dpdk_binding is not None:
            dpdk_find = re.search(r"%s.*" % pci, dpdk_binding.group(1))
            if dpdk_find is not None:
                driver = self._get_interface_driver_by_dpdk(dpdk_find.group(0))
        if other_binding is not None:
            other_find = re.search(r"%s.*" % pci, other_binding.group(1))
            if other_find is not None:
                driver = self._get_interface_driver_by_dpdk(other_find.group(0))

        if driver == "":
            self.dpdk_print_failed(f"{pci}未找到需要绑定到内核的驱动")
            return RET_OK, buff

        ret = self.dpdk_send_recv(f"sudo dpdk-devbind.py -b {driver} {pci}")
        return RET_OK if "Error" not in ret else RET_ERR, ret

    def dev_down(self, dev):
        """
            CN_name: 关闭网口
            AW_desc: ifconfig <dev> down。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dev_down("enp1s0f0")
        """
        return self.dpdk_send_recv("ifconfig {} down".format(dev))

    def dev_up(self, dev):
        """
            CN_name: 拉起网口
            AW_desc: ifconfig <dev> up。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dev_up("enp1s0f0")
        """
        return self.dpdk_send_recv("ifconfig {} up".format(dev))

    def match_pci_and_logic(self, match):
        """
            CN_name: 获取pci和逻辑口关系,返回一个列表 [pci号, 逻辑号]
            AW_desc: 获取pci和逻辑口关系,返回一个列表 [pci号, 逻辑号]
        """
        cmd = """ls -al /sys/class/net/ | awk '{print $11}' | grep """ + match
        buff = self.dpdk_send_recv(cmd)
        pciMatch = re.search(".*devices.*/(.*)/net/(\w+)", buff)

        if pciMatch is None:
            self.dpdk_print_failed("获取信息失败")
            self.dpdk_print_failed(buff)
            return None
        else:
            return [pciMatch.group(1), pciMatch.group(2)]

    def get_mac_and_ip(self, dev):
        """
            CN_name: 获取MAC地址
            AW_desc: 查询网口 MAC 地址。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).get_mac("enp1s0f0")
        """
        buff = self.dpdk_send_recv(f"ip addr show {dev}")
        if buff is None:
            self.dpdk_print_failed(f"获取网口{dev} ip和mac信息失败")
            return "", ""
        mac = ""
        ip = ""
        try:
            mac = re.search("link/ether (.*) brd", buff).group(1)
        except Exception:
            self.dpdk_print_failed(f"获取{dev} mac信息失败:")
        try:
            ip = re.search("inet (.*)/(\d+) ", buff).group(1)
        except Exception:
            self.dpdk_print_failed(f"获取{dev} ip信息失败:")
        return mac, ip

    def get_interface_info(self, pci) -> DpdkInterfaceInfo:
        """
            CN_name: 内部接口,获取接口基本信息
            AW_desc: 内部接口,获取接口基本信息
        """
        intface = DpdkInterfaceInfo()
        match = self.match_pci_and_logic(pci)
        if match is None:
            # 可能是被dpdk接管了,解绑一下
            self.change_pci_to_hinic(pci)
            self.dpdk_print(f"{pci} 没有找到对应接口,请检查是否被dpdk接管了,或先执行dpdk_bind解绑再获取接口信息")
            match = self.match_pci_and_logic(pci)

        intface.pci = match[0]
        intface.logic = match[1]
        intface.mac, intface.ip = self.get_mac_and_ip(intface.logic)
        self.dpdk_print(f"[{self.ip}] 获取到接口信息: {intface}")
        return intface

    def get_ifconfig(self, dev):
        """
            CN_name: 获取ifconfig信息
            AW_desc: 返回 ifconfig 原始回显。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).get_ifconfig("enp1s0f0")
        """
        return self.dpdk_send_recv("ifconfig {}".format(dev))

    def dmesg_check(self, card="hinic0"):
        """
            CN_name: 检查dmesg错误
            AW_desc: 检查 dmesg 中驱动错误 / Call Trace / 段错误，返回 (retcode, retstr)。
            Arg:
                card
                    desc: 网卡名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dmesg_check("str")
        """
        raw = self.dpdk_send_recv("dmesg -c")
        lines = raw.splitlines()
        err_hits = []
        for line in lines:
            if (re.search(r"hinic|hisdk|ssdk|sssdk|sssnic", line, re.I)
                    and re.search(r"error|fail", line, re.I)):
                err_hits.append(line)
        crash_hits = [line for line in lines
                      if re.search(r"Call Trace|Oops|segfault|Segmentation fault", line, re.I)]
        retstr = "\n".join(err_hits + crash_hits)
        retcode = RET_ERR if (err_hits or crash_hits) else RET_OK
        return retcode, retstr

    def dpdk_get_hinic_type(self, dev="hinic0"):
        """
            CN_name: 获取网卡类型
            AW_desc: 通过 hinicadm3 info 判断网卡类型。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_get_hinic_type("enp1s0f0")
        """
        ret = self.dpdk_send_recv("hinicadm3 info | grep {}".format(dev))
        return ret

    def dpdk_write_mac_address(self, dev, mac_addr, tool_name="hinicadm3"):
        """
            CN_name: 写入MAC地址
            AW_desc: 通过工具写 MAC 地址。
            Arg:
                dev
                    desc: 网口名
                    type: str
                mac_addr
                    desc: MAC 地址
                    type: str
                tool_name
                    desc: 工具名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_write_mac_address("enp1s0f0", "", "str")
        """
        return self.dpdk_send_recv("{} mac -i {} -m {}".format(tool_name, dev, mac_addr))

    def dpdk_add_vlan(self, dev, vlan_id):
        """
            CN_name: 添加VLAN子接口
            AW_desc: 创建并拉起 VLAN 子接口。
            Arg:
                dev
                    desc: 网口名
                    type: str
                vlan_id
                    desc: VLAN ID
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_add_vlan("enp1s0f0", 0)
        """
        self.dpdk_send_recv(
            "ip link add link {dev} name {dev}.{vid} type vlan id {vid}".format(dev=dev, vid=vlan_id))
        return self.dpdk_send_recv("ip link set {}.{} up".format(dev, vlan_id))

    def dpdk_add_mac(self, mac, dev):
        """
            CN_name: 添加组播MAC
            AW_desc: ip maddr add <mac> dev <dev>。
            Arg:
                mac
                    desc: MAC 地址
                    type: str
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_add_mac("str", "enp1s0f0")
        """
        return self.dpdk_send_recv("ip maddr add {} dev {}".format(mac, dev))

    def dpdk_del_mac(self, mac, dev):
        """
            CN_name: 删除组播MAC
            AW_desc: ip maddr del <mac> dev <dev>。
            Arg:
                mac
                    desc: MAC 地址
                    type: str
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_del_mac("str", "enp1s0f0")
        """
        return self.dpdk_send_recv("ip maddr del {} dev {}".format(mac, dev))

    def dpdk_mac_info(self, dev):
        """
            CN_name: 查询组播MAC
            AW_desc: ip maddr show <dev>。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_mac_info("enp1s0f0")
        """
        return self.dpdk_send_recv("ip maddr show {}".format(dev))

    def dpdk_ip_link_set(self, dev, vf_num, state):
        """
            CN_name: 设置VF link状态
            AW_desc: ip link set dev <dev> vf <n> <state>。
            Arg:
                dev
                    desc: 网口名
                    type: str
                vf_num
                    desc: VF 数量
                    type: int
                state
                    desc: 开关状态
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_ip_link_set("enp1s0f0", 0, "on")
        """
        return self.dpdk_send_recv("ip link set dev {} vf {} {}".format(dev, vf_num, state))

    def dpdk_load_ko(self, ko_name, parameter="unload"):
        """
            CN_name: 加载或卸载内核模块
            AW_desc: 加载/卸载内核模块。
            Arg:
                ko_name
                    desc: 内核模块名
                    type: str
                parameter
                    desc: 附加参数
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_load_ko("str", "str")
        """
        cmd = "modprobe {}".format(ko_name) if parameter == "load" else "rmmod {}".format(ko_name)
        ret = self.dpdk_send_recv(cmd)
        return RET_OK if "not found" not in ret else RET_ERR, ret

    def dpdk_get_driver_version(self, hinic="hinic0"):
        """
            CN_name: 获取驱动版本
            AW_desc: 查询驱动版本。
            Arg:
                hinic
                    desc: 网卡设备名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_get_driver_version("str")
        """
        ret = self.dpdk_send_recv("hinicadm3 version -i {}".format(hinic))
        return ret

    def dpdk_get_numa_id(self, dev=None, pci=None):
        """
            CN_name: 获取NUMA节点
            AW_desc: 查询网口/PCI 所属 NUMA 节点。
            Arg:
                dev
                    desc: 网口名
                    type: str
                pci
                    desc: PCI 地址
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_get_numa_id("enp1s0f0", "0000:7d:00.0")
        """
        if dev is not None:
            return self.dpdk_send_recv("cat /sys/class/net/{}/device/numa_node".format(dev))
        return self.dpdk_send_recv("find / -name numa_node | grep {}".format(pci))

    def dpdk_get_hugepages(self):
        """
            CN_name: 获取大页数量
            AW_desc: 查询各 NUMA 节点大页数量。
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_get_hugepages()
        """
        return self.dpdk_send_recv(
            "cat /sys/devices/system/node/node*/hugepages/hugepages-*/nr_hugepages")

    def dpdk_get_rx_cnt(self, dev):
        """
            CN_name: 获取RX计数
            AW_desc: 查询内核态网口 RX packets 计数。
            Arg:
                dev
                    desc: 网口名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_get_rx_cnt("enp1s0f0")
        """
        ret = self.dpdk_send_recv("ethtool -S {} | grep rx[0-9]*_packets".format(dev))
        return ret

    def dpdk_get_tile_counter(self, interface="hinic0", index="21",
                             find_name="rx_unknown_unicast_no_egress"):
        """
            CN_name: 获取tile计数
            AW_desc: 查询 hinicadm3 counter 指定字段。
            Arg:
                interface
                    desc: 网卡接口名
                    type: str
                index
                    desc: 索引
                    type: int
                find_name
                    desc: 字段名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_get_tile_counter("str", 0, "str")
        """
        ret = self.dpdk_send_recv("hinicadm3 counter -i {} -t 1 -x {}".format(interface, index))
        match = re.search(r"{}\s*[:=]\s*(\d+)".format(find_name), ret)
        return int(match.group(1)) if match else -1

    def dpdk_nic_get_hinicadm_counter(self, dev, counter_type=None, index=None, pattern=None):
        """
            CN_name: 获取hinicadm计数
            AW_desc: hinicadm3 counter 通用封装，返回匹配到的计数值。
            Arg:
                dev
                    desc: 网口名
                    type: str
                counter_type
                    desc: 计数类型
                    type: str
                index
                    desc: 索引
                    type: int
                pattern
                    desc: 匹配模式
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).dpdk_nic_get_hinicadm_counter("enp1s0f0", "str", 0, "str")
        """
        cmd = "hinicadm3 counter -i {}".format(dev)
        if counter_type is not None:
            cmd += " -t {}".format(counter_type)
        if index is not None:
            cmd += " -x {}".format(index)
        ret = self.dpdk_send_recv(cmd)
        if pattern is None:
            return ret
        match = re.findall(r"{}\s+(\S+)".format(pattern), ret)
        return int(match[0]) if match else -1

    def get_hinicadm_counter(self, items_list, dev="hinic0", counter_type="1", index="64"):
        """
            CN_name: 批量获取hinicadm计数
            AW_desc: 从 counter 回显里批量提取若干字段。
            Arg:
                items_list
                    desc: 字段列表
                    type: list
                dev
                    desc: 网口名
                    type: str
                counter_type
                    desc: 计数类型
                    type: str
                index
                    desc: 索引
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).get_hinicadm_counter([], "enp1s0f0", "str", 0)
        """
        ret = self.dpdk_send_recv(
            "hinicadm3 counter -i {} -t {} -x {}".format(dev, counter_type, index))
        result = {}
        for item in items_list:
            match = re.search(r"{}\s*[:=]\s*(\d+)".format(item), ret)
            result[item] = int(match.group(1)) if match else -1
        return result

    def get_table_mac_info(self, devname, num=0, rule=False, table_type=9):
        """
            CN_name: 查询表项信息
            AW_desc: 查询 mac/fdir 表信息。
            Arg:
                devname
                    desc: 设备名
                    type: str
                num
                    desc: 数量
                    type: int
                rule
                    desc: 规则内容
                    type: bool
                table_type
                    desc: 表类型
                    type: int
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).get_table_mac_info("str", 0, rule, 0)
        """
        if rule and table_type == 9:
            found = re.findall(r"index=*:*\s+(\d+),", rule)
            if found:
                num = found[-1]
        ret = self.dpdk_send_recv(
            "hinicadm3 table -i {} -t {} -x {}".format(devname, table_type, num))
        return (RET_ERR if "Invalid argument" in ret else RET_OK), ret

    def check_oeid_num(self, dev, fpga_type=None, dut_id=""):
        """
            CN_name: 检查oeid泄漏
            AW_desc: 检查 CPB 中 oeid 是否泄露。
            Arg:
                dev
                    desc: 网口名
                    type: str
                fpga_type
                    desc: FPGA 类型
                    type: str
                dut_id
                    desc: 被测设备标识
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).check_oeid_num("enp1s0f0", "str", "str")
        """
        ret = self.dpdk_send_recv("hinicadm3 cpb -i {}".format(dev))
        free_num = re.findall(r"free_cell_num\s+:\s+(\d+)", ret)
        total_num = re.findall(r"total_cell_num\s+:\s+(\d+)", ret)
        stlfq = re.findall(r"stlfq_free_oeid_num\s+:\s+(\d+)", ret)
        stffq = re.findall(r"stffq_free_oeid_num\s+:\s+(\d+)", ret)
        retcode = RET_ERR
        if free_num and total_num and stlfq and stffq:
            if int(free_num[0]) == int(total_num[0]) and int(stlfq[0]) == int(stffq[0]):
                retcode = RET_OK
        if "dpdk" in dut_id:
            retcode = RET_OK
        return retcode, ret

    def get_process_pids(self, name="testpmd"):
        """
            CN_name: 获取进程PID
            AW_desc: 查询指定进程 PID 列表。
            Arg:
                name
                    desc: 进程名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).get_process_pids("testpmd")
        """
        ret = self.dpdk_send_recv("ps -ef | grep {} | grep -v grep".format(name))
        return re.findall(r"^\S+\s+(\d+)", ret, re.MULTILINE)

    def pkill_process(self, name="testpmd"):
        """
            CN_name: 终止进程
            AW_desc: kill 指定进程。
            Arg:
                name
                    desc: 进程名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).pkill_process("testpmd")
        """
        return self.dpdk_send_recv("pkill -9 {}".format(name))

    def pkill(self, name="testpmd"):
        """
            CN_name: 终止进程
            AW_desc: 旧名兼容：kill 指定进程。
            Arg:
                name
                    desc: 进程名
                    type: str
            Examples:
                import dpdkApi
                dpdkApi.DpdkChannel(ssh_obj).pkill("testpmd")
        """
        return self.pkill_process(name)


    def channel_build_something(self, cmd, wait_time=300):
        """
            CN_name: 处理编译，安装等需要等待的任务时，调用的接口
            AW_desc: 处理编译，安装等需要等待的任务时，调用的接口
            Arg:
                cmd
                    desc: 命令
                    type: str
                wait_time
                    desc: 最大等待时间
                    type: int
        """
        self.dpdk_recv_output()

        cmd = cmd + "; echo CHANNELBUILDEND"
        self.dpdk_send_cmd(cmd)
        start_time = time.time()
        ret = self.dpdk_recv_output(wait_time=10, pure_output=True)

        # 常见的报错，按需添加
        error_msg = ["No such file or directory", "Failed", "failed", "Error"]

        while True:
            for error in error_msg:
                if error in ret:
                    self.dpdk_channel_stop_process()
                    self.dpdk_print_failed("命令执行失败")
                    return -1

            if "CHANNELBUILDEND" in ret:
                self.dpdk_print("命令执行成功")
                return 0

            elapsed_time = time.time() - start_time
            if elapsed_time > wait_time:
                self.dpdk_channel_stop_process()
                self.dpdk_print("命令执行超时")
                return -2
            
            ret = self.dpdk_recv_output(wait_time=10)

# 兼容旧导入路径：from resources...dpdk_api import Scapy, Nictool
from resources.DPU.system_fuc.dpdk.dpdk_scapy import Scapy
from resources.DPU.system_fuc.dpdk.dpdk_nictool import Nictool
__all__ = ["DpdkApi", "DpdkChannel", "DpdkInterfaceInfo", "Scapy", "Nictool"]
