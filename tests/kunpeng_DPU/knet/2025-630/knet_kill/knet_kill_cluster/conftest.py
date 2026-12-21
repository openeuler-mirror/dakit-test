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


class KnetKillCluster():
    @staticmethod
    def start_redis_master(channel: KnetChannel):
        channel.knet_recv_output(wait_time=3)
        channel.knet_send_cmd("")
        cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf"
               f" --cluster-enabled yes --cluster-config-file {channel.redis_node_conf} "
               f"--cluster-node-timeout 15000 --port {channel.redis_port} --bind {channel.int_info.ip}")
        ret = channel.knet_channel_start_process(cmd, expect_output="Ready to accept", wait_time=10)
        if ret == "":
            KnetChannel.knet_print_failed("redis服务端没有起来")
            return -1
        return 0

    @staticmethod
    def start_redis_slave(channel: KnetChannel):
        channel.knet_recv_output(wait_time=3)
        channel.knet_send_cmd("")
        cmd = (f"LD_PRELOAD=/usr/lib64/libknet_frame.so redis-server /home/redis.conf"
               f" --cluster-enabled yes --cluster-config-file {channel.redis_node_conf} "
               f"--cluster-node-timeout 15000 --port {channel.redis_port} --bind {channel.int_info.ip}")
        ret = channel.knet_channel_start_process(cmd, expect_output="Finished with success", wait_time=10)
        if ret == "":
            KnetChannel.knet_print_failed("redis服务端没有起来")
            return -1
        return 0

    @staticmethod
    def kill_process_when_run_benchmark(client: KnetChannel, server: KnetChannel, pid, signal):
        # 打流时杀掉进程
        client.knet_print("开始打流...")
        client.knet_send_cmd(f"redis-benchmark -p {server.redis_port} -c 100 -n 10000000 -r 100000 -t set -h {server.int_info.ip} -q")
        time.sleep(1)
        server.knet_print(f"kill {signal}进程...")
        server.knet_send_cmd(f"kill -{signal} {pid}")
        time.sleep(3)

        # 检查进程是否退出
        result = client.knet_recv_output(wait_time=10)
        if "Connection reset by peer" not in result:
            client.knet_print_failed("客户端没有退出")
            return -1

        if not client.test_remote_tcp_port(server.int_info.ip, server.redis_port):
            client.knet_print_failed("服务端没有退出")
            return -2

        return 0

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


@pytest.fixture(scope="session")
def init_env():
    """
        knet 信号退出集群场景测试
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
    KnetChannel.knet_print("*** knet 信号退出集群场景测试 ***")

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


    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        channel.knet_get_self_int_info_by_pci("0000:06:00.0")

        # 虚机需要额外配置大页
        if channel.knet_set_huge_pages(page_nums=2, page_size="1G"):
            KnetChannel.knet_print_failed("配置虚机大页失败!")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()

        channel.knet_get_self_config()
        channel.knet_set_interface_conf(channel.knet_comm_conf, channel.int_info)
        channel.knet_set_config(channel.knet_comm_conf)

        # dpdk绑定网卡
        if channel.knet_set_dpdk_bind_port(channel.int_info):
            KnetChannel.knet_print_failed("配置服务端环境失败!")
            for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
                ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")
            raise Exception()

        channel.redis_node_conf = "/home/nodes-knet_comm.conf"
        channel.knet_send_cmd(f"\\rm -f {channel.redis_node_conf}")

    # 启动vm1-vm6 redis
    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        ret = KnetKillCluster.start_redis_cluster(channel, channel.redis_node_conf, channel.int_info.ip, channel.redis_port)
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

    # 创建集群
    cmd = (f"redis-cli --cluster create --cluster-replicas 1 {vm1_channel.int_info.ip}:{vm1_channel.redis_port} "
           f"{vm2_channel.int_info.ip}:{vm2_channel.redis_port} {vm3_channel.int_info.ip}:{vm3_channel.redis_port} "
           f"{vm4_channel.int_info.ip}:{vm4_channel.redis_port} {vm5_channel.int_info.ip}:{vm5_channel.redis_port} "
           f"{vm6_channel.int_info.ip}:{vm6_channel.redis_port}")
    create_cluster(cmd, client_channel, ssh_host)

    yield vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel, client_channel

    KnetChannel.knet_print("*** knet 信号退出集群场景测试结束 ***")
    for channel in (vm1_channel, vm2_channel, vm3_channel, vm4_channel, vm5_channel, vm6_channel):
        KnetChannel.knet_print(f"shutting down {channel.ip}")
        channel.knet_channel_stop_process()
        channel.knet_send_cmd(f"\\rm -f {channel.redis_node_conf}")
        channel.knet_unbind_dpdk_port(channel.int_info)
        channel.knet_channel_close()

    for vm in ("vm1", "vm2", "vm3", "vm4", "vm5", "vm6"):
        ssh_host.execute_cmd(f"virsh destroy {vm};virsh undefine {vm} --nvram")

    ssh_host.close()
    ssh_client.close()
