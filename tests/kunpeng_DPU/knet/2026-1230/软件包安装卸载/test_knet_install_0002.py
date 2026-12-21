# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import time

import pytest

from conftest import KnetInstall
from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel


class TestKnetInstall0002(BaseTestCase):
    """
    description: 升级脚本测试
    test_case_name: 升级脚本测试
    test_case_number: knet_install_0002
    version: 1.0
    author: TestMate
    preconditions:
        P1.已经下载knet开源代码编译通过，当前已经安装了knet
    steps:
        S1.cd到编译目录tools目录下，查看当前目录，有预期结果E1
        S2.修改当前Knet配置文件cothread_enable为1，common下添加一个不存在的字段"temp1":1，删除一个已有的字段mode，有预期结果E2
        S3.通过rpm包-Uvh更新knet，查看配置文件，有预期结果E3
        S4.执行脚本merge_conf.sh，有预期结果E4
    results:
        E1.有更新配置文件脚本merge_conf.sh
        E2.配置成功
        E3.配置文件被修改为默认配置，cothread_enable为0，mode为0，没有temp1字段
        E4.配置文件被修改，cothread_enable变为1，没有temp1字段，mode字段存在为0
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.已经下载knet开源代码编译通过，当前已经安装了knet")
        # 升级脚本只操作服务端，客户端通道不参与本用例
        self.server, _ = init_env

        self.server_channel = KnetChannel(self.server)
        self.rpm = KnetInstall.rpm_file(self.server_channel)
        self.tools_dir = KnetInstall.tools_dir(self.server_channel)

        # 本用例会改写 knet 配置文件，先留快照，收尾时恢复
        self.original_conf = self.server_channel.knet_get_env_config()

        # P1 校验：编译产物 rpm 与源码 tools 目录都要在（否则 S1/S3 无法按表格执行）
        self.assert_that(self.server_channel.check_file_exist(self.rpm)).is_true()
        self.assert_that(self.server_channel.check_file_exist(self.tools_dir)).is_true()

    def test_knet_install_0002(self):
        self.info("S1.cd到编译目录tools目录下，查看当前目录，有预期结果E1")
        self.server_channel.knet_send_cmd(f"cd {self.tools_dir} && ls")
        listing = self.server_channel.knet_recv_output(pure_output=True)

        self.info("E1.有更新配置文件脚本merge_conf.sh")
        self.assert_that(listing).contains("merge_conf.sh")

        self.info("S2.修改当前Knet配置文件cothread_enable为1，common下添加一个不存在的字段\"temp1\":1，"
                  "删除一个已有的字段mode，有预期结果E2")
        conf = self.server_channel.knet_get_env_config()
        self.assert_that(conf).is_not_none()
        common = conf.get("common")
        self.assert_that(common).is_not_none()
        common["cothread_enable"] = 1
        common["temp1"] = 1
        common.pop("mode", None)
        self.server_channel.knet_set_config(conf)
        modified = self.server_channel.knet_get_env_config()
        self.assert_that(modified).is_not_none()
        modified_common = (modified or {}).get("common") or {}

        self.info("E2.配置成功")
        self.assert_that(modified_common.get("cothread_enable")).is_equal_to(1)
        self.assert_that(modified_common.get("temp1")).is_equal_to(1)
        self.assert_that("mode" in modified_common).is_equal_to(False)

        self.info("S3.通过rpm包-Uvh更新knet，查看配置文件，有预期结果E3")
        self.server_channel.knet_send_cmd_get_ret(f"rpm -Uvh {self.rpm} --force --nodeps", wait_time=30)
        # rpm 升级后配置写盘与默认值生效需要一点时间，先等再读（C-01）
        time.sleep(2)
        default_conf = self.server_channel.knet_get_env_config()
        self.assert_that(default_conf).is_not_none()
        default_common = (default_conf or {}).get("common") or {}

        self.info("E3.配置文件被修改为默认配置，cothread_enable为0，mode为0，没有temp1字段")
        self.assert_that(default_common.get("cothread_enable")).is_equal_to(0)
        self.assert_that(default_common.get("mode")).is_equal_to(0)
        self.assert_that("temp1" in default_common).is_equal_to(False)

        self.info("S4.执行脚本merge_conf.sh，有预期结果E4")
        self.server_channel.knet_send_cmd_get_ret(f"cd {self.tools_dir} && sh merge_conf.sh", wait_time=30)
        merged_conf = self.server_channel.knet_get_env_config()
        self.assert_that(merged_conf).is_not_none()
        merged_common = (merged_conf or {}).get("common") or {}

        self.info("E4.配置文件被修改，cothread_enable变为1，没有temp1字段，mode字段存在为0")
        self.assert_that(merged_common.get("cothread_enable")).is_equal_to(1)
        self.assert_that("temp1" in merged_common).is_equal_to(False)
        self.assert_that(merged_common.get("mode")).is_equal_to(0)

    def teardown_method(self):
        # 收尾恢复：把 setup 时读到的配置快照写回，避免升级脚本用例污染同环境后续用例
        if self.original_conf:
            self.server_channel.knet_set_config(self.original_conf)
        self.server_channel.knet_channel_close()
