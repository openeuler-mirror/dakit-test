# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import pytest

from conftest import KnetInstall
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


class TestKnetInstall0001(BaseTestCase):
    """
    description: 通过rpm安装,升级,卸载knet
    test_case_name: 通过rpm安装,升级,卸载knet
    test_case_number: knet_install_0001
    version: 1.0
    author: TestMate
    preconditions:
        P1.环境部署路径下已经下载knet开源代码编译通过
    steps:
        S1.rpm -ivh <rpm> --force --nodeps 安装knet，有预期结果E1
        S2.rpm -Uvh <rpm> --force --nodeps 更新knet，有预期结果E2
        S3.rpm -e knet卸载knet，有预期结果E3
    results:
        E1.安装成功，rpm -qa可看到"knet-<版本号>.xxx"
        E2.更新成功，rpm -qa可看到"knet-<版本号>.xxx"
        E3.卸载成功，rpm -qa看不到knet包
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.环境部署路径下已经下载knet开源代码编译通过")
        # 安装/卸载只操作服务端，客户端通道不参与本用例
        self.server, _ = init_env

        self.server_channel = KnetChannel(self.server)
        self.rpm = KnetInstall.rpm_file(self.server_channel)

        # P1 校验：编译产物 rpm 已存在，否则 S1 失败原因会混在 rpm 报错里
        self.assert_that(self.server_channel.check_file_exist(self.rpm)).is_true()

    def test_knet_install_0001(self):
        self.info("S1.rpm -ivh <rpm> --force --nodeps 安装knet，有预期结果E1")
        self.server_channel.knet_send_cmd_get_ret(f"rpm -ivh {self.rpm} --force --nodeps", wait_time=30)

        self.info("E1.安装成功，rpm -qa可看到\"knet-<版本号>.xxx\"")
        self.assert_that(KnetInstall.main_package_installed(self.server_channel)).is_true()

        self.info("S2.rpm -Uvh <rpm> --force --nodeps 更新knet，有预期结果E2")
        self.server_channel.knet_send_cmd_get_ret(f"rpm -Uvh {self.rpm} --force --nodeps", wait_time=30)

        self.info("E2.更新成功，rpm -qa可看到\"knet-<版本号>.xxx\"")
        self.assert_that(KnetInstall.main_package_installed(self.server_channel)).is_true()

        self.info("S3.rpm -e knet卸载knet，有预期结果E3")
        self.server_channel.knet_send_cmd_get_ret("rpm -e knet", wait_time=30)

        self.info("E3.卸载成功，rpm -qa看不到knet包")
        self.assert_that(KnetInstall.main_package_installed(self.server_channel)).is_equal_to(False)

    def teardown_method(self):
        # 收尾恢复环境：S3 已把 knet 卸载，重新装回，避免影响同环境后续用例
        # （表格未要求，属自动补全，待复核）
        if not KnetInstall.main_package_installed(self.server_channel):
            self.server_channel.knet_send_cmd_get_ret(f"rpm -Uvh {self.rpm} --force --nodeps", wait_time=30)
        self.server_channel.knet_channel_close()
