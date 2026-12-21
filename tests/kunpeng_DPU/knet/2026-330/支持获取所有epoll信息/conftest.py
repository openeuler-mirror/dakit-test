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


class TelemetryEpollStat():
    """
        返回值
        {"/knet/stack/epoll_stat": {"epoll_73": {"pid": "26058", "worker_tid": "-", "osFd": "73", "inner_fd": "0", 
         "details": {"socket_2": {"fd": "2", "expectEvents": "0x1", "readyEvents": "0", "notifiedEvents": "0", "shoted": "0"}}}}}
    """
    @staticmethod
    def check_epoll_details(details_dict):
        # 检查details字段
        last_fd = -1
        fd_count = 0
        for key, value in details_dict.items():
            fd_count += 1
            if not isinstance(value, dict):
                KnetChannel.knet_print_failed(f"details当前value不为字典: {value}")
                KnetChannel.knet_print_failed(f"{details_dict.items()}")
                return -1

            if "fd" in key:
                match = re.search("fd_(\d+)", key).group(1)
                match = int(match)
                if match > last_fd:
                    last_fd = match
                    continue
                KnetChannel.knet_print_failed(f"fd没有增长:{sock_value} / {match}")

            for sock_key, sock_value in value.items():
                if sock_key == "expectEvents" or sock_key == "readyEvents" or sock_key == "notifiedEvents" or sock_key == "shoted":
                    continue
    
                KnetChannel.knet_print_failed(f"details获取到错误的数据:{sock_key}: {sock_value}")
                return -1

        # 返回该epoll下fd的个数
        return fd_count

    @staticmethod
    def check_value_correct(diction, pid):
        # 检查返回值是否正确
        last_os_fd = -1
        last_inner_fd = -1
        epoll_count = 0
        for key, value in diction.items():
            if key == "Attention":
                continue
            epoll_count += 1
            for epoll_key, epoll_value in value.items():
                if epoll_key == "pid":
                    if pid == epoll_value:
                        continue
                elif epoll_key == "tid":
                    continue
                elif epoll_key == "osFd":
                    if epoll_value > last_os_fd:
                        last_os_fd = epoll_value
                        continue
                    KnetChannel.knet_print_failed(f"osfd没有增长:{epoll_value} / {last_os_fd}")
                elif epoll_key == "innerFd":
                    if epoll_value > last_inner_fd:
                        last_inner_fd = epoll_value
                        continue
                    KnetChannel.knet_print_failed(f"innerFd:{epoll_value} / {last_inner_fd}")
                elif epoll_key == "details":
                    ret = TelemetryEpollStat.check_epoll_details(epoll_value)
                    if ret == -1:
                        return -1
                    continue

                KnetChannel.knet_print_failed(f"获取到错误的数据:{epoll_key}: {epoll_value}")
                return -1
        
        # 返回epoll个数
        return epoll_count

    @staticmethod
    def get_epoll_stat(channel: KnetChannel, pid, start_epoll, epoll_count, start_fd, fd_count):
        key = "/knet/stack/epoll_stat"
        
        value = ""
        if pid is not None:
            value += f"{pid}"
        if start_epoll is not None:
            value += f" {start_epoll}"
        if epoll_count is not None:
            value += f" {epoll_count}"
        if start_fd is not None:
            value += f" {start_fd}"
        if fd_count is not None:
            value += f" {fd_count}"

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取epoll stat失败")
            return None

        # 解析字段值校验
        ret = TelemetryEpollStat.check_value_correct(json_data, pid)
        if ret < 0:
            KnetChannel.knet_print_failed("解析字段值校验失败")
            return None
        return json_data


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支持获取所有epoll信息测试物理机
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
