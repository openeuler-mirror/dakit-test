# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd.
# SPDX-License-Identifier: MulanPSL-2.0
# THIS SOFTWARE IS PROVIDED ON AN “AS IS” BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.

import re

import pytest

from lib.base import BaseTestCase
from resources.DPU.system_fuc.knet.knet_api import KnetChannel

# 磁盘满场景的构造口径（表格 S1 只写"构建磁盘满了的场景"，未给做法）：
#   小容量 loop 设备挂到 /var/log 上，mkfs 时把 root 保留块置 0，再用 dd 写到 ENOSPC，
#   这样 root 也写不进去，才是真正的"磁盘满"。收尾卸载并删除镜像，原 /var/log 内容不受影响。
#   —— 该口径按用户确认的默认方案实现，标注待复核。
DISK_IMAGE = "/tmp/knet_disk_full.img"
DISK_IMAGE_SIZE_MB = 64
DISK_FULL_MOUNT = "/var/log"


class TestKnetCollect002(BaseTestCase):
    """
    description: 收集运维信息磁盘空间满的情况
    test_case_name: 收集运维信息磁盘空间满的情况
    test_case_number: knet_collect_002
    version: 1.0
    author: TestMate
    preconditions:
        P1.部署环境下已经下载knet源码编译安装好knet且留有源码工程
    steps:
        S1.构建磁盘满了的场景，然后执行执行knet源码目录下sh tools/collect.sh收集运维信息，有预期结果E1
    results:
        E1.收集失败，脚本报错
    tags:
        - pistar
    status: enable
    modify_records:
    """

    @pytest.fixture(autouse=True)
    def setup(self, init_env):
        self.info("P1.部署环境下已经下载knet源码编译安装好knet且留有源码工程")
        # 收集动作只在服务端执行，客户端通道不参与本用例
        self.server, _ = init_env

        self.server_channel = KnetChannel(self.server)
        # 收集脚本路径同 knet_collect_001：<部署路径>/knet/tools/collect.sh
        self.collect_script = f"{self.server_channel.knet_deploy_path}knet/tools/collect.sh"
        self.mounted = False

        # P1 校验：源码工程里的收集脚本必须在
        self.assert_that(self.server_channel.check_file_exist(self.collect_script)).is_true()

    def test_knet_collect_002(self):
        self.info("S1.构建磁盘满了的场景，然后执行执行knet源码目录下sh tools/collect.sh收集运维信息，有预期结果E1")

        # 1) 造一个小容量 loop 文件系统并挂到 /var/log
        self.server_channel.knet_send_cmd_get_ret(f"rm -f {DISK_IMAGE}")
        self.server_channel.knet_send_cmd_get_ret(
            f"dd if=/dev/zero of={DISK_IMAGE} bs=1M count={DISK_IMAGE_SIZE_MB}", wait_time=60)
        # -m 0：不保留 root 预留块，否则 root 仍能写进保留区，场景不成立
        _, code = self.server_channel.knet_send_cmd_get_ret(f"mkfs.ext4 -F -m 0 {DISK_IMAGE}", wait_time=60)
        self.assert_that(code).is_equal_to(0)
        _, code = self.server_channel.knet_send_cmd_get_ret(
            f"mount -o loop {DISK_IMAGE} {DISK_FULL_MOUNT}", wait_time=60)
        self.assert_that(code).is_equal_to(0)
        self.mounted = True

        # 2) 恢复收集脚本要写入的目录，再把文件系统写满
        self.server_channel.knet_send_cmd_get_ret(f"mkdir -p {DISK_FULL_MOUNT}/knet/info_collect")
        # 1M 大步写失败后会剩几十 K；收集内容只有约 4K，剩 54K 时脚本仍能写成功（09:53 那轮）。
        # 必须再用 1k 追加写把碎片吃干，并在收集前确认可用块为 0。
        self.server_channel.knet_send_cmd_get_ret(
            f"dd if=/dev/zero of={DISK_FULL_MOUNT}/fill bs=1M", wait_time=120)
        self.server_channel.knet_send_cmd_get_ret(
            f"dd if=/dev/zero of={DISK_FULL_MOUNT}/fill bs=1k oflag=append conv=notrunc", wait_time=120)
        self.server_channel.knet_send_cmd_get_ret("sync", wait_time=30)
        self.assert_that(self._avail_kb()).is_equal_to(0)

        # 3) 执行收集脚本，按脚本输出与产物判定“收集失败、脚本报错”
        output, _ = self.server_channel.knet_send_cmd_get_ret(f"sh {self.collect_script}", wait_time=180)

        self.info("E1.收集失败，脚本报错")
        self.assert_that(output).contains("No space left on device")
        matched = re.search(r"info_collect/(\d{8}\d{6}_info_collect)\.tar\.gz", output)
        self.assert_that(matched).is_not_none()
        tar_path = f"{DISK_FULL_MOUNT}/knet/info_collect/{matched.group(1)}.tar.gz"
        self.server_channel.knet_send_cmd(f"stat -c %s {tar_path}")
        self.assert_that(self.server_channel.knet_recv_output(pure_output=True).strip()).is_equal_to("0")

    def _avail_kb(self):
        """当前 /var/log 的可用块（KB）；取不到返回 -1。"""
        self.server_channel.knet_send_cmd(f"df --output=avail -k {DISK_FULL_MOUNT} | tail -1")
        matched = re.search(r"\d+", self.server_channel.knet_recv_output(pure_output=True))
        return int(matched.group(0)) if matched else -1

    def teardown_method(self):
        # 收尾恢复：卸载 loop、删除镜像。实测 umount -l 可能残留挂载（09:53 那轮把 /var/log
        # 留在了 64M 镜像上），这里先普通卸载并用 mountpoint 确认，残留才降级 -l，
        # 确认后再删镜像，避免把坏挂载留给下一轮。
        if self.mounted:
            self.server_channel.knet_send_cmd_get_ret(f"umount {DISK_FULL_MOUNT}", wait_time=30)
            _, ret = self.server_channel.knet_send_cmd_get_ret(f"mountpoint -q {DISK_FULL_MOUNT}")
            if ret == 0:
                self.server_channel.knet_send_cmd_get_ret(f"umount -l {DISK_FULL_MOUNT}", wait_time=30)
                _, ret = self.server_channel.knet_send_cmd_get_ret(f"mountpoint -q {DISK_FULL_MOUNT}")
            self.server_channel.knet_send_cmd_get_ret(f"rm -f {DISK_IMAGE}")
            if ret == 0:
                self.error(f"{DISK_FULL_MOUNT} 卸载失败，环境可能仍挂着小容量文件系统，请人工检查")
            self.mounted = False
        self.server_channel.knet_channel_close()
