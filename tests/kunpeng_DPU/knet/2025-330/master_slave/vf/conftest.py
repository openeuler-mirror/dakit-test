# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import sys

import pytest
import time
from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel
import re

# 本目录下还有子目录 cluster/conftest.py，两者同名会让 `from conftest import ...`
# 解析到错误的那一份（pytest 按模块名 conftest 缓存导入结果）。这里把本文件注册成
# 唯一模块名 _vf_conftest，供本目录用例稳定引用，避免与子目录 conftest 冲突。
if __name__ in sys.modules:
    sys.modules.setdefault("_vf_conftest", sys.modules[__name__])


redis_performance_baseline = {
    "arm64": {"get": 390000.00, "set": 260000.00},
    "x86_64": {"get": 251600.00, "set": 200600.00}
}


class MasterSlaveVf():
    @staticmethod
    def redis_benchmark_and_write_to_excel(client: KnetChannel, ip, port, is_knet, option, c):
        ret = client.knet_redis_flushall(ip, port)
        time.sleep(2)

        # 打流10000000请求
        n = 10000000
        threads = 15
        if option == "set":
            r = 100000
        else:
            r = 10000000
        client.knet_start_redis_benchmark(ip,
                                          t=option,
                                          c=c,
                                          n=n,
                                          r=r,
                                          threads=threads,
                                          task_set=client.client_task_set,
                                          redis_port=port)
        time.sleep(30)

        ret = client.knet_recv_output(wait_time=120)
        perf = client.get_redis_performance(ret)
        client.write_excel_redis_perf(client.test_name,
                                      ip,
                                      is_knet,
                                      option,
                                      perf,
                                      c=c,
                                      n=n,
                                      r=r,
                                      threads=threads)
        return perf


@pytest.fixture(scope="session")
def init_env():
    """
        knet redis主从进程场景性能测试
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
    KnetChannel.knet_print("redis主从场景性能测试")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

    if env.virtualized:
        vm1_ip = env.attr.get("vm1_control_ip")
        vm2_ip = env.attr.get("vm2_control_ip")
        vm_password = env.info['client']['password']

        # 创建虚机1
        if KnetChannel.redefine_and_start_vm(ssh_host, "vm1_2u8g.xml", "vm1", vm1_ip):
            KnetChannel.knet_print_failed("启动虚机失败!")
            raise Exception()
        # 创建虚机2
        if KnetChannel.redefine_and_start_vm(ssh_host, "vm2.xml", "vm2", vm2_ip):
            KnetChannel.knet_print_failed("启动虚机失败!")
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
            raise Exception()
        if vm2_channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            raise Exception()
    else:
        KnetChannel.knet_print_failed("仅在虚机环境运行")
        raise Exception()

    client_channel = KnetChannel(ssh_client)
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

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
        raise Exception()
    if vm2_channel.knet_set_dpdk_bind_port(vm2_channel.int_info):
        KnetChannel.knet_print_failed("配置服务端环境失败!")
        raise Exception()

    vm1_channel.knet_get_self_config()
    vm1_channel.knet_set_interface_conf(vm1_channel.knet_comm_conf, vm1_channel.int_info)
    vm1_channel.knet_set_config(vm1_channel.knet_comm_conf)

    vm2_channel.knet_get_self_config()
    vm2_channel.knet_set_interface_conf(vm2_channel.knet_comm_conf, vm2_channel.int_info)
    vm2_channel.knet_set_config(vm2_channel.knet_comm_conf)

    # 判断是arm还是x86
    vm1_channel.knet_send_cmd("uname -m")
    ret = vm1_channel.knet_recv_output()
    if "aarch64" in ret:
        vm1_channel.plateform = "arm64"
    elif "x86_64" in ret:
        vm1_channel.plateform = "x86_64"

    vm1_channel.test_name = "1master_1slave"
    client_channel.knet_send_cmd("ulimit -HSn 12000")

    yield vm1_channel, vm2_channel, client_channel

    # 解绑网卡,销毁虚机
    vm1_channel.knet_unbind_dpdk_port(vm1_channel.int_info)
    vm2_channel.knet_unbind_dpdk_port(vm2_channel.int_info)
    if temp_flag:
        vm1_channel.knet_send_cmd(f"ip addr del {vm1_channel.int_info.ip}/24 dev {vm1_channel.int_info.logic}")
        vm2_channel.knet_send_cmd(f"ip addr del {vm2_channel.int_info.ip}/24 dev {vm2_channel.int_info.logic}")
        client_channel.knet_send_cmd(f"ip addr del {client_channel.int_info.ip}/24 dev {client_channel.int_info.logic}")
    if vm1_channel.is_vm:
        vm1_channel.destroy_and_undefine_vm(ssh_host, "vm1")
    if vm2_channel.is_vm:
        vm1_channel.destroy_and_undefine_vm(ssh_host, "vm2")

    ssh_host.close()
    ssh_client.close()
