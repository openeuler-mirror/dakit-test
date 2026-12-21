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
from time import sleep


redis_performance_baseline = {
    "arm64": {"get": 1000000.00, "set": 800000.00},
    "x86_64": {"get": 702000.00, "set": 546000.00}
}


class MasterSlaveCluster():
    @staticmethod
    def redis_benchmark_and_write_to_excel(client: KnetChannel, ip, port, is_knet, option, c):
        client.knet_redis_flushall(ip, port)
        client.knet_send_cmd("ulimit -n 51026")
        time.sleep(2)

        # 打流10000000请求
        n = 10000000
        threads = 30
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
                                          redis_port=port,
                                          cluster=True)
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

    @staticmethod
    def start_redis_cluster(channel: KnetChannel, conf, ip, port):
        cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf"
               f" --cluster-enabled yes --cluster-config-file {conf} "
               f"--cluster-node-timeout 15000 --port {port} --bind {ip}")
        channel.knet_send_cmd(cmd)
        ret = channel.knet_recv_output(wait_time=5, print=False)
        while ret != "":
            if "Ready to accept connections" not in ret:
                ret = channel.knet_recv_output(wait_time=5, print=False)
                continue
            else:
                return 0
        return -1


def create_cluster(cmd, client_channel: KnetChannel, ssh_host: SSHConnect):
    # 创建集群
    client_channel.knet_send_cmd(cmd)
    sleep(1)
    buff = client_channel.knet_recv_output()
    if "type 'yes' to accept" in buff:
        client_channel.knet_send_cmd("yes")
    elif "error" in buff or "failed" in buff:
        KnetChannel.knet_print_failed("redis服务端链接不通")
        for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
            ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
        raise Exception()

    buff = client_channel.knet_recv_output(wait_time=10)
    if "OK" not in buff:
        KnetChannel.knet_print_failed("创建集群失败")
        for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
            ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
        raise Exception()
    return


@pytest.fixture(scope="session")
def init_env():
    """
        knet redis集群场景性能性能测试
        前置条件：
            1.准备服务端和客户端,服务端可以是虚机
            2.服务端已安装好knet
        需要的参数：
            1.服务端ip,password
            2.客户端ip,password
            3.kunpeng lab环境信息取"server_pf2"为服务端业务端口,虚机默认"0000:06:00.0"
            4.kunpeng lab环境信息取"client_pf2"为客户端业务端口
            5.服务端/home/images下准备vm1-vm6虚机
    """
    KnetChannel.knet_print("redis集群场景性能测试")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

    if not env.virtualized:
        KnetChannel.knet_print_failed("仅在虚机环境运行")
        raise Exception()

    images_path = "/home/images/"
    ssh_host.execute_cmd(f"\cp {images_path}vm1_2u8g.xml {images_path}vm1.xml")
    sleep(1)
    ssh_host.execute_cmd('cd /home/images; sh destory_all_vm.sh')
    sleep(5)
    ssh_host.execute_cmd('cd /home/images; sh start_all_vm.sh')
    sleep(5)
    ssh_host.execute_cmd('virsh list')
    sleep(30) # 等待虚机起来

    client_channel = KnetChannel(ssh_client)
    client_channel.knet_get_self_int_info_by_pci(env.attr.get("client_pf2"))

    # 创建虚机channel1
    vm_password = env.info['server']['password']
    vm1_channel = KnetChannel(ssh_host, ip=env.attr.get('vm1_control_ip'), password=vm_password, is_vm=True)
    vm2_channel = KnetChannel(ssh_host, ip=env.attr.get('vm2_control_ip'), password=vm_password, is_vm=True)
    vm3_channel = KnetChannel(ssh_host, ip=env.attr.get('vm3_control_ip'), password=vm_password, is_vm=True)
    vm4_channel = KnetChannel(ssh_host, ip=env.attr.get('vm4_control_ip'), password=vm_password, is_vm=True)
    vm5_channel = KnetChannel(ssh_host, ip=env.attr.get('vm5_control_ip'), password=vm_password, is_vm=True)
    vm6_channel = KnetChannel(ssh_host, ip=env.attr.get('vm6_control_ip'), password=vm_password, is_vm=True)

    # 判断是arm还是x86
    vm1_channel.knet_send_cmd("uname -m")
    ret = vm1_channel.knet_recv_output()
    if "aarch64" in ret:
        vm1_channel.plateform = "arm64"
    elif "x86_64" in ret:
        vm1_channel.plateform = "x86_64"

    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        channel.knet_get_self_int_info_by_pci("0000:06:00.0")

        # 虚机需要额外配置大页
        if channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()

        # dpdk绑定网卡
        if channel.knet_set_dpdk_bind_port(channel.int_info):
            KnetChannel.knet_print_failed("配置服务端环境失败!")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()

        channel.knet_get_self_config()
        channel.knet_set_interface_conf(channel.knet_comm_conf, channel.int_info)
        channel.knet_set_config(channel.knet_comm_conf)

        channel.redis_node_conf = "/home/nodes-knet_comm.conf"
        channel.knet_send_cmd(f"\\rm -f {channel.redis_node_conf}")

    # 启动vm1-vm6 redis
    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        ret = MasterSlaveCluster.start_redis_cluster(channel, channel.redis_node_conf, channel.int_info.ip, channel.redis_port)
        if ret != 0:
            KnetChannel.knet_print_failed("redis服务端没有起来")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()

        ret = client_channel.test_remote_tcp_port(channel.int_info.ip, channel.redis_port)
        if ret != 0:
            KnetChannel.knet_print_failed("redis服务端没有起来")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()
    sleep(2)

    # 清理数据
    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        if client_channel.knet_redis_flushall(channel.int_info.ip, channel.redis_port):
            KnetChannel.knet_print_failed("清理数据失败")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()
        sleep(1)
    time.sleep(10)

    # 创建集群
    cmd = (f"redis-cli --cluster create --cluster-replicas 1 {vm1_channel.int_info.ip}:{vm1_channel.redis_port} "
           f"{vm2_channel.int_info.ip}:{vm2_channel.redis_port} {vm3_channel.int_info.ip}:{vm3_channel.redis_port} "
           f"{vm4_channel.int_info.ip}:{vm4_channel.redis_port} {vm5_channel.int_info.ip}:{vm5_channel.redis_port} "
           f"{vm6_channel.int_info.ip}:{vm6_channel.redis_port}")
    create_cluster(cmd, client_channel, ssh_host)

    vm1_channel.test_name = "3master_3slave"
    client_channel.knet_send_cmd("ulimit -HSn 12000")

    yield vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel, client_channel

    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        channel.knet_channel_stop_process()
        channel.knet_send_cmd(f"\\rm -f {channel.redis_node_conf}")
        channel.knet_unbind_dpdk_port(channel.int_info)
        channel.knet_channel_close()

    for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
        ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")

    ssh_host.close()
    ssh_client.close()
