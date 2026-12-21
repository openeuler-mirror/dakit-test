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


class TelemetryQueueInfo():
    """
        返回值
        {"/knet/ethdev/queue": {"queue0": {"pid": 5837, "worker_tid": 5840, "lcoreId": 18}, "queue1": {"pid": 5837, 
        "worker_tid": 5841, "lcoreId": 38}, "queue2": {"pid": 5837, "worker_tid": 5842, "lcoreId": 68}, "queue3": {"pid": 5837, 
        "worker_tid": 5843, "lcoreId": 98}}}
    """
    @staticmethod
    def check_queue_tid_lcore(channel: KnetChannel, queue_json, lcore_id, run_type="redis"):
        pid = queue_json.get("pid", -1)
        channel.knet_send_cmd(f"ps -T -p {pid}")
        ret = channel.knet_recv_output()

        if run_type == "redis":
            matches = re.findall("\d+\s+(\d+)\s+pts.*lcore", ret, re.MULTILINE)
            # dpdk 23版本名字改成了dpdk-worker
            if matches is None or matches == []:
                KnetChannel.knet_print("未获取到lcore, 尝试获取dpdk-worker...")
                matches = re.findall("\d+\s+(\d+)\s+pts.*dpdk-worker", ret, re.MULTILINE)
        elif run_type == "tperf":
            matches = re.findall("\d+\s+(\d+).*tperf", ret, re.MULTILINE)
        if matches is None:
            KnetChannel.knet_print_failed(f"未获取到lcore woker")
            return False
        worker = str(queue_json.get("tid", -1))
        if worker not in matches:
            KnetChannel.knet_print_failed(f"未获取到worker tid: {worker}, {matches}")
            return False
        lcore = queue_json.get("lcoreId", -1)
        if lcore != lcore_id:
            KnetChannel.knet_print_failed(f"lcore id不一致: {lcore}, {lcore_id}")
            return False
        return True

    @staticmethod
    def get_queue_list(channel: KnetChannel):
        key = "/knet/ethdev/queue"
        value = ""

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取流表失败")
            return None

        return json_data


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支持获取网络队列分配情况物理机测试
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

    server_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")
    client_channel.knet_send_cmd("echo \"1024 36180\" > /proc/sys/net/ipv4/ip_local_port_range")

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
