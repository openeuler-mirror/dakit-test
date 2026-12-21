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


class TelemetryFlowList():
    """
        返回值
        {"/knet/flow/list": {"flow0": {"dip": "192.168.1.98", "dipMask": "0xffffffff", "sip": "0.0.0.0", "sipMask": "0x00000000", 
         "dport": "0x131a", "dportMask": "0xffff", "sport": "0x0", "sportMask": "0x0","protocol":"EHT IPV4 TCP","action":"RSS-0,1,2,3"}}}
    """
    @staticmethod
    def check_flow_list(self, channel: KnetChannel, json_data, flow_index, run_type, ip, port, is_bifur=True, is_multi=False):
        if channel.get_hinic_type() == "hinic5":
            # 1872网卡多进程情况会下arp表，从+3开始获取
            if is_multi:
                channel.knet_send_cmd(f"hinicadm5 table -i hinic0 -t 9 -x {flow_index + 2}")
            else:
                channel.knet_send_cmd(f"hinicadm5 table -i hinic0 -t 9 -x {flow_index - 1}")
        else:
            channel.knet_send_cmd(f"hinicadm3 table -i hinic0 -t 9 -x {flow_index - 1}")
        ret = channel.knet_recv_output()
        dip = re.search('key_info:dip=(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})', ret).group(1)
        dipMask = re.search('key_mask:dip=(0x[0-9a-f]+)', ret).group(1)
        dport = re.search('key_info:dst_port=(0x[0-9a-f]+)', ret).group(1)
        dportMask = re.search('key_mask:dst_port=(0x[0-9a-f]+)', ret).group(1)
        sport = re.search('key_info:src_port=(0x[0-9a-f]+)', ret).group(1)
        sportMask = re.search('key_mask:src_port=(0x[0-9a-f]+)', ret).group(1)

        dport = int(dport, 16)
        self.assert_that(dip).is_equal_to(ip)
        if port != -1:
            self.assert_that(dport).is_equal_to(int(port))
        self.assert_that(sport).is_equal_to("0x0")
        self.assert_that(sportMask).is_equal_to("0x0")

        self.assert_that(json_data["dip"]).is_equal_to(dip)
        self.assert_that(json_data["dipMask"]).is_equal_to(dipMask)
        self.assert_that(int(json_data["dport"])).is_equal_to(dport)
        self.assert_that(json_data["dportMask"]).is_equal_to(dportMask)
        self.assert_that(json_data["sip"]).is_equal_to("0.0.0.0")
        self.assert_that(json_data["sipMask"]).is_equal_to("0x0")
        self.assert_that(json_data["sport"]).is_equal_to("0")
        self.assert_that(json_data["sportMask"]).is_equal_to("0")
        self.assert_that(json_data["protocol"]).is_equal_to("ETH IPV4 TCP")

        if run_type == "QUEUE":
            queue = re.search('fdir q_id=(0x[0-9a-f]+)', ret).group(1)
            queue = int(queue, 16)
            if channel.get_hinic_type() == "hinic5":
                # 1872没开流分叉的情况队列从0开始，开了流分叉从32开始
                if not is_bifur:
                    self.assert_that(json_data["action"]).is_equal_to(f"QUEUE-{queue}")
                    return 0
                if is_multi:
                    self.assert_that(json_data["action"]).is_equal_to(f"QUEUE-{queue}")
                    return 0
                queue = queue - 32
                self.assert_that(json_data["action"]).is_equal_to(f"QUEUE-{queue}")
            else:
                self.assert_that(json_data["action"]).is_equal_to(f"QUEUE-{queue}")
        elif run_type == "RSS":
            # hinic5网卡不会打印queues=xxx
            if channel.get_hinic_type() == "hinic5":
                return 0
            rss_hinic = re.findall(r'queues=\[([\d\s]+)\]', ret)[0].split()
            rss_json = json_data["action"].strip("RSS-").split(",")
            for rss1, rss2 in zip(rss_hinic, rss_json):
                self.assert_that(int(rss1)).is_equal_to(int(rss2))
        else:
            self.assert_that(1).is_equal_to(0)
        return 0

    @staticmethod
    def get_flow_list(channel: KnetChannel, start, count):
        key = "/knet/flow/list"
        
        if start is None and count is None:
            value = f""
        elif start is None:
            value = f"{count}"
        elif count is None:
            value = f"{start}"
        else:
            value = f"{start} {count}"

        json_data = channel.knet_telemetry_get_item(key, value)
        if json_data is None:
            KnetChannel.knet_print_failed("获取流表失败")
            return None

        return json_data


@pytest.fixture(scope="session")
def init_env():
    """
        knet 支持获取流表物理机测试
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
