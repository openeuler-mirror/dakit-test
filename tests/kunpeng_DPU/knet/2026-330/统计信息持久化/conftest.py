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
import json
from datetime import datetime
import re


class TelemetryPersist():
    @staticmethod
    def check_file_exist(channel: KnetChannel, file):
        channel.knet_send_cmd(f"ls -al {file}")
        ret = channel.knet_recv_output()
        if "No such file" in ret:
            return False
        return True

    @staticmethod
    def get_persist_json(channel: KnetChannel, file_path, file_name):
        """
        因为persist.json数据太多，因此先把文件拷到本地，本地去读取文件
        """
        file_path = channel.scp_remote_file_to_local(file_path, file_name)
        if file_path == "":
            channel.knet_print_failed("传输json文件失败")
            return None
        with open(file_path, 'r', encoding='utf-8') as f:
            try:
                json_data = json.load(f)
            except Exception:
                channel.knet_print_failed("解析json文件失败")
                with open(file_path, 'r', encoding='utf-8') as f2:
                    KnetChannel.knet_print(repr(f2.read()))
                return None
        return json_data

    @staticmethod
    def get_process_pid_keys(json_data):
        """
        获取进程pid与外层key的映射关系
        """
        pids = []
        process_mapping = []
        for key, value in json_data.items():
            if "pstats" in key:
                pid = json_data[key]["pid"]
                if pid in pids:
                    # 这里做一下没有相同进程的校验
                    KnetChannel.knet_print_failed("json里有相同进程的数据:")
                    KnetChannel.knet_print(json_data)
                    return None
                pids.append(pid)
                process_mapping.append((pid, key))
        return process_mapping

    @staticmethod
    def check_date_is_familier(channel: KnetChannel, time1, interval=10):
        """
        检查日期是否一致,默认误差10秒以内
        """
        channel.knet_send_cmd('date +"%Y-%m-%d %H:%M:%S"')
        time2 = channel.knet_recv_output(pure_output=True)
        channel.knet_print(f"检查日期是否一致: {time1} --- {time2} ")
        try:
            time1 = datetime.strptime(time1, "%Y-%m-%d %H:%M:%S")
            time2 = datetime.strptime(time2, "%Y-%m-%d %H:%M:%S")
            
            time_diff = abs((time1 - time2).total_seconds())
            return time_diff <= interval
        except ValueError:
            return False

    @staticmethod
    def get_date_interval(time1, time2):
        """
        获取date2 - date1的间隔
        """
        try:
            t1 = datetime.strptime(time1, "%Y-%m-%d %H:%M:%S")
            t2 = datetime.strptime(time2, "%Y-%m-%d %H:%M:%S")
            
            time_diff = (t2 - t1).total_seconds()
            return time_diff
        except ValueError:
            KnetChannel.knet_print_failed(f"获取间隔失败: {time1} {time2}")
            return -99999999

    @staticmethod
    def get_persist_dump_files(channel: KnetChannel, file_path):
        """
        获取持久化文件夹下所有dump文件
        """
        channel.knet_send_cmd(f'find {file_path} -name "knet_persist-*"')
        ret = channel.knet_recv_output(pure_output=True)
        matches = re.findall("(knet_persist-\d+.json)", ret)
        return matches


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支统计信息持久化物理机测试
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

    # 创建并初始化普通用户
    if server_channel.knet_create_common_user(user_name="cap"):
        raise Exception()
    server_channel_cap = KnetChannel(server_channel, user="cap")
    if "82.38" in ssh_host.host or "82.4" in ssh_host.host or "165.113" in ssh_host.host:
        hugepage = "1G"
    elif "232.231" in ssh_host.host or "16.64" in ssh_host.host:
        hugepage = "512M"
    else:
        KnetChannel.knet_print_failed(f"未知的服务器地址: {ssh_host.host }")
        raise Exception()
    if server_channel_cap.knet_init_common_user(server_channel_cap.int_info.pci, hugepage):
        raise Exception()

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
