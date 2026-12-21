# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import os
import subprocess
import time
from time import sleep

from lib.base import BaseTestCase
from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


class TestKnetdeploy(BaseTestCase):
    """
    K-NET 开源代码环境部署
    使用前需要在部署环境添加执行机的ssh pub key

    透传参数:
        dpdk_version: 必填, 决定随用例上传的 dpdk 源码包, 如 21.11.7
        http_proxy:   必填, 下载 knet/dpdk 源码使用的代理
        knet_commit_id / dpdk_commit_id: 可选
        build_scope:  可选, all(默认) / knet / dpdk
    """
    def test_knet_deploy(self):
        self.current_path = os.path.dirname(os.path.realpath(__file__))
        self.build_sh = "knet_open_source_build.sh"

        # 通过透传的 dpdk_version 定位随用例上传的 dpdk 源码包, 未透传或源码包不存在直接报错
        self.dpdk_version = env.cida_params.get("dpdk_version", None)
        if not self.dpdk_version:
            raise AssertionError(
                '未透传 dpdk_version, 无法确定 dpdk 源码包; '
                '请在透传参数中增加 "dpdk_version": "21.11.7"')
        self.dpdk_pkt = None
        for ext in (".tar.gz", ".tar.xz", ".zip"):
            pkg = f"dpdk-{self.dpdk_version}{ext}"
            if os.path.isfile(os.path.join(self.current_path, pkg)):
                self.dpdk_pkt = pkg
                break
        if not self.dpdk_pkt:
            raise AssertionError(
                f"未找到 dpdk 源码包: {self.current_path}/dpdk-{self.dpdk_version}.tar.gz、.tar.xz 或 .zip")
        KnetChannel.knet_print(f"使用 dpdk 源码包: {self.dpdk_pkt}")

        self.vm_pci = "0000:06:00.0"            # 虚机业务口pci号和接口名
        self.vm_logic = "enp6s0"

        ssh_server = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
        ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])

        server_channel = KnetChannel(ssh_server)
        client_channel = KnetChannel(ssh_client)

        # 清理环境包
        for channel in (server_channel, client_channel):
            channel.knet_send_cmd(f'\\rm -rf {channel.knet_deploy_path}')
            time.sleep(1)
            channel.knet_send_cmd(f'mkdir -p {channel.knet_deploy_path}')
            time.sleep(1)
        time.sleep(1)

        # 用例只上传 sh 脚本和 dpdk 源码包到执行环境
        for channel in (server_channel, client_channel):
            self.scp_file_to_remote(os.path.join(self.current_path, self.build_sh),
                                    channel.ip, channel.knet_deploy_path)
            self.scp_file_to_remote(os.path.join(self.current_path, self.dpdk_pkt),
                                    channel.ip, channel.knet_deploy_path)
            channel.knet_send_cmd(f"cd {channel.knet_deploy_path}")
            channel.knet_recv_output()
            for name in (self.build_sh, self.dpdk_pkt):
                self.assert_that(channel.check_file_exist(name)).is_true()

        # 脚本安装下载Knet源码安装
        ret = self.git_knet_source_code_and_build(server_channel)
        self.assert_that(ret).is_equal_to(0)

        # 虚机环境需要额外部署虚机
        if env.virtualized:
            # 部署虚机
            sleep(1)
            ssh_server.execute_cmd('cd /home/images; sh destory_all_vm.sh')
            sleep(5)
            ssh_server.execute_cmd('cd /home/images; cp vm1_2u8g.xml vm1.xml')
            sleep(1)
            ssh_server.execute_cmd('cd /home/images; sh start_all_vm.sh')
            sleep(3)
            ssh_server.execute_cmd('virsh list')
            sleep(30) # 等待虚机起来

            self.vm_info = [
                {"name": "vm1", "local_ip": env.attr.get("vm1_control_ip", None)},
                {"name": "vm2", "local_ip": env.attr.get("vm2_control_ip", None)},
                {"name": "vm3", "local_ip": env.attr.get("vm3_control_ip", None)},
                {"name": "vm4", "local_ip": env.attr.get("vm4_control_ip", None)},
                {"name": "vm5", "local_ip": env.attr.get("vm5_control_ip", None)},
                {"name": "vm6", "local_ip": env.attr.get("vm6_control_ip", None)},
            ]
            vm_password = env.info['server']['password']

            vm_channels = []
            for vm in self.vm_info:
                name = vm.get("name", None)
                ip = vm.get("local_ip", None)
                if ip is None:
                    KnetChannel.knet_print_failed(f"虚机{name} ip 为空!")
                    ssh_server.execute_cmd('cd /home/images; sh destory_all_vm.sh')
                    self.assert_that(1).is_equal_to(0)
                ret = server_channel.ping_remote(ip)
                if ret != 0:
                    KnetChannel.knet_print_failed(f"虚机{name}暂未起来，等待一会...")
                    time.sleep(20)
                vm_channel = KnetChannel(ssh_server, ip=vm.get("local_ip", None), password=vm_password, is_vm=True)
                if not vm_channel.am_i_virtual_machine():
                    KnetChannel.knet_print_failed(f"{vm_channel.ip}不在虚机中!")
                    ssh_server.execute_cmd('cd /home/images; sh destory_all_vm.sh')
                    self.assert_that(1).is_equal_to(0)
                vm_channels.append(vm_channel)
                sleep(1)

            count = 1
            for vm_channel in vm_channels:
                vm_channel: KnetChannel
                vm_name = f"vm{count}"
                vm_channel.knet_print(f"开始部署虚机{vm_name}")

                # 挂载nfs路径,这样虚机可以直接访问host文件
                vm_channel.knet_send_cmd(f'mount 192.168.122.1:/home/nfs /home/nfs')
                vm_channel.knet_recv_output(wait_time=10)
                sleep(1)
                ret = self.git_knet_source_code_and_build(vm_channel)
                if ret != 0:
                    ssh_server.execute_cmd('cd /home/images; sh destory_all_vm.sh')
                    self.assert_that(1).is_equal_to(0)
                count += 1
            sleep(1)
            ssh_server.execute_cmd('cd /home/images; sh destory_all_vm.sh')

        # 物理机环境默认在客户端上也部署knet
        elif "232.231" in env.info['server']['ip']:
            ret = self.git_knet_source_code_and_build(client_channel)
            self.assert_that(ret).is_equal_to(0)

        server_channel.knet_print("*** K-NET环境部署完毕 ***")


    def scp_file_to_remote(self, patck_name, remote_ip, remote_dir):
        """
        把包scp到远端
        """
        KnetChannel.knet_print(f"开始传输文件{patck_name} --> {remote_ip}:{remote_dir}")
        cmd = f'scp -o StrictHostKeyChecking=no {patck_name} root@{remote_ip}:{remote_dir}'
        output = subprocess.getoutput(cmd)
        KnetChannel.knet_print(output)
        if "error" in output or "Permission denied" in output:
            KnetChannel.knet_print_failed("scp失败! 请在执行机执行ssh-copy-id user@remote_host来给远端服务器添加秘钥, 添加后重启对应agent")
            self.assert_that(0).is_equal_to(1)


    def git_knet_source_code_and_build(self, channel: KnetChannel):
        # 脚本安装下载Knet源码安装
        channel.knet_send_cmd(f"cd {channel.knet_deploy_path}")
        knet_commit_id = env.cida_params.get("knet_commit_id", None)
        dpdk_commit_id = env.cida_params.get("dpdk_commit_id", None)
        http_proxy = env.cida_params.get("http_proxy", None)
        # 定位时只重编一侧: all(默认) / knet / dpdk
        build_scope = env.cida_params.get("build_scope", "all") or "all"

        cmd = f"sh {self.build_sh} --dpdk-pkt {self.dpdk_pkt} "
        if http_proxy is not None and http_proxy != "":
            channel.knet_print(f"使用http代理: {http_proxy}")
            cmd += f"--proxy {http_proxy} "
        else:
            channel.knet_print_failed(f'未配置http代理,请在透传参数里添加如下字段: "http_proxy": "xxx"')
            self.assert_that(0).is_equal_to(1)
        if knet_commit_id is not None and knet_commit_id != "":
            channel.knet_print(f"获取到当前knet commit id: {knet_commit_id}")
            cmd += f"--knet_commit {knet_commit_id} "
        if dpdk_commit_id is not None and dpdk_commit_id != "":
            channel.knet_print(f"获取到当前dpdk commit id: {dpdk_commit_id}")
            cmd += f"--dpdk_commit {dpdk_commit_id} "
        if build_scope != "all":
            channel.knet_print(f"定位模式: 只编译 {build_scope}")
        cmd += f"--only {build_scope} "

        channel.knet_send_cmd(cmd)

        start_time = time.time()

        ret = channel.knet_recv_output(wait_time=60)
        if "错误" in ret:
            channel.knet_channel_stop_process()
            channel.knet_print_failed(f"一键下载编译脚本执行失败:\n{ret}")
            return -1
        if "开始执行构建脚本" not in ret:
            channel.knet_print_failed("一键下载脚本执行失败,脚本未执行")
            return -1

        while True:
            if "错误" in ret:
                channel.knet_channel_stop_process()
                channel.knet_print_failed(f"一键下载编译脚本执行失败:\n{ret}")
                return -1
            if "一键下载编译脚本执行成功" in ret:
                channel.knet_channel_stop_process()
                channel.knet_print("一键下载编译脚本执行成功")
                return 0
            if "BUILD KNET ALL SUCCESS" in ret:
                channel.knet_channel_stop_process()
                channel.knet_print("一键下载编译脚本执行成功")
                return 0
            ret = channel.knet_recv_output(wait_time=10)

            elapsed_time = time.time() - start_time
            if elapsed_time > 1000:
                channel.knet_channel_stop_process()
                channel.knet_print_failed("一键下载编译脚本编译超时")
                return -1
