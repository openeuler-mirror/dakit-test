# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
import time
from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re


class TelemetryNetStat():
    """
        返回值
        {"/knet/stack/net_stat": {"osFd 56": {"pf": "AF_INET", "proto": "TCP", "lAddr": "192.168.1.98", 
        "lPort": 4890, "rAddr": "0.0.0.0", "rPort": 0, "state": "LISTEN", "tid": "-", "innerFd": 20}, 
        "osFd 59": {"pf": "AF_INET", "proto": "TCP", "lAddr": "192.168.1.98", "lPort": 4890, 
        "rAddr": "192.168.1.166", "rPort": 51440, "state": "ESTABLISHED", "tid": "44885", "innerFd": 21}, 
        "osFd 60": {"pf": "AF_INET", "proto": "UDP", "lAddr": "192.168.1.98", "lPort": 4890, 
        "rAddr": "192.168.1.166", "rPort": 55658, "state": "INVALID", "tid": "-", "innerFd": 22}}}
    """
    # 复杂度过大拆分函数
    @staticmethod
    def check_fd_key_correct2(cur_type, fd_key, fd_value):
        if fd_key == "lPort":
            if 0 < fd_value and fd_value <= 65535:
                return 0
        elif fd_key == "state":
            if cur_type == "TCP" and (fd_value == "LISTEN" or fd_value == "ESTABLISHED" or fd_value == "CLOSE_WAIT" or fd_value == "INVALID" or fd_value == "CLOSED"):
                return 0
            if cur_type == "UDP" and fd_value == "INVALID":
                return 0
        elif fd_key == "tid":
            return 0
        elif fd_key == "innerFd":
            if fd_value >= 0:
                return 0
        elif fd_key == "rPort":
            if fd_value >= 0:
                return 0
        KnetChannel.knet_print_failed(f"获取到错误的数据:{fd_key}: {fd_value}")
        return 1

    @staticmethod
    def check_fd_key_correct(value):
        ret = 0
        cur_type = ""
        for fd_key, fd_value in value.items():
            if fd_key == "pf" and fd_value == "AF_INET":
                continue
            elif fd_key == "proto":
                if fd_value == "TCP" or fd_value == "UDP":
                    cur_type = fd_value
                    continue
            elif fd_key == "lAddr" or fd_key == "rAddr":
                if re.match(r'^(\d{1,3}\.){3}\d{1,3}$', fd_value):
                    continue
            ret = TelemetryNetStat.check_fd_key_correct2(cur_type, fd_key, fd_value)
            if ret == 0:
                continue
            ret = 1
            KnetChannel.knet_print_failed(f"获取到错误的数据:{fd_key}: {fd_value}")
            break
        return ret

    @staticmethod
    def check_value_correct(diction):
        # 检查返回值是否正确
        fd_list = []
        for key, value in diction.items():
            fd = re.search("osFd(\d+)", key).group(1)
            fd_list.append(int(fd))
            ret = TelemetryNetStat.check_fd_key_correct(value)
            if ret != 0:
                return None
        return fd_list

    @staticmethod
    def get_netstat_info(channel: KnetChannel, pid, start, count):
        key = "/knet/stack/net_stat"
        
        if start is None and count is None:
            value = f"{pid}"
        elif start is None:
            value = f"{pid} {count}"
        elif count is None:
            value = f"{pid} {start}"
        else:
            value = f"{pid} {start} {count}"

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取带宽包率失败")
            return None, None

        # 解析字段值校验
        fd_list = TelemetryNetStat.check_value_correct(json_data)
        if fd_list is None:
            fd_list = KnetChannel.knet_print_failed("解析字段值校验失败")
            return None, None
        return json_data, fd_list

    @staticmethod
    def get_udp_fd_count(diction):
        # 获取UDP的fd数量
        fd_count = 0
        for key, value in diction.items():
            if value["proto"] == "UDP":
                fd_count += 1

        return fd_count


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支持获取所有连接信息物理机测试
        前置条件：
            1.准备服务端和客户端
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
    """
    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    client_channel = KnetChannel(ssh_client)

    if env.virtualized:
        KnetChannel.knet_print_failed("仅限物理机")
        raise Exception()

    # 创建物理机channel
    server_channel = KnetChannel(ssh_host)
    server_channel.clean_environment()
    server_channel.knet_get_self_int_info_by_pci(env.attr.get("server_pf2"))
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))


    temp_flag = False
    if server_channel.int_info.ip == "" or client_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        server_channel.int_info.ip = server_channel.temp_server_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        server_channel.knet_set_temp_port(server_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    # 配置服务器环境单端劫持
    if server_channel.knet_set_dpdk_bind_port(server_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        raise Exception()

    server_channel.knet_get_self_config()
    server_channel.knet_set_interface_conf(server_channel.knet_comm_conf, server_channel.int_info)
    server_channel.knet_set_config(server_channel.knet_comm_conf)

    yield server_channel, client_channel

    # 解绑网卡,销毁虚机
    server_channel.knet_unbind_dpdk_port(server_channel.int_info)
    if temp_flag:
        server_channel.knet_send_cmd(f"ip addr del {server_channel.int_info.ip}/24 dev {server_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if server_channel.is_vm:
        server_channel.destroy_and_undefine_vm(ssh_host, "vm1")

    ssh_host.close()
    ssh_client.close()
