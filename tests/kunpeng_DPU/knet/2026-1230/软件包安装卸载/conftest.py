# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

# -*- encoding: utf-8 -*-
"""knet 软件包安装/升级/卸载测试夹具与特性公共动作。

前置条件：服务端、客户端可 ssh 登录；服务端部署路径下已有 knet 编译产物
（rpm 包与源码工程 tools 目录）。环境地址全部由平台注入，用例不写死。

命令执行、退出码、配置读写等通用能力都在 `KnetChannel`（knet_api.py）里，
这里只放本特性相关的路径推导：
- `knet_deploy_path` / `knet_version`：rpm 包名规则同 `knet_open_rpm_install`；
- 配置文件读写：`knet_get_env_config` / `knet_set_config`；
- 执行命令取退出码：`knet_send_cmd_get_ret`。
"""

import pytest

from lib.dpu.get_env import env
from resources.DPU.base.ssh import SSHConnect
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


@pytest.fixture(scope="session")
def init_env():
    """
        knet 软件包安装、升级、卸载测试
        前置条件：
            1.服务端与客户端可 ssh 登录
            2.服务端部署路径下已经下载 knet 开源代码且编译通过
    """
    KnetChannel.knet_print("start knet install/uninstall test...")

    ssh_host = SSHConnect(host=env.info['server']['ip'], passwd=env.info['server']['password'])
    ssh_client = SSHConnect(host=env.info['client']['ip'], passwd=env.info['client']['password'])
    server_channel = KnetChannel(ssh_host)
    client_channel = KnetChannel(ssh_client)

    yield server_channel, client_channel

    ssh_host.close()
    ssh_client.close()


class KnetInstall:
    """knet 软件包安装/升级/卸载相关的路径推导。"""

    @staticmethod
    def rpm_file(channel):
        """部署路径下编译产物 rpm 的绝对路径（包名规则同 knet_open_rpm_install）。"""
        return (f"{channel.knet_deploy_path}knet/build/rpmbuild/RPMS/"
                f"knet-{channel.knet_version}.aarch64.rpm")

    @staticmethod
    def tools_dir(channel):
        """源码工程 tools 目录（collect.sh、merge_conf.sh 所在目录）。"""
        return f"{channel.knet_deploy_path}knet/tools"

    @staticmethod
    def main_package_installed(channel):
        """rpm -qa 里是否能看到 knet 主包（knet-<版本号>）。"""
        channel.knet_send_cmd("rpm -qa | grep knet")
        output = channel.knet_recv_output(pure_output=True)
        return f"knet-{channel.knet_version}" in output
