# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

#!/usr/local/python3
# -*- encoding: utf-8 -*-
import pytest
from lib.base import BaseTestCase
from resources.DPU.system_fuc.dpdk.dpdk_api import DpdkChannel, Scapy, Nictool
import time
import random
from lib.dpu.get_env import env


class TestDpdkReset0001(BaseTestCase):
    """
    description: 初始化DPDK环境
    test_case_name: 初始化DPDK环境
    test_case_number: dpdk_reset_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1. 固件文件和dpdk文件在位
    steps:
        S1. 重新编译dpdk，烧录固件并重启
    results:
        E1. 重启成功
    tags:
        - pistar
    status: enable
    modify_records:
    ai_tag: 25
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1. 固件文件和dpdk文件在位")
        self.server, self.client, self.pf_list, self.port_list = init_env
        self.client_channel = DpdkChannel(self.client)
        self.server_channel = DpdkChannel(self.server)
        # dpdk部署路径
        self.dpdk_deploy_path = self.server_channel.dpdk_deploy_path
        # 固件路径
        self.fw_path = self.server_channel.test_path

    def test_dpdk_reset_0001(self):
        self.info("S1. 重新编译dpdk，烧录固件并重启")
        self.reset_dpdk(self.server_channel)
        self.reset_dpdk(self.client_channel)
        time.sleep(3)

        # 等待环境重启(最多等待600s)
        self.wait_remote_reboot(ip=self.server_channel.ip, up_timeout=600)
        self.ping_once()

        self.client_channel = DpdkChannel(self.client)
        self.server_channel = DpdkChannel(self.server)
        self.after_reboot_config(self.server_channel)
        self.after_reboot_config(self.client_channel)


    def reset_dpdk(self, channel: DpdkChannel):
        http_proxy = env.cida_params.get("http_proxy", None)
        if http_proxy is not None and http_proxy != "":
            channel.dpdk_print(f"使用http代理: {http_proxy}")
        else:
            channel.dpdk_print_failed(f'未配置http代理,请在透传参数里添加如下字段: "http_proxy": "xxx"')
            self.assert_that(0).is_equal_to(1)
    
        channel.dpdk_send_cmd("hinicadm3 vxlan_dport -i hinic0 -t 1 -p 250")
        channel.dpdk_send_cmd("hinicadm3 tcam_extend -i hinic0 -s 0")
        channel.dpdk_send_cmd(f"cd {self.dpdk_deploy_path}dpdk")   # 需要路径下有dpdk仓
        channel.dpdk_send_cmd(f'export https_proxy="{http_proxy}"')
        channel.dpdk_send_cmd(f'export http_proxy="{http_proxy}"')

        # 这里需要保证pull成功
        channel.dpdk_send_cmd("git pull && echo PULLSUCCESS")
        ret = channel.dpdk_recv_output(wait_time=20, pure_output=True)
        self.assert_that(ret).contains("PULLSUCCESS")

        channel.dpdk_send_cmd("git checkout hinic3_master")
        channel.dpdk_send_cmd("git log -1")
        channel.dpdk_recv_output(special_end="git log", wait_time=5)

        channel.dpdk_send_cmd("sh install.sh ../dpdk-stable-21.11.9/ install test")
        channel.dpdk_send_cmd("sh install.sh ../dpdk-stable-21.11.9/ install")
        channel.dpdk_send_cmd("sh install.sh ../dpdk-stable-24.11.3/ install")
        channel.dpdk_send_cmd("sh install.sh ../dpdk-stable-24.11.3/ build")
        channel.dpdk_recv_output(special_end="dpdk24 build", wait_time=100)

        channel.dpdk_send_cmd("\mv ../dpdk-stable-24.11.3/build/app/dpdk-testpmd /usr/local/bin/dpdk-testpmd-pistar")
        channel.dpdk_send_cmd("cd ../dpdk-stable-21.11.9/")
        channel.dpdk_send_cmd("rm ./build -rf")        
        
        ret = channel.channel_build_something("meson build -Ddefault_library=shared")
        self.assert_that(ret).is_equal_to(0)
        ret = channel.channel_build_something("ninja install -C build")
        self.assert_that(ret).is_equal_to(0)

        # 1823环境需要额外安装固件,1872不需,这里就不判断安装成不成功了
        channel.dpdk_send_cmd(f"cd {self.fw_path}fw/")
        channel.dpdk_send_cmd("rm -rf ./SDK_LINUX*/")
        channel.dpdk_send_cmd("tar -xvf SDK_LINUX*.tar.gz")
        channel.dpdk_recv_output(special_end="SDK tar", wait_time=5)
        channel.dpdk_send_cmd("cd ./SDK_LINUX*/")
        channel.channel_build_something("sh install.sh")

        channel.dpdk_send_cmd("reboot")

    def after_reboot_config(self, channel: DpdkChannel):
        configs = """
modprobe vfio enable_unsafe_noiommu_mode=1
modprobe vfio-pci
echo 1 > /sys/module/vfio/parameters/enable_unsafe_noiommu_mode

echo never > /sys/kernel/mm/transparent_hugepage/enabled
echo -1 > /proc/sys/kernel/sched_rt_runtime_us
sysctl -w vm.zone_reclaim_mode=0

umount /dev/hugepages-1G
mkdir -p /dev/hugepages-1G
mount -t hugetlbfs -o pagesize=1G nodev /dev/hugepages-1G
dpdk-hugepages.py -p 1G -r 16G

hinicadm3 veb -i hinic0 -e 0

export LD_LIBRARY_PATH=/usr/local/lib64/:$LD_LIBRARY_PATH
export PKG_CONFIG_PATH=/usr/local/lib/pkgconfig:$PKG_CONFIG_PATH
export LD_LIBRARY_PATH=/usr/local/lib:$LD_LIBRARY_PATH
"""
        for cmd in configs.splitlines():
            channel.dpdk_send_cmd(cmd)
            channel.dpdk_recv_output()

    def teardown_method(self):
        self.info("重启后自动断链")


