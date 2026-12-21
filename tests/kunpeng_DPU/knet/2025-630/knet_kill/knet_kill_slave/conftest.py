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


class KnetKillMasterSlave():
    @staticmethod
    def check_master_or_slave_down(is_master_down, master: KnetChannel, slave: KnetChannel, client: KnetChannel, remote_ip, remote_port):
        time.sleep(3)
        if is_master_down:
            # 从侧感知到断连,尝试与主重新建立链接
            ret = slave.knet_recv_output(wait_time=3)
            if "MASTER <-> REPLICA sync started" not in ret:
                return -1
            master.knet_send_cmd("")
            master.knet_send_cmd("ps -ef | grep redis-server")
            ret = master.knet_recv_output()
            if f"{remote_ip}:{remote_port}" in ret:
                return -2
        else:
            # 主侧感知到断连,尝试与从重新建立链接
            ret = master.knet_recv_output(wait_time=3)
            if f"Connection with replica {remote_ip}:{remote_port} lost" not in ret:
                return -3
            slave.knet_send_cmd("")
            slave.knet_send_cmd("ps -ef | grep redis-server")
            ret = slave.knet_recv_output()
            if f"{remote_ip}:{remote_port}" in ret:
                return -4

        ret = client.knet_recv_output()
        if "Connection reset by peer" not in ret:
            return -5

        ret = client.test_remote_tcp_port(remote_ip, remote_port)
        if ret != -1:
            return -6
        return 0


@pytest.fixture(scope="session")
def init_env():
    """
        knet 信号退出redis主从进程场景测试
        前置条件：
            1.准备服务端和客户端,服务端需要是一台主机上的两台虚机
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
            5./home/images/准备vm1.xml,vm2.xml
            6.kunpeng lab环境信息取"vm1_control_ip","vm2_control_ip"两台虚机登录ip
    """
    KnetChannel.knet_print("*** knet 信号退出主从场景测试 ***")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

    if env.virtualized:
        vm1_ip = env.attr.get("vm1_control_ip")
        vm2_ip = env.attr.get("vm2_control_ip")
        vm_password = env.info['client']['password']

        # 创建虚机1
        if KnetChannel.redefine_and_start_vm(ssh_host, "vm1_2u8g.xml", "vm1", vm1_ip):
            KnetChannel.knet_print_failed("启动虚机失败!")
            for vm in ("vm1", "vm2"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()
        # 创建虚机2
        if KnetChannel.redefine_and_start_vm(ssh_host, "vm2.xml", "vm2", vm2_ip):
            KnetChannel.knet_print_failed("启动虚机失败!")
            for vm in ("vm1", "vm2"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()

        # 创建虚机channel1
        vm1_channel = KnetChannel(ssh_host, ip=vm1_ip, password=vm_password, is_vm=True)
        vm1_channel.knet_get_self_int_info_by_pci("0000:06:00.0")
        # 创建虚机channel2
        vm2_channel = KnetChannel(ssh_host, ip=vm2_ip, password=vm_password, is_vm=True)
        vm2_channel.knet_get_self_int_info_by_pci("0000:06:00.0")

        # 虚机需要额外配置大页
        if vm1_channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            for vm in ("vm1", "vm2"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()
        if vm2_channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            for vm in ("vm1", "vm2"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()
    else:
        KnetChannel.knet_print_failed("仅在虚机环境运行")
        raise Exception()

    client_channel = KnetChannel(ssh_client)
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf1"))

    temp_flag = False
    if vm1_channel.int_info.ip == "" or client_channel.int_info.ip == "" or vm2_channel.int_info.ip == "":
        KnetChannel.knet_print("有一端缺少业务ip, 临时配置一个...")
        vm1_channel.int_info.ip = vm1_channel.temp_server_ip
        vm2_channel.int_info.ip = vm2_channel.temp_slave_ip
        client_channel.int_info.ip = client_channel.temp_client_ip
        vm1_channel.knet_set_temp_port(vm1_channel.int_info)
        vm2_channel.knet_set_temp_port(vm2_channel.int_info)
        client_channel.knet_set_temp_port(client_channel.int_info)
        temp_flag = True

    # 配置服务器环境单端劫持
    if vm1_channel.knet_set_dpdk_bind_port(vm1_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        for vm in ("vm1", "vm2"):
            ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
        raise Exception()
    if vm2_channel.knet_set_dpdk_bind_port(vm2_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        for vm in ("vm1", "vm2"):
            ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
        raise Exception()

    vm1_channel.knet_get_self_config()
    vm1_channel.knet_set_interface_conf(vm1_channel.knet_comm_conf, vm1_channel.int_info)
    vm1_channel.knet_set_config(vm1_channel.knet_comm_conf)

    vm2_channel.knet_get_self_config()
    vm2_channel.knet_set_interface_conf(vm2_channel.knet_comm_conf, vm2_channel.int_info)
    vm2_channel.knet_set_config(vm2_channel.knet_comm_conf)

    yield vm1_channel, vm2_channel, client_channel

    KnetChannel.knet_print("*** knet 信号退出主从场景测试结束 ***")

    # 解绑网卡,销毁虚机
    vm1_channel.knet_unbind_dpdk_port(vm1_channel.int_info)
    vm2_channel.knet_unbind_dpdk_port(vm2_channel.int_info)
    if temp_flag:
        vm1_channel.knet_send_cmd(f"ip addr del {vm1_channel.int_info.ip}/24 dev {vm1_channel.int_info.logic}")
        vm2_channel.knet_send_cmd(f"ip addr del {vm2_channel.int_info.ip}/24 dev {vm2_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    vm1_channel.knet_channel_close()
    vm2_channel.knet_channel_close()
    client_channel.knet_channel_close()

    for vm in ("vm1", "vm2"):
        ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")

    ssh_host.close()
    ssh_client.close()
